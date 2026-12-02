"""SQLite lifecycle for a source's active retrieval index generation."""

from __future__ import annotations

import sqlite3
import threading
import time


class GenerationStore:
    _generations: str
    _active: str
    _label: str

    def _open_index(self, path: str) -> None:
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode = WAL")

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
