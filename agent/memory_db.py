"""SQLite transactions for feedback, escalation and memory tables in agent_memory.db."""

from collections.abc import Iterator
from contextlib import contextmanager

from documents.sqlite_store import SQLiteStore
from utils.log_utils import log


class AgentMemoryDatabase(SQLiteStore):
    def __init__(self, path: str):
        super().__init__(path)
        try:
            self._conn.execute("PRAGMA journal_mode=WAL")
        except Exception as exc:
            log.debug("{}: WAL mode unavailable: {}", type(self).__name__, type(exc).__name__)

    @contextmanager
    def _locked(self) -> Iterator[None]:
        with self._lock:
            yield

    def _write(self, sql, params):
        with self._lock:
            cursor = self._conn.execute(sql, params)
            self._conn.commit()
            return cursor.rowcount
