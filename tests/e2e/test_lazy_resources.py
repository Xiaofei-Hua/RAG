"""Startup and evaluation imports acquire resources only for requested work."""

import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient


def test_importing_case_schema_does_not_load_the_judge():
    code = (
        "import sys\n"
        "from agent.eval import EvalCase\n"
        "assert EvalCase(query='q').query == 'q'\n"
        "assert 'agent.eval.judge' not in sys.modules\n"
        "from agent.eval import LLMJudge\n"
        "assert LLMJudge is sys.modules['agent.eval.judge'].LLMJudge\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True, timeout=10)


def test_liveness_only_process_shuts_down_without_opening_a_retriever(monkeypatch, tmp_data_dir):
    from api.main import create_app
    from core.retrieval import hybrid_retriever

    acquired = []
    monkeypatch.setattr(hybrid_retriever, "_hybrid_retriever", None)

    def acquire():
        acquired.append(True)
        return SimpleNamespace(close=lambda: None)

    monkeypatch.setattr(hybrid_retriever, "get_hybrid_retriever", acquire)
    monkeypatch.setattr(
        "agent.harness.get_agent_harness",
        lambda: SimpleNamespace(astart=AsyncMock(), aclose=AsyncMock()),
    )
    monkeypatch.setattr("utils.env_utils.RERANKER_WARMUP", False)
    with TestClient(create_app()) as client:
        assert client.get("/live").json()["status"] == "alive"
    assert acquired == []


@pytest.mark.parametrize("failure", ["startup", "shutdown"])
def test_lifespan_releases_owned_providers_when_another_provider_fails(
    monkeypatch, tmp_data_dir, failure
):
    import sqlite3

    from agent.feedback.corrections import get_correction_store
    from api.main import create_app

    memory = SimpleNamespace(
        close=AsyncMock(side_effect=ValueError("shutdown") if failure == "shutdown" else None)
    )
    harness = SimpleNamespace(
        astart=AsyncMock(side_effect=ValueError("startup") if failure == "startup" else None),
        aclose=AsyncMock(),
    )
    monkeypatch.setattr("core.memory.redis_memory.get_session_memory", lambda: memory)
    monkeypatch.setattr("agent.harness.get_agent_harness", lambda: harness)
    monkeypatch.setattr("utils.env_utils.RERANKER_WARMUP", False)
    connection = get_correction_store()._conn
    with pytest.raises(ValueError, match=failure):
        with TestClient(create_app()):
            pass
    memory.close.assert_awaited_once()
    harness.aclose.assert_awaited_once()
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        connection.execute("select 1")
