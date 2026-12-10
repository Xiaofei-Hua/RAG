"""Real graph/workflow/HTTP generation with only model and vector boundaries faked."""

import asyncio
import json
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import AIMessage

from core.fast_mode import fast_generate as real_sync
from core.fast_mode import fast_generate_async as real_async
from core.fast_mode import fast_generate_stream as real_stream

QUESTION = "查询设备 A12 的维护间隔？"
ANSWER = "维护间隔为 60 天。"


@pytest.fixture
def correction_chat(client, monkeypatch):
    import agent.harness as harness_module
    import core.fast_mode as fast
    from agent.guardrails.grounding_guardrail import GroundingResult
    from agent.harness.orchestrator import AgentHarness, HarnessConfig
    from core.retrieval.planner import RetrievalPlanner
    from core.retrieval.workflow import RetrievalWorkflow

    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    monkeypatch.setenv("PER_DOC_SCORING_ENABLED", "true")
    plan = replace(
        RetrievalPlanner().plan(QUESTION), query_transform=None, retry_budget=0, facets=()
    )
    flow = RetrievalWorkflow(
        SimpleNamespace(retrieve=lambda *a, **k: []), SimpleNamespace(plan=lambda *a, **k: plan)
    )
    monkeypatch.setattr("core.retrieval.workflow.get_retrieval_workflow", lambda: flow)
    monkeypatch.setattr(fast, "fast_generate", real_sync)
    monkeypatch.setattr(fast, "fast_generate_async", real_async)
    monkeypatch.setattr(fast, "fast_generate_stream", real_stream)
    harness = AgentHarness(llm=MagicMock(), config=HarnessConfig(use_memory=False))
    harness.register_defaults()
    harness.registry.get("agent")._bound_model = SimpleNamespace(
        ainvoke=AsyncMock(
            return_value=AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "rag_retrieve",
                        "args": {"query": "模型改写后的检索词"},
                        "id": "lookup",
                    }
                ],
            )
        )
    )
    harness.registry.get("retrieve")._workflow = flow
    monkeypatch.setattr(harness.registry.get("grade"), "_agrade", AsyncMock(return_value=False))
    monkeypatch.setattr(
        "agent.guardrails.grounding_guardrail.acheck_grounding",
        AsyncMock(return_value=GroundingResult(None, total=1, judged=0, degraded=True)),
    )
    observed = []

    def generated(values):
        observed.append(values["context"])
        assert ANSWER in values["context"]
        return ANSWER

    async def thinking_chunks(values):
        yield generated(values)

    async def fast_answer(values):
        return generated(values)

    async def fast_chunks(values):
        yield AIMessage(content=generated(values))

    harness.registry.get("generate")._chain = SimpleNamespace(astream=thinking_chunks)
    monkeypatch.setattr(harness_module, "get_agent_harness", lambda: harness)
    chain = SimpleNamespace(invoke=generated, ainvoke=fast_answer, astream=fast_chunks)
    monkeypatch.setattr(fast, "_get_chain", lambda _llm: chain)

    class Prompt:
        def __or__(self, _llm):
            return chain

    monkeypatch.setattr(fast, "_stream_prompt", Prompt())
    yield SimpleNamespace(client=client, harness=harness, observed=observed)
    harness.close()


def exchange(fixture, mode, stream):
    async def request():
        async with AsyncClient(
            transport=ASGITransport(app=fixture.client.app), base_url="http://testserver"
        ) as http:
            return await asyncio.wait_for(
                http.post(
                    "/api/chat/stream" if stream else "/api/chat",
                    json={
                        "message": QUESTION,
                        "mode": mode,
                        "session_id": f"new-session-{mode}-{stream}",
                    },
                ),
                timeout=10,
            )

    response = asyncio.run(request())
    assert response.status_code == 200
    if not stream:
        return response.json()["response"], response.json()["sources"]
    events = [
        json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
    ]
    done = next(event for event in events if event["type"] == "done")
    text = "".join(event["content"] for event in events if event["type"] == "token")
    assert text == done["full_response"]
    return text, done["sources"]


@pytest.mark.parametrize("mode", ["thinking", "fast"])
@pytest.mark.parametrize("stream", [False, True])
def test_pending_publish_new_session_generation_and_revocation(correction_chat, mode, stream):
    client = correction_chat.client
    proposal = client.post(
        "/api/feedback/corrections", json={"question": QUESTION, "corrected_answer": ANSWER}
    ).json()
    # No documents and no approved correction: the real workflow remains terminal.
    from core.retrieval.workflow import get_retrieval_workflow

    assert not get_retrieval_workflow().retrieve(QUESTION).should_generate
    url = "/api/feedback/corrections/" + proposal["id"]
    assert client.patch(url, json={"expected_revision": 1, "status": "active"}).status_code == 200
    answer, sources = exchange(correction_chat, mode, stream)
    assert ANSWER in answer
    assert sources and sources[0]["source"].startswith("correction:")
    assert sources[0]["score"] is None
    assert correction_chat.observed
    assert client.patch(url, json={"expected_revision": 2, "status": "disabled"}).status_code == 200
    assert not get_retrieval_workflow().retrieve(QUESTION).should_generate
    assert (
        not get_retrieval_workflow()
        .retrieve(QUESTION, filter_expr='source == "private"')
        .should_generate
    )


def test_real_fast_sync_uses_same_example(correction_chat):
    correction_chat.client.post(
        "/api/feedback/corrections/publish", json={"question": QUESTION, "corrected_answer": ANSWER}
    )
    result = real_sync(QUESTION)
    assert ANSWER in result.answer
    assert result.sources[0]["score"] is None


def test_personal_query_expansion_retries_search_and_preserves_empty_sources(
    correction_chat, monkeypatch
):
    from core.retrieval.planner import QueryType, RetrievalPlanner
    from core.retrieval.query_transform import _LLM_CACHE
    from core.retrieval.workflow import RetrievalWorkflow
    from models import llm_models
    from utils import env_utils

    original = replace(
        RetrievalPlanner().plan(QUESTION),
        query_type=QueryType.SEMANTIC,
        query_transform=None,
        retry_budget=1,
        facets=(),
    )
    searched = []
    calls = []

    def retrieve(query, **kwargs):
        searched.append(query)
        return []

    flow = RetrievalWorkflow(
        SimpleNamespace(retrieve=retrieve), SimpleNamespace(plan=lambda *a, **kw: original)
    )
    monkeypatch.setattr("core.retrieval.workflow.get_retrieval_workflow", lambda: flow)
    monkeypatch.setattr(env_utils, "OPENAI_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setenv("PERSONAL_RAG_CONTROL_ENABLED", "true")
    monkeypatch.setattr(
        llm_models,
        "create_custom_llm",
        lambda **_: SimpleNamespace(invoke=lambda _: AIMessage(content="原策略查询")),
    )

    def bind(model, purpose, *, source):
        calls.append(purpose)
        return SimpleNamespace(invoke=lambda _: AIMessage(content="维护周期原始记录"))

    monkeypatch.setattr(llm_models, "bind_task_policy", bind)
    _LLM_CACHE.clear()
    try:
        answer, sources = exchange(correction_chat, "fast", True)
        assert answer and sources == []
        assert calls == ["rewrite"]
        assert searched.count(QUESTION) == 2
        assert "维护周期原始记录" in searched
    finally:
        _LLM_CACHE.clear()
