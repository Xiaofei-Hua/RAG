from __future__ import annotations

from agent.feedback.types import EscalationLevel, EscalationRecord
from agent.memory_db import AgentMemoryDatabase
from utils.log_utils import log

# Module-level path so tests/conftest.py can redirect it to tmp_path
# (AGENTS.md §6/§10 persistence contract). Shared with MemoryStore/FeedbackCollector.
DEFAULT_DB_PATH = "./data/agent_memory.db"


class EscalationManager(AgentMemoryDatabase):
    def __init__(self, db_path: str | None = None):
        super().__init__(DEFAULT_DB_PATH if db_path is None else db_path)
        with self._lock:
            self._init_table()

    def _init_table(self):
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS escalations (
                id TEXT PRIMARY KEY,
                session_id TEXT,
                level TEXT,
                reason TEXT,
                answer TEXT,
                resolved INT DEFAULT 0,
                timestamp REAL
            )
        """)
        self._conn.commit()

    def assess_confidence(self, metadata: dict) -> EscalationLevel:
        if metadata.get("hallucination_flag", False):
            return EscalationLevel.CRITICAL
        if not metadata.get("has_sources", True):
            return EscalationLevel.HIGH
        if not metadata.get("has_reasoning", True) and metadata.get("answer_length", 200) < 100:
            return EscalationLevel.MEDIUM
        return EscalationLevel.NONE

    def create_escalation(
        self,
        level: EscalationLevel,
        session_id: str,
        answer: str = "",
        context: dict = None,
    ) -> EscalationRecord:
        record = EscalationRecord(
            session_id=session_id,
            level=level,
            reason=f"Auto-escalation: {level.value}",
            answer=answer,
            context_snapshot=context or {},
        )
        self._write(
            "INSERT INTO escalations (id, session_id, level, reason, answer, resolved, timestamp) "
            "VALUES (:id, :session_id, :level, :reason, :answer, 0, :timestamp)",
            {**vars(record), "level": level.value},
        )
        log.warning(f"EscalationManager: created {level.value} escalation {record.id}")
        return record

    def get_pending(self) -> list[EscalationRecord]:
        rows = self._rows("SELECT * FROM escalations WHERE resolved = 0 ORDER BY timestamp DESC")
        return [self._row_to_record(row) for row in rows]

    def resolve(self, id: str, resolution: str) -> bool:
        return self._write("UPDATE escalations SET resolved = 1 WHERE id = ?", (id,)) > 0

    def _row_to_record(self, row) -> EscalationRecord:
        return EscalationRecord(
            id=row["id"],
            session_id=row["session_id"],
            level=EscalationLevel(row["level"]),
            reason=row["reason"],
            answer=row["answer"] or "",
            resolved=bool(row["resolved"]),
            timestamp=row["timestamp"],
        )


_escalation_manager: EscalationManager | None = None


def get_escalation_manager() -> EscalationManager:
    global _escalation_manager
    if _escalation_manager is None:
        _escalation_manager = EscalationManager()
    return _escalation_manager


def reset_escalation_manager() -> None:
    """Close and clear the shared singleton (mainly for tests)."""
    global _escalation_manager
    if _escalation_manager is not None:
        _escalation_manager.close()
    _escalation_manager = None
