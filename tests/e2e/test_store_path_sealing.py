from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path


def test_feedback_and_escalation_use_the_redirected_shared_database(
    client, tmp_data_dir, tmp_path, monkeypatch
):
    from agent.feedback.collector import get_feedback_collector
    from agent.feedback.escalation import get_escalation_manager
    from agent.memory.store import get_memory_store
    from agent.memory.types import MemoryEntry

    caller = tmp_path / "caller"
    caller.mkdir()
    monkeypatch.chdir(caller)
    response = client.post(
        "/api/feedback",
        json={
            "session_id": "synthetic-path-sealing",
            "message_id": "synthetic-message",
            "feedback_type": "correction",
            "original_answer": "旧合成值",
            "corrected_answer": "新合成值",
        },
    )
    assert response.status_code == 200
    assert response.json()["correction_status"] == "needs_question"
    pending = client.get("/api/feedback/escalations/pending")
    assert pending.status_code == 200
    expected = Path(tmp_data_dir) / "agent_memory.db"
    for store in (get_feedback_collector(), get_memory_store(), get_escalation_manager()):
        assert Path(store._db_path).resolve() == expected
    assert not (caller / "data").exists()
    with closing(sqlite3.connect(expected)) as connection:
        assert connection.execute("SELECT COUNT(*) FROM agent_memory").fetchone()[0] == 0
        get_memory_store().store(MemoryEntry(id="sealed", content="独立写入路径检查"))
        for table, count in (("feedback", 1), ("agent_memory", 1), ("escalations", 0)):
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == count
