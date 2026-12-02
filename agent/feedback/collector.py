from __future__ import annotations

import threading

from agent.feedback.types import FeedbackEntry, FeedbackType
from agent.memory_db import AgentMemoryDatabase
from utils.log_utils import log

# Module-level path so tests/conftest.py can redirect it to tmp_path
# (AGENTS.md §6/§10 persistence contract). Shared with MemoryStore.
DEFAULT_DB_PATH = "./data/agent_memory.db"


class FeedbackCollector(AgentMemoryDatabase):
    def __init__(self, db_path: str | None = None):
        super().__init__(db_path or DEFAULT_DB_PATH)
        with self._lock:
            self._init_table()

    def _init_table(self):
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS feedback (
                id TEXT PRIMARY KEY,
                session_id TEXT,
                message_id TEXT,
                feedback_type TEXT,
                content TEXT,
                original_answer TEXT,
                corrected_answer TEXT,
                timestamp REAL
            )
        """)
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_feedback_message "
            "ON feedback (session_id, message_id, timestamp, id)"
        )
        self._conn.commit()

    def _insert(self, entry: FeedbackEntry, session_id: str, message_id: str) -> None:
        self._conn.execute(
            "INSERT INTO feedback (id, session_id, message_id, feedback_type, content, "
            "original_answer, corrected_answer, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                entry.id,
                session_id,
                message_id,
                entry.feedback_type.value,
                entry.content,
                entry.original_answer,
                entry.corrected_answer,
                entry.timestamp,
            ),
        )

    def record(self, entry: FeedbackEntry) -> str:
        with self._lock:
            self._insert(entry, entry.session_id, entry.message_id)
            self._conn.commit()
        log.debug(f"FeedbackCollector: recorded feedback {entry.id}")
        return entry.id

    def record_once(self, entry: FeedbackEntry) -> tuple[str, bool]:
        """Record one vote or legacy correction per non-empty message pair.

        ``BEGIN IMMEDIATE`` serializes the lookup+insert across independent
        SQLite connections without imposing a migration-breaking UNIQUE
        constraint on databases that may already contain legacy duplicates.
        """
        session_id = entry.session_id.strip()
        message_id = entry.message_id.strip()
        if not session_id or not message_id:
            return self.record(entry), True

        with self._locked():
            try:
                self._conn.execute("BEGIN IMMEDIATE")
                existing = self._conn.execute(
                    "SELECT id FROM feedback "
                    "WHERE session_id = ? AND message_id = ? "
                    + (
                        "AND feedback_type = ? "
                        if entry.feedback_type == FeedbackType.CORRECTION
                        else "AND feedback_type != ? "
                    )
                    + "ORDER BY timestamp ASC, id ASC LIMIT 1",
                    (session_id, message_id, FeedbackType.CORRECTION.value),
                ).fetchone()
                if existing:
                    self._conn.commit()
                    return str(existing["id"]), False
                self._insert(entry, session_id, message_id)
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise
        log.debug(f"FeedbackCollector: recorded feedback {entry.id}")
        return entry.id, True

    def get_feedback(self, session_id: str) -> list[FeedbackEntry]:
        with self._locked():
            rows = self._conn.execute(
                "SELECT * FROM feedback WHERE session_id = ? ORDER BY timestamp DESC",
                (session_id,),
            ).fetchall()
            return [self._row_to_entry(row) for row in rows]

    def get_stats(self) -> dict:
        with self._locked():
            total = self._conn.execute("SELECT COUNT(*) FROM feedback").fetchone()[0]
            by_type = {}
            for row in self._conn.execute(
                "SELECT feedback_type, COUNT(*) as cnt FROM feedback GROUP BY feedback_type"
            ).fetchall():
                by_type[row["feedback_type"]] = row["cnt"]
        positive = by_type.get(FeedbackType.THUMBS_UP.value, 0)
        positive_rate = positive / total if total > 0 else 0.0
        return {"total": total, "by_type": by_type, "positive_rate": positive_rate}

    def _row_to_entry(self, row) -> FeedbackEntry:
        return FeedbackEntry(
            id=row["id"],
            session_id=row["session_id"],
            message_id=row["message_id"] or "",
            feedback_type=FeedbackType(row["feedback_type"]),
            content=row["content"] or "",
            original_answer=row["original_answer"] or "",
            corrected_answer=row["corrected_answer"] or "",
            timestamp=row["timestamp"],
        )


_feedback_collector: FeedbackCollector | None = None
# Guards singleton init so concurrent first requests don't create two
# FeedbackCollector instances (each opening a sqlite connection to the shared
# agent_memory.db — one becomes orphaned). Mirrors get_inference_store (B12).
_collector_lock = threading.Lock()


def get_feedback_collector() -> FeedbackCollector:
    global _feedback_collector
    if _feedback_collector is None:
        with _collector_lock:
            if _feedback_collector is None:
                _feedback_collector = FeedbackCollector()
    return _feedback_collector


def reset_feedback_collector() -> None:
    """Close and clear the shared singleton (mainly for tests)."""
    global _feedback_collector
    if _feedback_collector is not None:
        _feedback_collector.close()
    _feedback_collector = None
