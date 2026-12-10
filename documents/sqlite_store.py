"""Connection and read boundaries for document metadata and retrieval indexes."""

import os
import sqlite3
import threading
from contextlib import suppress


class SQLiteStore:
    def __init__(self, path):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self._db_path = path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row

    def _row(self, sql, params=()):
        with self._lock:
            return self._conn.execute(sql, params).fetchone()

    def _rows(self, sql, params=()):
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def close(self):
        with self._lock:
            if self._conn is not None:
                connection, self._conn = self._conn, None
                with suppress(Exception):
                    connection.close()
