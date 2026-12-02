"""Connection lifecycle for the feedback, escalation and memory tables in agent_memory.db."""

import os
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager, suppress

from utils.log_utils import log


class AgentMemoryDatabase:
    def __init__(self, path: str):
        self._db_path = path
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        try:
            self._conn.execute("PRAGMA journal_mode=WAL")
        except Exception as exc:
            log.debug("{}: WAL mode unavailable: {}", type(self).__name__, type(exc).__name__)

    @contextmanager
    def _locked(self) -> Iterator[None]:
        with self._lock:
            yield

    def close(self) -> None:
        """Wait for in-flight operations before closing the connection."""
        with self._lock:
            if self._conn is not None:
                conn, self._conn = self._conn, None
                with suppress(Exception):
                    conn.close()
