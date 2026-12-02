"""SQLite lifecycle for a source's active retrieval index generation."""

from __future__ import annotations

import sqlite3
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from typing import Generic, TypeVar

from documents.sqlite_store import SQLiteStore

Index = TypeVar("Index", bound="GenerationStore")


class DefaultIndex(Generic[Index]):
    """Process-local optional index, detached before its backing store is closed."""

    def __init__(self, factory: Callable[[], Index]):
        self._factory = factory
        self._lock = threading.Lock()
        self._index: Index | None = None

    def get(self) -> Index:
        if self._index is None:
            with self._lock:
                if self._index is None:
                    self._index = self._factory()
        return self._index

    def reset(self) -> None:
        previous, self._index = self._index, None
        if previous is not None:
            with suppress(Exception):
                previous.close()


class GenerationStore(SQLiteStore):
    _generations: str
    _active: str
    _label: str

    def _open_index(self, path: str) -> None:
        super().__init__(path)
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode = WAL")

    def _create_schema(self):
        extra = ", ".join(f"{key} TEXT NOT NULL" for key in self._identity_columns)
        self._conn.executescript(f"""
            CREATE TABLE IF NOT EXISTS {self._generations} (
                generation_id TEXT PRIMARY KEY, source TEXT NOT NULL, {extra},
                status TEXT NOT NULL CHECK(status IN ('building', 'ready', 'retired')),
                created_at REAL NOT NULL, ready_at REAL, retired_at REAL
            );
            CREATE INDEX IF NOT EXISTS idx_{self._label.lower()}_generation_source
                ON {self._generations}(source, status);
            CREATE TABLE IF NOT EXISTS {self._active} (
                source TEXT PRIMARY KEY,
                generation_id TEXT NOT NULL REFERENCES {self._generations}(generation_id)
            );
            {self._data_schema}
            PRAGMA user_version = 1;
        """)

    def _stage_generation(self, generation, source, *identities):
        columns = ", ".join(self._identity_columns)
        placeholders = ", ".join("?" for _ in identities)
        self._conn.execute(
            f"INSERT INTO {self._generations} (generation_id, source, {columns}, status, created_at)"
            f" VALUES (?, ?, {placeholders}, 'building', ?)",
            (generation, source, *identities, time.time()),
        )

    def _active_rows(self, sources, **identities):
        clauses = ["g.status = 'ready'"]
        params = list(sorted(sources))
        if params:
            clauses.append(f"g.source IN ({','.join('?' for _ in params)})")
        for key in self._identity_columns:
            value = identities.get(key)
            if value is not None:
                clauses.append(f"g.{key} = ?")
                params.append(value)
        return self._conn.execute(
            f"SELECT d.*, g.source, {', '.join('g.' + key for key in self._identity_columns)}"
            f" FROM {self._active} a JOIN {self._generations} g ON g.generation_id = a.generation_id"
            f" JOIN {self._items} d ON d.generation_id = g.generation_id"
            f" WHERE {' AND '.join(clauses)}",
            params,
        ).fetchall()

    def _building_generation(self, generation_id: str) -> sqlite3.Row:
        row = self._conn.execute(
            f"SELECT * FROM {self._generations} WHERE generation_id = ?", (generation_id,)
        ).fetchone()
        if row is None:
            raise ValueError(f"{self._label} generation does not exist")
        if row["status"] != "building":
            raise ValueError(f"only a building {self._label} generation can be published")
        return row

    def _activate_generation(self, source: str, generation_id: str) -> None:
        """Update both generation states and the pointer inside the caller's transaction."""
        now = time.time()
        self._conn.execute(
            f"UPDATE {self._generations} SET status = 'retired', retired_at = ? "
            f"WHERE generation_id = (SELECT generation_id FROM {self._active} WHERE source = ?) "
            "AND generation_id != ? AND status = 'ready'",
            (now, source, generation_id),
        )
        self._conn.execute(
            f"UPDATE {self._generations} SET status = 'ready', ready_at = ?, retired_at = NULL "
            "WHERE generation_id = ?",
            (now, generation_id),
        )
        self._conn.execute(
            f"INSERT INTO {self._active}(source, generation_id) VALUES (?, ?) "
            "ON CONFLICT(source) DO UPDATE SET generation_id = excluded.generation_id",
            (source, generation_id),
        )

    def generation_status(self, generation_id: str) -> str | None:
        with self._lock:
            row = self._conn.execute(
                f"SELECT status FROM {self._generations} WHERE generation_id = ?", (generation_id,)
            ).fetchone()
        return row["status"] if row else None

    def _remove_generations(self, source: str) -> int:
        with self._lock, self._conn:
            removed = self._conn.execute(f"DELETE FROM {self._active} WHERE source = ?", (source,))
            self._conn.execute(f"DELETE FROM {self._generations} WHERE source = ?", (source,))
        return removed.rowcount

    def _remove_expired_generations(self, cutoff: float) -> int:
        with self._lock, self._conn:
            return self._conn.execute(
                f"DELETE FROM {self._generations} WHERE status IN ('retired', 'building') "
                f"AND created_at < ? AND generation_id NOT IN (SELECT generation_id FROM {self._active})",
                (cutoff,),
            ).rowcount

    def close(self) -> None:
        with self._lock:
            connection = getattr(self, "_conn", None)
            if connection is not None:
                self._conn = None
                connection.close()
