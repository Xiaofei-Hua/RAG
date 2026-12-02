"""
Parent-document store for small-to-big retrieval.

Industrial RAG retrieves with SMALL chunks (precise semantic match) but feeds
the generator the BIGGER context that surrounds the match (a full section /
paragraph) so the answer has complete context rather than a fragment.

This store keeps the mapping ``child chunk -> parent text`` in SQLite. The
retriever stores small chunks in Milvus with a ``parent_id`` metadata field;
``expand_to_parents`` then turns a list of small-chunk hits into their parent
documents (de-duplicated), preserving the child's relevance score on the
parent.

Keyed by ``parent_id`` which is stable per (source file, section index) — so
re-indexing the same source regenerates the same parent ids.
"""

from __future__ import annotations

import hashlib
import threading
import time
from pathlib import Path

from langchain_core.documents import Document

from documents.sqlite_store import SQLiteStore
from utils.log_utils import log

__all__ = [
    "ParentStore",
    "make_parent_id",
    "expand_to_parents",
    "get_parent_store",
    "resolve_parent_document",
]

# Module-level path so tests/conftest.py can redirect it to tmp_path
# (AGENTS.md §6/§10 persistence contract).
DEFAULT_DB_PATH = "./data/parent_store.db"


def make_parent_id(source: str, section_index: int) -> str:
    """Stable parent id for a (source, section index) pair."""
    raw = f"{source}::{int(section_index)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def resolve_parent_document(source: str, documents: list[dict]) -> dict | None:
    """Resolve canonical or proven legacy source identities without basename guessing."""
    if not source:
        return None
    path = Path(source)
    markdown_dir = Path(__file__).resolve().parents[1] / "md"
    matches = []
    for document in documents:
        filename = document.get("filename")
        if not filename:
            continue
        canonical = source == filename or path == markdown_dir / filename
        legacy = (
            path.is_absolute()
            and bool(document.get("id"))
            and path.name == f"{document['id']}_{filename}"
        )
        if legacy and any(
            other.get("filename") == path.name and other is not document for other in documents
        ):
            raise ValueError("Ambiguous parent source; restore source ownership or re-upload")
        if canonical or legacy:
            matches.append(document)
    if len(matches) > 1:
        raise ValueError("Ambiguous parent source; restore source ownership or re-upload")
    return matches[0] if matches else None


class ParentStore(SQLiteStore):
    """Thread-safe SQLite store of parent documents keyed by parent_id."""

    def __init__(self, db_path: str | None = None):
        if db_path is None:
            db_path = DEFAULT_DB_PATH
        super().__init__(db_path)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS parents (
                parent_id   TEXT PRIMARY KEY,
                source      TEXT,
                title       TEXT,
                content     TEXT,
                created_at  REAL
            )
            """
        )
        self._conn.commit()

    _UPSERT = """INSERT OR REPLACE INTO parents (parent_id, source, title, content, created_at)
                 VALUES (?, ?, ?, ?, ?)"""

    def store(self, parent_id: str, content: str, source: str = "", title: str = "") -> None:
        with self._lock, self._conn:
            self._conn.execute(self._UPSERT, (parent_id, source, title, content, time.time()))

    def bind_generation(self, parent_ids, document, generation) -> dict[str, str]:
        """Publish one copy of each parsed parent under its generation-specific identity."""
        with self._lock, self._conn:
            parents = self.get_many(list(dict.fromkeys(filter(None, parent_ids))))
            bound = {
                raw: hashlib.sha256(f"{document['id']}:{generation}:{raw}".encode()).hexdigest()[
                    :32
                ]
                for raw in parents
            }
            self._conn.executemany(
                self._UPSERT,
                (
                    (bound[raw], document["filename"], row["title"], row["content"], time.time())
                    for raw, row in parents.items()
                ),
            )
            self.remove_ids(list(parents))
        return bound

    def get(self, parent_id: str) -> dict | None:
        row = self._row("SELECT * FROM parents WHERE parent_id = ?", (parent_id,))
        return dict(row) if row else None

    def get_many(self, parent_ids: list[str]) -> dict[str, dict]:
        if not parent_ids:
            return {}
        placeholders = ",".join("?" for _ in parent_ids)
        rows = self._rows(f"SELECT * FROM parents WHERE parent_id IN ({placeholders})", parent_ids)
        return {r["parent_id"]: dict(r) for r in rows}

    def list_all(self) -> list[dict]:
        """Return every persisted parent section for offline re-indexing."""
        rows = self._rows(
            "SELECT parent_id, source, title, content FROM parents ORDER BY parent_id"
        )
        return [dict(row) for row in rows]

    def set_source(self, parent_ids: list[str], source: str) -> None:
        """Normalize only the exact parent references produced by this ingestion."""
        with self._lock, self._conn:
            self._conn.executemany(
                "UPDATE parents SET source = ? WHERE parent_id = ?",
                [(source, parent_id) for parent_id in set(parent_ids)],
            )

    def remove_ids(self, parent_ids: list[str]) -> None:
        """Remove exact temporary parent identities produced by an ingestion."""
        with self._lock, self._conn:
            self._conn.executemany(
                "DELETE FROM parents WHERE parent_id=?", [(pid,) for pid in set(parent_ids)]
            )

    def remove_document(self, doc_id: str, documents: list[dict]) -> int:
        """Delete owned parents atomically; unresolved ownership never broadens the delete."""
        with self._lock, self._conn:
            rows = self._conn.execute("SELECT parent_id, source FROM parents").fetchall()
            parent_ids = []
            for row in rows:
                owner = resolve_parent_document(row["source"], documents)
                if owner is not None and owner.get("id") == doc_id:
                    parent_ids.append((row["parent_id"],))
            self._conn.executemany("DELETE FROM parents WHERE parent_id = ?", parent_ids)
        return len(parent_ids)


_store: ParentStore | None = None
_store_lock = threading.Lock()


def get_parent_store() -> ParentStore:
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                _store = ParentStore()
    return _store


def reset_parent_store() -> None:
    """Close and clear the shared singleton (mainly for tests)."""
    global _store
    if _store is not None:
        _store.close()
    _store = None


def expand_to_parents(
    children: list[Document],
    top_k: int | None = None,
) -> list[Document]:
    """
    Expand small-chunk hits to their parent documents.

    Args:
        children: retrieved small chunks; each should carry
            ``metadata["parent_id"]``. Chunks without a parent_id are passed
            through unchanged.
        top_k: cap on the number of returned parents (after de-dup).

    Returns:
        De-duplicated parent documents (preserving the highest child score on
        each parent), followed by any child that had no parent_id. Order is by
        descending child score.
    """
    if not children:
        return []

    # Group children by parent_id; track the best (max) score per parent.
    parent_best: dict[str, float | None] = {}
    parent_first: dict[str, Document] = {}
    parent_support: dict[str, list] = {}
    orphans: list[Document] = []

    for child in children:
        pid = None
        if isinstance(child.metadata, dict):
            pid = child.metadata.get("parent_id")
        if not pid:
            orphans.append(child)
            continue
        from core.retrieval.coverage import merge_support

        parent_support[pid] = merge_support(
            parent_support.get(pid), child.metadata.get("facet_support")
        )
        score = _norm(child.metadata.get("score"))
        current = parent_best.get(pid)
        if pid not in parent_best or (score is not None and (current is None or score > current)):
            parent_best[pid] = score
            parent_first[pid] = child

    if not parent_best:
        return orphans[:top_k] if top_k else orphans

    # Fetch parent texts.
    try:
        store = get_parent_store()
        parents = store.get_many(list(parent_best.keys()))
    except Exception as e:  # noqa: BLE001
        log.debug(f"parent store unavailable, returning children: {e}")
        return children[:top_k] if top_k else children

    # Build parent Documents, sorted by best child score desc.
    scored_pids = sorted(
        (pid for pid, score in parent_best.items() if score is not None),
        key=lambda pid: parent_best[pid],
        reverse=True,
    )
    ordered_pids = scored_pids + [pid for pid, score in parent_best.items() if score is None]
    expanded: list[Document] = []
    for pid in ordered_pids:
        parent = parents.get(pid)
        if not parent:
            # Parent text missing — fall back to the child chunk itself.
            expanded.append(parent_first[pid])
            continue
        child_meta = dict(parent_first[pid].metadata)
        score = parent_best[pid]
        if score is None:
            child_meta.pop("score", None)
        else:
            child_meta["score"] = score
        child_meta["parent_id"] = pid
        child_meta["expanded_from_child"] = True
        from core.retrieval.evidence import document_to_evidence

        child_meta["child_evidence"] = document_to_evidence(
            parent_first[pid], verify_retained_score=True
        )
        if parent_support.get(pid):
            child_meta["facet_support"] = parent_support[pid]
        expanded.append(Document(page_content=parent["content"], metadata=child_meta))

    # Append orphans (children without parent_id) after parents.
    expanded.extend(orphans)

    if top_k:
        expanded = expanded[:top_k]
    return expanded


def _norm(s) -> float | None:
    from core.retrieval.scoring import finite_real

    return finite_real(s)
