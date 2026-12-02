from __future__ import annotations

import json
import threading

from agent.memory.types import MemoryEntry, MemoryQuery, MemoryType
from agent.memory.vector_cache import MemoryVectorCache
from agent.memory_db import AgentMemoryDatabase
from core import request_budget as work
from utils.log_utils import log

DEFAULT_DB_PATH = "./data/agent_memory.db"


class MemoryStore(AgentMemoryDatabase):
    def __init__(self, db_path: str | None = None):
        super().__init__(DEFAULT_DB_PATH if db_path is None else db_path)
        self._vectors = MemoryVectorCache()
        with self._lock:
            self._init_table()

    def _init_table(self):
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS agent_memory (
                id TEXT PRIMARY KEY,
                memory_type TEXT,
                content TEXT,
                metadata_json TEXT,
                created_at REAL,
                access_count INT DEFAULT 0,
                relevance_score REAL DEFAULT 1.0
            )
        """)
        self._conn.commit()

    def store(self, entry: MemoryEntry) -> str:
        with self._locked():
            self._conn.execute(
                "INSERT INTO agent_memory (id, memory_type, content, metadata_json, created_at, access_count, relevance_score) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    entry.id,
                    entry.memory_type.value,
                    entry.content,
                    json.dumps(entry.metadata),
                    entry.created_at,
                    entry.access_count,
                    entry.relevance_score,
                ),
            )
            self._conn.commit()
        log.debug(f"MemoryStore: stored memory {entry.id}")
        return entry.id

    def retrieve(self, query: MemoryQuery) -> list[MemoryEntry]:
        """Try semantic retrieval before falling back to a substring match."""
        try:
            semantic = self.retrieve_semantic(query)
            if semantic is not None:
                return semantic
        except Exception as e:  # noqa: BLE001
            log.debug(f"Semantic memory retrieve unavailable, using LIKE: {e}")

        work.check_active()
        return self._retrieve_like(query)

    def retrieve_semantic(self, query: MemoryQuery) -> list[MemoryEntry] | None:
        """Rank outside the database lock, then confirm that selected rows are still current."""
        sql, params = self._candidate_query(query, semantic=True)
        sql += " LIMIT 500"
        with self._locked():
            if self._conn is None:
                return []
            rows = self._conn.execute(sql, params).fetchall()
        if not rows:
            return []

        try:
            from models.embedding_models import get_local_embeddings

            emb = get_local_embeddings()
            contents = [r["content"] for r in rows]
            sims = self._vectors.similarities(emb, contents, query.query)
        except Exception as e:  # noqa: BLE001
            log.debug(f"Embedding retrieval failed: {e}")
            return None  # signal fallback

        ranked = [rows[i] for i in sorted(range(len(rows)), key=sims.__getitem__, reverse=True)]
        with self._locked():
            work.check_active()
            if self._conn is None or query.limit <= 0:
                return []
            allowed_types = {mt.value for mt in query.memory_types or []}
            hits = []
            size = min(query.limit, 500)
            with self._conn:
                self._conn.execute("BEGIN IMMEDIATE")
                for offset in range(0, len(ranked), size):
                    batch = ranked[offset : offset + size]
                    ids = [row["id"] for row in batch]
                    live = {row["id"]: row for row in self._rows_by_id(ids)}
                    for row in batch:
                        current = live.get(row["id"])
                        if current is None or current["content"] != row["content"]:
                            continue
                        if current["relevance_score"] < query.min_relevance:
                            continue
                        if not allowed_types or current["memory_type"] in allowed_types:
                            hits.append(current)
                            if len(hits) == query.limit:
                                return self._record_hits(hits)
                return self._record_hits(hits)

    @staticmethod
    def _candidate_query(query, *, semantic):
        conditions, params = [], []
        if not semantic:
            conditions.append("content LIKE ?")
            params.append(f"%{query.query}%")
        if semantic or query.min_relevance > 0:
            conditions.append("relevance_score >= ?")
            params.append(query.min_relevance)
        if query.memory_types:
            placeholders = ",".join("?" for _ in query.memory_types)
            conditions.append(f"memory_type IN ({placeholders})")
            params.extend(mt.value for mt in query.memory_types)
        columns = "id, content" if semantic else "*"
        return f"SELECT {columns} FROM agent_memory WHERE " + " AND ".join(conditions), params

    def _rows_by_id(self, ids):
        placeholders = ",".join("?" for _ in ids)
        return self._conn.execute(f"SELECT * FROM agent_memory WHERE id IN ({placeholders})", ids)

    def _record_hits(self, rows):
        entries = [self._row_to_entry(row) for row in rows]
        for start in range(0, len(entries), 500):
            ids = [entry.id for entry in entries[start : start + 500]]
            placeholders = ",".join("?" for _ in ids)
            self._conn.execute(
                "UPDATE agent_memory SET access_count = access_count + 1 "
                f"WHERE id IN ({placeholders})", ids,
            )
        return entries

    def _retrieve_like(self, query: MemoryQuery) -> list[MemoryEntry]:
        sql, params = self._candidate_query(query, semantic=False)
        sql += " ORDER BY relevance_score DESC, access_count DESC LIMIT ?"
        with self._locked():
            if self._conn is None:
                return []
            with self._conn:
                self._conn.execute("BEGIN IMMEDIATE")
                return self._record_hits(self._conn.execute(sql, (*params, query.limit)))

    def update(self, id: str, updates: dict) -> bool:
        if not updates:
            return False
        set_clauses = []
        values = []
        for key, val in updates.items():
            if key == "metadata":
                set_clauses.append("metadata_json = ?")
                values.append(json.dumps(val))
            elif key == "memory_type":
                set_clauses.append("memory_type = ?")
                values.append(val.value if isinstance(val, MemoryType) else val)
            else:
                set_clauses.append(f"{key} = ?")
                values.append(val)
        values.append(id)
        with self._locked():
            cursor = self._conn.execute(
                f"UPDATE agent_memory SET {', '.join(set_clauses)} WHERE id = ?",
                values,
            )
            self._conn.commit()
            return cursor.rowcount > 0

    def delete(self, id: str) -> bool:
        with self._locked():
            cursor = self._conn.execute("DELETE FROM agent_memory WHERE id = ?", (id,))
            self._conn.commit()
            return cursor.rowcount > 0

    def get_by_id(self, id: str) -> MemoryEntry | None:
        with self._locked():
            row = self._conn.execute("SELECT * FROM agent_memory WHERE id = ?", (id,)).fetchone()
            return self._row_to_entry(row) if row else None

    def _row_to_entry(self, row) -> MemoryEntry:
        return MemoryEntry(
            id=row["id"],
            memory_type=MemoryType(row["memory_type"]),
            content=row["content"],
            metadata=json.loads(row["metadata_json"]) if row["metadata_json"] else {},
            created_at=row["created_at"],
            access_count=row["access_count"],
            relevance_score=row["relevance_score"],
        )

    def close(self) -> None:
        with self._lock:
            if self._conn is None:
                return
            super().close()
        self._vectors.close()


_memory_store: MemoryStore | None = None
_memory_store_lock = threading.RLock()


def get_memory_store() -> MemoryStore:
    global _memory_store
    with _memory_store_lock:
        if _memory_store is None:
            _memory_store = MemoryStore()
        return _memory_store


def reset_memory_store() -> None:
    """Close and clear the shared singleton (mainly for tests)."""
    global _memory_store
    with _memory_store_lock:
        if _memory_store is not None:
            _memory_store.close()
        _memory_store = None
