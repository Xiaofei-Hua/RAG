"""
Document Registry - Persistent document metadata storage.

Uses SQLite to persist document metadata across server restarts.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from contextlib import ExitStack
from pathlib import Path
from typing import Literal

from documents.sqlite_store import SQLiteStore
from utils.log_utils import log

# Module-level path so tests/conftest.py can redirect it to tmp_path
# (AGENTS.md §6/§10 persistence contract).
DEFAULT_DB_PATH = os.getenv("DOCUMENT_REGISTRY_DB", "./data/documents.db")

# 文档处理状态：上传后后台分块/向量化/索引的生命周期取值
DocumentStatus = Literal["processing", "indexed", "failed"]


def chunk_identity(document_id, ordinal, content):
    """Use the published chunk identity shared by indexing and complete-record lookup."""
    return hashlib.sha256(f"{document_id}:{ordinal}:{content}".encode()).hexdigest()[:32]


class DocumentRegistry(SQLiteStore):
    """
    SQLite-backed persistent document registry.

    Stores document metadata (id, filename, status, chunks, file_hash, etc.)
    so that document tracking survives server restarts.
    """

    def __init__(self, db_path: str | None = None):
        # Resolve lazily from the module attribute so tests/conftest.py and the
        # Playwright fakes harness can redirect DEFAULT_DB_PATH at runtime
        # (AGENTS.md §6/§10 persistence path-sealability). A default-arg bound
        # at def time would freeze the original path and leak real-data reads.
        if db_path is None:
            db_path = DEFAULT_DB_PATH
        super().__init__(db_path)
        self._db_path = os.path.abspath(db_path)
        self._conn.execute(
            """CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'processing',
                chunks INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL,
                size_bytes INTEGER NOT NULL DEFAULT 0,
                file_hash TEXT NOT NULL DEFAULT ''
            )"""
        )
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS document_publication (
                document_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                file_hash TEXT NOT NULL,
                generation TEXT NOT NULL,
                state TEXT NOT NULL,
                manifest TEXT NOT NULL DEFAULT '[]'
            )
        """)
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS publication_source ON document_publication(filename)"
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS publication_hash ON document_publication(file_hash)"
        )
        self._conn.commit()
        log.info(f"Document registry initialized: {db_path}")

    def acquire_upload(self, filename: str, file_hash: str) -> ExitStack:
        """Hold cross-process source/hash leases until the background job completes."""
        import fcntl

        directory = f"{self._db_path}.upload-locks"
        os.makedirs(directory, exist_ok=True)
        lease = ExitStack()
        try:
            identities = [f"source:{filename}"]
            if file_hash:
                identities.append(f"hash:{file_hash}")
            for identity in sorted(identities):
                name = hashlib.sha256(identity.encode()).hexdigest()
                descriptor = os.open(os.path.join(directory, name), os.O_CREAT | os.O_RDWR, 0o600)
                lease.callback(os.close, descriptor)
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            # 锁文件不 unlink，避免已有等待者和新请求锁住不同 inode。
            return lease
        except BaseException:
            lease.close()
            raise

    def claim_upload(
        self, doc_id: str, filename: str, file_hash: str, size_bytes: int, created_at: float
    ) -> dict:
        """Atomically reuse a failed identity or register a new upload under a lease."""
        with self._lock:
            try:
                self._conn.execute("BEGIN IMMEDIATE")
                rows = self._conn.execute(
                    "SELECT * FROM documents WHERE filename = ? OR file_hash = ? ORDER BY created_at, id",
                    (filename, file_hash),
                ).fetchall()
                if rows:
                    if any(
                        row["status"] != "failed" or row["file_hash"] != file_hash for row in rows
                    ):
                        raise ValueError("Document identity is already claimed")
                    existing = rows[0]
                    doc_id, filename = existing["id"], existing["filename"]
                    self._conn.execute(
                        "UPDATE documents SET status='processing', chunks=0, created_at=?, size_bytes=? WHERE id=?",
                        (created_at, size_bytes, doc_id),
                    )
                else:
                    self._conn.execute(
                        "INSERT INTO documents (id, filename, status, chunks, created_at, size_bytes, file_hash) "
                        "VALUES (?, ?, 'processing', 0, ?, ?, ?)",
                        (doc_id, filename, created_at, size_bytes, file_hash),
                    )
                self._conn.commit()
                return self.get(doc_id)
            except Exception:
                self._conn.rollback()
                raise

    def put(
        self,
        doc_id: str,
        filename: str,
        status: DocumentStatus,
        chunks: int,
        created_at: float,
        size_bytes: int,
        file_hash: str,
    ) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO documents "
                "(id, filename, status, chunks, created_at, size_bytes, file_hash) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (doc_id, filename, status, chunks, created_at, size_bytes, file_hash),
            )
            self._conn.commit()

    def get(self, doc_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return dict(row) if row else None

    def find_by_filename(self, filename: str) -> dict | None:
        """Find document by exact filename."""
        row = self._conn.execute(
            "SELECT * FROM documents WHERE filename = ? LIMIT 1", (filename,)
        ).fetchone()
        return dict(row) if row else None

    def find_by_file_hash(self, file_hash: str) -> dict | None:
        """Find document by exact file hash."""
        row = self._conn.execute(
            "SELECT * FROM documents WHERE file_hash = ? LIMIT 1", (file_hash,)
        ).fetchone()
        return dict(row) if row else None

    def update_status(self, doc_id: str, status: DocumentStatus, chunks: int = 0) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE documents SET status = ?, chunks = ? WHERE id = ?",
                (status, chunks, doc_id),
            )
            self._conn.commit()

    def delete(self, doc_id: str) -> bool:
        with self._lock:
            self.retire(doc_id)
            cursor = self._conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            self._conn.commit()
            return cursor.rowcount > 0

    def begin_ingestion(self, doc_id: str, generation: str) -> None:
        """Withdraw visibility before any index mutation, under the caller's lease."""
        if not generation:
            raise ValueError("Generation is required")
        with self._lock, self._conn:
            row = self.get(doc_id)
            if row is None:
                raise ValueError("Unknown document")
            self._conn.execute(
                "INSERT OR REPLACE INTO document_publication VALUES (?, ?, ?, ?, 'processing', '[]')",
                (doc_id, row["filename"], row["file_hash"], generation),
            )
            self._conn.execute(
                "UPDATE documents SET status='processing', chunks=0 WHERE id=?", (doc_id,)
            )

    def set_manifest(self, doc_id: str, generation: str, chunks: list[str]) -> None:
        if (
            not chunks
            or any(not isinstance(c, str) or not c for c in chunks)
            or len(set(chunks)) != len(chunks)
        ):
            raise ValueError("Invalid chunk manifest")
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "UPDATE document_publication SET manifest=? WHERE document_id=? AND generation=? AND state='processing'",
                (json.dumps(chunks), doc_id, generation),
            )
            if cursor.rowcount != 1:
                raise ValueError("Stale ingestion attempt")

    def publish_ingestion(self, doc_id: str, generation: str) -> None:
        """Publish only after the caller has verified all mandatory indexes."""
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT * FROM document_publication WHERE document_id=?", (doc_id,)
            ).fetchone()
            if row is None or row["generation"] != generation or row["state"] != "processing":
                raise ValueError("Stale ingestion attempt")
            manifest = json.loads(row["manifest"])
            if not manifest:
                raise ValueError("Unverified empty ingestion")
            cursor = self._conn.execute(
                "UPDATE documents SET status='indexed', chunks=? WHERE id=?",
                (len(manifest), doc_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("Document was removed")
            self._conn.execute(
                "UPDATE document_publication SET state='indexed' WHERE document_id=?", (doc_id,)
            )

    def retire(self, doc_id: str, state: str = "deleted") -> None:
        """Keep a durable tombstone even after the listing row is removed."""
        with self._lock, self._conn:
            row = self.get(doc_id)
            if row is not None:
                self._conn.execute(
                    "INSERT OR IGNORE INTO document_publication VALUES (?, ?, ?, '', ?, '[]')",
                    (doc_id, row["filename"], row["file_hash"], state),
                )
                self._conn.execute("UPDATE documents SET status='failed' WHERE id=?", (doc_id,))
            self._conn.execute(
                "UPDATE document_publication SET state=? WHERE document_id=?", (state, doc_id)
            )

    def covers_published_file(
        self, name, document_id, file_hash, generation, chunks, *, title=None
    ) -> bool:
        """Check the complete chunk set of one unambiguous, currently indexed file."""
        # 未带扩展名的中文标题可能同时指向多份文件，和发布清单在同一快照中判断。
        predicate, args = "d.filename=?", (name,)
        if title:
            predicate, args = "(d.filename=? OR d.filename GLOB ?)", (title, title + ".*")
        with self._lock:
            rows = self._conn.execute(
                "SELECT d.id, d.file_hash, p.generation, p.manifest, d.filename FROM documents d "
                "LEFT JOIN document_publication p ON p.document_id=d.id AND p.state='indexed' "
                "AND p.filename=d.filename AND p.file_hash=d.file_hash "
                f"WHERE {predicate} AND d.status='indexed' LIMIT 2",
                args,
            ).fetchall()
        if (
            len(rows) != 1
            or rows[0][4] != name
            or tuple(rows[0][:3]) != (document_id, file_hash, generation)
        ):
            return False
        manifest = json.loads(rows[0][3])
        return (
            bool(chunks)
            and len(manifest) == len(chunks)
            and all(
                chunk in chunks and chunk_identity(document_id, ordinal, chunks[chunk]) == chunk
                for ordinal, chunk in enumerate(manifest)
            )
        )

    def visible_metadata(self, metadata: list[dict]) -> list[bool]:
        """Read current publication state; source-only managed hits fail closed."""
        markdown_dir = Path(__file__).resolve().parents[1] / "md"
        requested = []
        for item in metadata:
            source = str(item.get("source") or "")
            path = Path(source)
            if path.is_absolute() and path.parent == markdown_dir:
                source = path.name
            fields = ("document_id", "file_hash", "ingestion_generation", "chunk_id")
            requested.append((source, *(str(item.get(field) or "") for field in fields)))
        keys = list(dict.fromkeys(row[:-1] for row in requested))
        decisions = {}
        with self._lock, self._conn:
            self._conn.execute("BEGIN")
            for offset in range(0, len(keys), 200):
                batch = keys[offset : offset + 200]
                values = ",".join("(?, ?, ?, ?)" for _ in batch)
                rows = self._conn.execute(
                    f"""
                    WITH hits(source, id, hash, generation) AS (VALUES {values})
                    SELECT h.*, CASE
                        WHEN p.state='indexed' AND p.filename=h.source AND p.file_hash=h.hash
                            AND p.generation=h.generation THEN p.manifest END AS manifest,
                        CASE WHEN h.id!='' OR h.generation!='' THEN 0
                            WHEN h.source!='' AND EXISTS (
                                SELECT 1 FROM document_publication WHERE filename=h.source) THEN 0
                            WHEN h.hash!='' AND EXISTS (
                                SELECT 1 FROM document_publication WHERE file_hash=h.hash) THEN 0
                            ELSE NOT EXISTS (
                                SELECT 1 FROM documents WHERE status!='indexed'
                                  AND (filename=h.source OR (h.hash!='' AND file_hash=h.hash))
                            ) END AS legacy
                    FROM hits h LEFT JOIN document_publication p ON p.document_id=h.id
                        AND (h.id!='' OR h.source!='' OR h.hash!='')
                """,
                    tuple(value for key in batch for value in key),
                )
                for source, doc_id, file_hash, generation, manifest, legacy in rows:
                    decisions[source, doc_id, file_hash, generation] = (
                        bool(legacy),
                        frozenset(json.loads(manifest)) if manifest is not None else (),
                    )
        visible = []
        for row in requested:
            legacy, manifest = decisions[row[:-1]]
            visible.append(legacy or row[-1] in manifest)
        return visible

    def source_deleted(self, filename: str, document_id: str | None = None) -> bool:
        """Prevent automatic legacy adoption from resurrecting a user deletion."""
        with self._lock:
            return (
                self._conn.execute(
                    "SELECT 1 FROM document_publication WHERE filename=? AND state='deleted'"
                    + (" AND document_id=?" if document_id is not None else "")
                    + " LIMIT 1",
                    (filename, document_id) if document_id is not None else (filename,),
                ).fetchone()
                is not None
            )

    def list_all(self, skip: int = 0, limit: int = 20) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM documents ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, skip),
        ).fetchall()
        return [dict(r) for r in rows]

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM documents").fetchone()
        return row[0] if row else 0

    def contains(self, doc_id: str) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM documents WHERE id = ? LIMIT 1", (doc_id,)
        ).fetchone()
        return row is not None


# Module-level singleton
_registry: DocumentRegistry | None = None
_registry_lock = threading.RLock()


def get_document_registry() -> DocumentRegistry:
    """Get or create the document registry singleton."""
    global _registry
    with _registry_lock:
        if _registry is None:
            _registry = DocumentRegistry()
        return _registry


def reset_document_registry() -> None:
    """Close and clear the shared singleton (mainly for tests)."""
    global _registry
    with _registry_lock:
        if _registry is not None:
            _registry.close()
        _registry = None
