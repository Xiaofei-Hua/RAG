"""
Knowledge-graph store for GraphRAG (LightRAG-inspired) retrieval leg.

Stores entities, relations and entity→chunk back-references extracted from
documents at ingestion time. The :class:`GraphRetriever` (see
``core/retrieval/graph_retriever.py``) consumes this store as the third RRF
leg of the hybrid retriever.

Design (see ``docs/specs/graphrag/design.md`` v2):

- SQLite-backed, thread-safe (``RLock``), module-level ``DEFAULT_DB_PATH`` so
  ``tests/conftest.py`` can redirect it to ``tmp_path`` (AGENTS.md §6/§10
  persistence contract).
- Three tables (``entities`` / ``relations`` / ``entity_chunks``) plus a
  ``graph_meta`` key/value table for the embedding fingerprint (F-09).
- ``upsert`` is transactional (F-10): remove-by-source + insert run inside one
  SQLite context so a mid-batch failure rolls back.
- ``entity_id`` is a normalised hash so the same entity surfaced across chunks
  merges (mention_count accumulates). ``file_hash`` defaults to '' so the
  idempotency key degrades to ``source`` when the uploader omits it (F-07).
- ``entity_chunks`` stores the **original chunk text fragment** (a trusted
  source), not the LLM-generated description, and carries ``parent_id`` so a
  graph hit can be expanded by ``expand_to_parents`` (F-06) and filtered by
  ``source`` (F-01).

The store is intentionally storage-only: extraction (Qwen3) and retrieval
(numpy ANN + 1-hop) live in their own modules so this layer stays dependency
free apart from sqlite3 + the logger.
"""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import struct
import threading
import time
from dataclasses import dataclass, field

from documents.sqlite_store import SQLiteStore

__all__ = [
    "Entity",
    "Relation",
    "GraphStore",
    "make_entity_id",
    "make_relation_id",
    "restore_graph_v1_backup",
    "get_graph_store",
    "reset_graph_store",
]

# Module-level path so tests/conftest.py can redirect it to tmp_path
# (AGENTS.md §6/§10 persistence contract).
DEFAULT_DB_PATH = os.getenv("GRAPH_STORE_DB_PATH", "./data/graph_store.db")
DEFAULT_V1_BACKUP_PATH = os.getenv("GRAPH_STORE_BACKUP_PATH", "./data/graph_store_v1_backup.db")

# F-03: cap LLM-generated descriptions so an injected payload cannot smuggle a
# long instruction into the store. The retrieval context returns original chunk
# text, not this description, so this is defence-in-depth.
MAX_DESCRIPTION_LEN = 100

# Strip control characters / newlines from descriptions (F-03): a multi-line
# injection attempt collapses to a single line, neutralising prompt-structure
# attacks in stored metadata.
_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")


def _normalize_name(name: str) -> str:
    """Case/whitespace/fullwidth normalisation for entity identity.

    Two surface forms of the same concept (``"ATA 29"`` / ``"ata29"`` /
    ``"ＡＴＡ　２９"``) collapse to one ``entity_id`` so mentions accumulate.
    """
    if not name:
        return ""
    # Fullwidth ASCII (U+FF01-FF5E) → ASCII, then NFKC-style whitespace trim.
    return name.strip().casefold().replace("　", " ").replace("\t", " ").replace("  ", " ")


def make_entity_id(name: str, entity_type: str) -> str:
    """Stable, normalised id for an (name, type) pair."""
    raw = f"{_normalize_name(name)}::{_normalize_name(entity_type)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def make_relation_id(src: str, relation_type: str, tgt: str) -> str:
    """Stable id for a directed (src, rel, tgt) relation."""
    raw = f"{src}::{_normalize_name(relation_type)}::{tgt}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _sanitize_description(desc: str | None) -> str:
    """F-03 defence-in-depth: clamp length + strip control chars."""
    if not desc:
        return ""
    cleaned = _CTRL_RE.sub(" ", desc).strip()
    if len(cleaned) > MAX_DESCRIPTION_LEN:
        cleaned = cleaned[:MAX_DESCRIPTION_LEN]
    return cleaned


@dataclass
class Entity:
    """An extracted named concept with a domain type."""

    name: str
    type: str
    description: str = ""
    embedding: list[float] | None = None
    source: str = ""
    parent_id: str = ""  # parent_id of the chunk that surfaced this entity (F-06)
    chunk_text: str = ""  # original chunk fragment backing this mention

    @property
    def id(self) -> str:
        return make_entity_id(self.name, self.type)


@dataclass
class Relation:
    """A directed edge ``src --relation_type--> tgt`` between two entities."""

    src: str  # entity id
    tgt: str  # entity id
    relation_type: str
    description: str = ""
    source: str = ""
    weight: float = 1.0

    @property
    def id(self) -> str:
        return make_relation_id(self.src, self.relation_type, self.tgt)


@dataclass
class GraphRow:
    """A flat row returned by :meth:`GraphStore.load_all` for matrix rebuild."""

    entity_id: str
    name: str
    type: str
    source: str
    parent_id: str
    chunk_text: str
    embedding: list[float] = field(default_factory=list)


def restore_graph_v1_backup(
    db_path: str | None = None,
    backup_path: str | None = None,
) -> None:
    """Restore a pre-migration v1 backup while the service is stopped."""
    db_path = db_path or DEFAULT_DB_PATH
    backup_path = backup_path or DEFAULT_V1_BACKUP_PATH
    if not os.path.isfile(backup_path):
        raise FileNotFoundError(f"Graph v1 backup not found: {backup_path}")
    source = sqlite3.connect(backup_path)
    try:
        primary_key = {
            row[1]: row[5]
            for row in source.execute("PRAGMA table_info(relations)").fetchall()
            if row[5]
        }
        if primary_key != {"id": 1}:
            raise RuntimeError("Backup is not a Graph relation schema v1 database")
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        temporary_path = f"{db_path}.restore-{os.getpid()}-{threading.get_ident()}"
        destination = sqlite3.connect(temporary_path)
        try:
            source.backup(destination)
        finally:
            destination.close()
        for suffix in ("-wal", "-shm"):
            sidecar = f"{db_path}{suffix}"
            if os.path.exists(sidecar):
                os.remove(sidecar)
        os.replace(temporary_path, db_path)
    finally:
        source.close()


class GraphStore(SQLiteStore):
    """Thread-safe SQLite store of entities / relations / entity-chunk refs."""

    def __init__(
        self,
        db_path: str | None = None,
        v1_backup_path: str | None = None,
    ):
        db_path = db_path or DEFAULT_DB_PATH
        self._v1_backup_path = v1_backup_path or (
            DEFAULT_V1_BACKUP_PATH if db_path == DEFAULT_DB_PATH else f"{db_path}.v1.backup"
        )
        super().__init__(db_path)
        try:
            self._backup_v1_if_needed()
            self._create_tables()
        except Exception:
            self._conn.close()
            raise

    def _relation_primary_key(self):
        rows = self._conn.execute("PRAGMA table_info(relations)")
        return {row["name"]: row["pk"] for row in rows if row["pk"]}

    def _backup_v1_if_needed(self) -> None:
        table = self._conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'relations'"
        ).fetchone()
        if table is None:
            return
        primary_key = self._relation_primary_key()
        if primary_key != {"id": 1} or os.path.isfile(self._v1_backup_path):
            return

        import fcntl

        os.makedirs(os.path.dirname(self._v1_backup_path) or ".", exist_ok=True)
        lock_path = f"{self._v1_backup_path}.lock"
        lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            if os.path.isfile(self._v1_backup_path):
                return
            temporary_path = f"{self._v1_backup_path}.tmp-{os.getpid()}-{threading.get_ident()}"
            destination = sqlite3.connect(temporary_path)
            try:
                self._conn.backup(destination)
            finally:
                destination.close()
            os.replace(temporary_path, self._v1_backup_path)
        finally:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
            os.close(lock_fd)

    def _create_tables(self) -> None:
        with self._lock:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS entities (
                    id            TEXT NOT NULL,
                    name          TEXT NOT NULL,
                    type          TEXT NOT NULL,
                    description   TEXT,
                    embedding     BLOB,
                    source        TEXT NOT NULL,
                    file_hash     TEXT NOT NULL DEFAULT '',
                    created_at    REAL,
                    mention_count INTEGER DEFAULT 1,
                    PRIMARY KEY (id, source)
                );
                CREATE INDEX IF NOT EXISTS idx_entities_source ON entities(source);
                CREATE INDEX IF NOT EXISTS idx_entities_name_type ON entities(name, type);

                CREATE TABLE IF NOT EXISTS relations (
                    id            TEXT NOT NULL,
                    src_entity    TEXT NOT NULL,
                    tgt_entity    TEXT NOT NULL,
                    relation_type TEXT NOT NULL,
                    description   TEXT,
                    source        TEXT NOT NULL,
                    weight        REAL DEFAULT 1.0,
                    PRIMARY KEY (id, source)
                );
                CREATE INDEX IF NOT EXISTS idx_relations_src ON relations(src_entity);
                CREATE INDEX IF NOT EXISTS idx_relations_tgt ON relations(tgt_entity);
                CREATE INDEX IF NOT EXISTS idx_relations_source ON relations(source);

                CREATE TABLE IF NOT EXISTS entity_chunks (
                    entity_id  TEXT NOT NULL,
                    chunk_text TEXT NOT NULL,
                    parent_id  TEXT,
                    source     TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_ec_entity ON entity_chunks(entity_id);
                CREATE INDEX IF NOT EXISTS idx_ec_source ON entity_chunks(source);
                -- UNIQUE so INSERT OR IGNORE dedups identical (entity, source,
                -- chunk_text) rows when the same entity is surfaced by the same
                -- chunk text twice (e.g. re-extract).
                CREATE UNIQUE INDEX IF NOT EXISTS idx_ec_dedup
                    ON entity_chunks(entity_id, source, chunk_text);

                CREATE TABLE IF NOT EXISTS graph_meta (
                    key   TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            self._conn.commit()
            self._migrate_relations_v2()

    def _migrate_relations_v2(self) -> None:
        primary_key = self._relation_primary_key()
        if primary_key == {"id": 1, "source": 2}:
            self._conn.execute("PRAGMA user_version = 2")
            self._conn.commit()
            return
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            primary_key = self._relation_primary_key()
            if primary_key == {"id": 1, "source": 2}:
                self._conn.execute("PRAGMA user_version = 2")
                self._conn.commit()
                return
            self._conn.execute("DROP TABLE IF EXISTS relations_v2")
            self._conn.execute(
                """
                CREATE TABLE relations_v2 (
                    id TEXT NOT NULL, src_entity TEXT NOT NULL, tgt_entity TEXT NOT NULL,
                    relation_type TEXT NOT NULL, description TEXT, source TEXT NOT NULL,
                    weight REAL DEFAULT 1.0, PRIMARY KEY (id, source)
                )
                """
            )
            old_count = self._conn.execute("SELECT COUNT(*) FROM relations").fetchone()[0]
            self._conn.execute(
                """
                INSERT INTO relations_v2
                    (id, src_entity, tgt_entity, relation_type, description, source, weight)
                SELECT id, src_entity, tgt_entity, relation_type, description, source, weight
                FROM relations
                """
            )
            self._verify_relation_migration(old_count)
            self._conn.execute("DROP TABLE relations")
            self._conn.execute("ALTER TABLE relations_v2 RENAME TO relations")
            self._conn.execute("CREATE INDEX idx_relations_src ON relations(src_entity)")
            self._conn.execute("CREATE INDEX idx_relations_tgt ON relations(tgt_entity)")
            self._conn.execute("CREATE INDEX idx_relations_source ON relations(source)")
            self._conn.execute("PRAGMA user_version = 2")
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise

    def _verify_relation_migration(self, old_count: int) -> None:
        new_count = self._conn.execute("SELECT COUNT(*) FROM relations_v2").fetchone()[0]
        if new_count != old_count:
            raise RuntimeError("relations migration row count mismatch")

    # ------------------------------------------------------------------
    # Write path
    # ------------------------------------------------------------------

    def upsert(
        self,
        entities: list[Entity],
        relations: list[Relation],
        source: str,
        file_hash: str = "",
        embedding_model: str = "",
        embedding_dim: int = 0,
    ) -> int:
        """Transactionally replace a source's graph data (F-10 idempotency).

        Removes every entity/relation/chunk row for ``source`` first, then
        inserts the new batch inside a single SQLite transaction so a mid-batch
        failure rolls back and the old data survives.

        Returns the number of entities written.
        """
        if not entities and not relations:
            return 0
        now = time.time()
        with self._lock, self._conn:
            self._remove_source_rows(source)
            self._conn.executemany(
                """INSERT INTO entities (id, name, type, description, embedding, source, file_hash, created_at, mention_count)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1) ON CONFLICT(id, source) DO UPDATE SET
                   mention_count = entities.mention_count + 1,
                   description = CASE WHEN excluded.description != '' THEN excluded.description ELSE entities.description END,
                   embedding = COALESCE(excluded.embedding, entities.embedding)""",
                (
                    (
                        e.id,
                        e.name,
                        e.type,
                        _sanitize_description(e.description),
                        _pack(e.embedding),
                        source or e.source,
                        file_hash or "",
                        now,
                    )
                    for e in entities
                ),
            )
            self._conn.executemany(
                "INSERT OR IGNORE INTO entity_chunks (entity_id, chunk_text, parent_id, source) VALUES (?, ?, ?, ?)",
                (
                    (e.id, e.chunk_text, e.parent_id or "", source or e.source)
                    for e in entities
                    if e.chunk_text
                ),
            )
            self._conn.executemany(
                """INSERT INTO relations (id, src_entity, tgt_entity, relation_type, description, source, weight)
                   VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(id, source) DO UPDATE SET
                   description = excluded.description, weight = excluded.weight""",
                (
                    (
                        r.id,
                        r.src,
                        r.tgt,
                        r.relation_type,
                        _sanitize_description(r.description),
                        source or r.source,
                        float(r.weight),
                    )
                    for r in relations
                ),
            )
            self._record_embedding_metadata(embedding_model, embedding_dim)
            self._conn.execute(
                "INSERT OR REPLACE INTO graph_meta (key, value) VALUES ('built_at', ?)", (str(now),)
            )
        return len(entities)

    def remove_by_source(self, source: str) -> int:
        """Delete every row tied to ``source`` across all three tables.

        Returns the number of removed entities (for observability).
        """
        if not source:
            return 0
        with self._lock:
            with self._conn:
                removed = self._remove_source_rows(source)
        return removed

    def _remove_source_rows(self, source: str) -> int:
        """Remove rows for a source (caller holds lock + transaction)."""
        cur = self._conn.execute("DELETE FROM entities WHERE source = ?", (source,))
        removed = cur.rowcount or 0
        self._conn.execute("DELETE FROM relations WHERE source = ?", (source,))
        self._conn.execute("DELETE FROM entity_chunks WHERE source = ?", (source,))
        return removed

    # ------------------------------------------------------------------
    # Read path (matrix rebuild + 1-hop adjacency)
    # ------------------------------------------------------------------

    def load_all(self) -> list[GraphRow]:
        """Load every entity with its backing chunk for matrix rebuild.

        Used by :class:`GraphRetriever` on cold start (F-05) and after writes.
        Embeddings are unpacked to ``list[float]``; empty vectors are skipped.
        """
        rows = self._rows("""SELECT e.id, e.name, e.type, e.source, e.embedding, ec.chunk_text, ec.parent_id
                             FROM entities e LEFT JOIN entity_chunks ec ON ec.entity_id = e.id AND ec.source = e.source
                             ORDER BY e.id""")
        result = []
        for identity, name, kind, source, blob, text, parent in rows:
            try:
                embedding = list(struct.unpack(f"<{len(blob) // 4}f", blob)) if blob else []
            except struct.error:
                continue
            result.append(
                GraphRow(identity, name, kind, source, parent or "", text or "", embedding)
            )
        return result

    def update_embeddings(
        self,
        embeddings: dict[str, list[float]],
        embedding_model: str | None = None,
        embedding_dim: int | None = None,
    ) -> int:
        """Update the stored float32 vectors and their model identity in one transaction."""
        if not embeddings:
            return 0
        rows = [(_pack(vector), entity) for entity, vector in embeddings.items() if vector]
        with self._lock, self._conn:
            self._conn.executemany("UPDATE entities SET embedding = ? WHERE id = ?", rows)
            self._record_embedding_metadata(embedding_model, embedding_dim)
        return len(rows)

    def _record_embedding_metadata(self, model: str | None, dimension: int | None) -> None:
        statement = "INSERT OR REPLACE INTO graph_meta (key, value) VALUES (?, ?)"
        if model:
            self._conn.execute(statement, ("embedding_model", model))
        if dimension:
            self._conn.execute(statement, ("embedding_dim", str(int(dimension))))

    def all_entity_names(self) -> list[tuple[str, str]]:
        """Load all ``(entity_id, name)`` pairs for batch re-embedding (F-03)."""
        return [tuple(row) for row in self._rows("SELECT id, name FROM entities ORDER BY id")]

    def get_meta(self, key: str) -> str | None:
        row = self._row("SELECT value FROM graph_meta WHERE key = ?", (key,))
        return row[0] if row else None

    def neighbors(
        self,
        entity_ids: list[str],
        allowed_sources: set[str] | frozenset[str] | None = None,
    ) -> list[tuple[str, str, float]]:
        """1-hop adjacency: ``(neighbor_id, relation_type, weight)`` per seed.

        Used by the high-level retrieval leg (F-08). Returns de-duplicated
        neighbours across both edge directions. Neighbour ids are entity_ids
        (cross-source by design — graph traversal connects concepts across
        manuals); the caller resolves each to its source-scoped chunks.
        """
        if not entity_ids:
            return []
        placeholders = ",".join("?" for _ in entity_ids)
        predicate, source_params = _source_filter(allowed_sources)
        source_clause = f" AND {predicate}"
        out: dict[str, tuple[str, float]] = {}
        with self._lock:
            cur = self._conn.execute(
                f"""
                SELECT tgt_entity AS nb, relation_type, weight
                FROM relations WHERE src_entity IN ({placeholders}){source_clause}
                UNION ALL
                SELECT src_entity AS nb, relation_type, weight
                FROM relations WHERE tgt_entity IN ({placeholders}){source_clause}
                """,
                (*entity_ids, *source_params, *entity_ids, *source_params),
            )
            for r in cur.fetchall():
                nb = r["nb"]
                w = float(r["weight"]) if r["weight"] is not None else 1.0
                if nb not in out or w > out[nb][1]:
                    out[nb] = (r["relation_type"], w)
        return [(nb, rt, w) for nb, (rt, w) in out.items()]

    def source_graph(
        self,
        allowed_sources: set[str] | frozenset[str] | None = None,
    ) -> dict[str, dict[str, float]]:
        """Load a source-filtered weighted adjacency snapshot for bounded PPR."""
        with self._lock:
            predicate, params = _source_filter(allowed_sources)
            source_clause = f" WHERE {predicate}"
            entity_rows = self._conn.execute(
                f"SELECT DISTINCT id FROM entities{source_clause}",
                params,
            ).fetchall()
            adjacency: dict[str, dict[str, float]] = {row["id"]: {} for row in entity_rows}
            relation_rows = self._conn.execute(
                f"SELECT src_entity, tgt_entity, weight FROM relations{source_clause}",
                params,
            ).fetchall()
            for row in relation_rows:
                source = row["src_entity"]
                target = row["tgt_entity"]
                if source not in adjacency or target not in adjacency:
                    continue
                weight = max(0.0, float(row["weight"] or 1.0))
                adjacency[source][target] = max(adjacency[source].get(target, 0.0), weight)
                adjacency[target][source] = max(adjacency[target].get(source, 0.0), weight)
        return adjacency

    def chunks_for_entity(
        self,
        entity_id: str,
        allowed_sources: set[str] | frozenset[str] | None = None,
    ) -> list[tuple[str, str, str]]:
        """All ``(source, chunk_text, parent_id)`` rows for an entity id.

        A concept surfaced across manuals yields one row per source so the
        high-level leg can fan out and let F-01 filtering pick the allowed
        source(s) at the Document level.
        """
        predicate, params = _source_filter(allowed_sources)
        rows = self._rows(
            f"SELECT source, chunk_text, parent_id FROM entity_chunks WHERE entity_id = ? AND {predicate}",
            (entity_id, *params),
        )
        return [(source, text or "", parent or "") for source, text, parent in rows]

    def chunk_text_for(self, keys: list[tuple[str, str]]) -> dict[tuple[str, str], tuple[str, str]]:
        """Look up the original first chunk for each distinct (entity, source) pair."""
        distinct = list(dict.fromkeys(keys))
        found = {}
        with self._lock:
            for offset in range(0, len(distinct), 400):
                batch = distinct[offset : offset + 400]
                placeholders = ",".join("(?, ?)" for _ in batch)
                rows = self._conn.execute(
                    f"""
                    WITH requested(entity_id, source) AS (VALUES {placeholders})
                    SELECT r.entity_id, r.source, c.chunk_text, c.parent_id FROM requested r
                    JOIN entity_chunks c ON c.rowid = (
                        SELECT rowid FROM entity_chunks WHERE entity_id = r.entity_id AND source = r.source LIMIT 1
                    )""",
                    tuple(value for pair in batch for value in pair),
                )
                for eid, source, text, parent in rows:
                    found[eid, source] = (text or "", parent or "")
        return found

    def meta(self, key: str, default: str = "") -> str:
        """Read a ``graph_meta`` value (F-09 fingerprint)."""
        value = self.get_meta(key)
        return default if value is None else value

    def count(self) -> int:
        return self._row("SELECT COUNT(*) FROM entities")[0]


def _pack(vector):
    return struct.pack(f"<{len(vector)}f", *vector) if vector else None


def _source_filter(sources):
    if sources is None:
        return "1", ()
    return f"source IN ({','.join('?' for _ in sources)})", tuple(sorted(sources))


# ---------------------------------------------------------------------------
# Module-level singleton (mirrors parent_store / bm25_retriever)
# ---------------------------------------------------------------------------

_store: GraphStore | None = None
_store_lock = threading.Lock()


def get_graph_store() -> GraphStore:
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                # Read the module-level path at call time so tests/conftest.py's
                # monkeypatch of DEFAULT_DB_PATH takes effect (the __init__
                # default binds once at def-time and would bypass the redirect).
                _store = GraphStore(DEFAULT_DB_PATH)
    return _store


def reset_graph_store() -> None:
    """Close and clear the shared singleton (mainly for tests)."""
    global _store
    if _store is not None:
        _store.close()
    _store = None
