"""Real graph and HTTP publication contracts with isolated fake model outputs."""

import asyncio
import json
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from langchain_core.documents import Document
from langchain_core.messages import AIMessage

from core.fast_mode import fast_generate_async as real_fast_generate_async


@pytest.fixture
def publication_chat(client, monkeypatch, fake_session_memory):
    import agent.harness as harness_module
    import core.fast_mode as fast
    from agent.guardrails.grounding_guardrail import GroundingResult
    from agent.harness.orchestrator import AgentHarness, HarnessConfig

    monkeypatch.setattr(fast, "fast_generate_async", real_fast_generate_async)

    harness = AgentHarness(llm=MagicMock(), config=HarnessConfig(use_memory=False))
    harness.register_defaults()
    generated = []
    docs = [
        Document(
            page_content="压力限制为99 MPa。",
            metadata={"source": "manual", "grade_score": 0.9, "score": 0.9},
        )
    ]
    harness.registry.get("agent")._bound_model = SimpleNamespace(
        ainvoke=AsyncMock(
            return_value=AIMessage(
                content="",
                tool_calls=[{"name": "rag_retrieve", "args": {"query": "压力"}, "id": "retrieve"}],
            )
        )
    )
    harness.registry.get("retrieve")._workflow = SimpleNamespace(
        aretrieve=AsyncMock(
            return_value=SimpleNamespace(
                documents=docs, diagnostics={"state": "accept", "should_generate": True}
            )
        )
    )
    monkeypatch.setattr(harness.registry.get("grade"), "_agrade", AsyncMock(return_value=True))
    judge = AsyncMock(return_value=GroundingResult(1.0, supported=1, total=1))
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.acheck_grounding", judge)
    raw = "联系 user@example.com，压力为99 MPa。"

    async def chunks(_values):
        generated.append("thinking")
        yield "联系 user@"
        yield "example.com，压力为99 MPa。"

    harness.registry.get("generate")._chain = SimpleNamespace(astream=chunks)
    monkeypatch.setattr(harness_module, "get_agent_harness", lambda: harness)
    monkeypatch.setattr(fast, "_retrieve_async", AsyncMock(return_value=(docs, None)))

    async def fast_answer(_values):
        generated.append("fast")
        return raw

    async def fast_chunks(values):
        for text in (await fast_answer(values))[:8], raw[8:]:
            yield AIMessage(content=text)

    chain = SimpleNamespace(ainvoke=fast_answer, astream=fast_chunks)
    monkeypatch.setattr(fast, "_get_chain", lambda _llm: chain)

    class Prompt:
        def __or__(self, _llm):
            return chain

    monkeypatch.setattr(fast, "_stream_prompt", Prompt())
    yield SimpleNamespace(
        client=client, harness=harness, generated=generated, memory=fake_session_memory, judge=judge
    )
    harness.close()


def exchange(fixture, mode, streaming, session, query="查询压力限制"):
    path = "/api/chat/stream" if streaming else "/api/chat"

    async def request():
        async with AsyncClient(
            transport=ASGITransport(app=fixture.client.app), base_url="http://testserver"
        ) as client:
            return await asyncio.wait_for(
                client.post(path, json={"message": query, "mode": mode, "session_id": session}),
                timeout=10,
            )

    response = asyncio.run(request())
    assert response.status_code == 200
    if not streaming:
        body = response.json()
        return body["response"], body["metadata"], response.text
    events = [
        json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
    ]
    assert not [event for event in events if event["type"] == "error"], events
    done = next(event for event in events if event["type"] == "done")
    tokens = "".join(event["content"] for event in events if event["type"] == "token")
    assert tokens == done["full_response"]
    return tokens, done["metadata"], response.text


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("missing", [False, True])
def test_supported_comparison_keeps_deep_checks_without_redundant_calls(
    publication_chat, monkeypatch, streaming, missing
):
    import core.retrieval.comparison_plan as plans
    from agent.guardrails.grounding_guardrail import GroundingResult
    from core.intent.classifier import IntentResult, IntentType

    monkeypatch.setenv("GRADE_SUPPORTED_COMPARISON_ENABLED", "true")
    monkeypatch.setenv("DEEP_COMPARISON_PLAN_ENABLED", "true")
    monkeypatch.setenv("DEEP_EVIDENCE_LED_GENERATION_ENABLED", "true")
    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            aclassify=AsyncMock(
                return_value=IntentResult(intent=IntentType.RAG_QUERY, confidence=0.9)
            )
        ),
    )
    docs = [
        Document(
            page_content="Alder fan airflow measurement record. The recorded airflow rate is 0.375 cubic metres per second at a static pressure of 50 Pa.",
            metadata={"source": "alder.txt", "rerank_probability": 0.9},
        ),
        Document(
            page_content="Birch fan airflow measurement record. The recorded airflow rate is 1350 cubic metres per hour at a static pressure of 50 Pa.",
            metadata={"source": "birch.txt", "rerank_probability": 0.9},
        ),
    ]
    if missing:
        docs[1].page_content = (
            "Birch fan operating record. The static pressure setting is 50 Pa. "
            "The supply voltage is 24 V. No airflow rate is specified in this record."
        )
    env = publication_chat
    workflow = env.harness.registry.get("retrieve")._workflow
    workflow.aretrieve.return_value = SimpleNamespace(
        documents=docs,
        diagnostics={"state": "accept", "should_generate": True, "degraded": False},
    )
    grade = env.harness.registry.get("grade")
    grade._agrade = AsyncMock(return_value=False)
    rewrite = AsyncMock(side_effect=AssertionError("supported comparison must not rewrite"))
    monkeypatch.setattr(env.harness.registry.get("rewrite"), "aexecute", rewrite)
    generate = env.harness.registry.get("generate")
    generate._llm = SimpleNamespace(openai_api_base="http://127.0.0.1:11434/v1")
    model_calls = []

    async def chunks(_values):
        model_calls.append(True)
        yield "Alder: 0.375 m³/s = 1350 m³/h at 50 Pa [证据1]. Birch has no airflow value [证据2]. Cannot rank. Contact user@example.com."

    generate._chain = SimpleNamespace(astream=chunks)
    render = plans.render_comparison_plan
    monkeypatch.setattr(
        plans, "render_comparison_plan", lambda plan: render(plan) + " Contact user@example.com."
    )
    env.judge.return_value = GroundingResult(None, total=1, judged=0, degraded=True)
    query = (
        "Compare the recorded airflow rates of the Alder fan and the Birch fan, "
        "express both in cubic metres per hour."
    )
    session = f"supported-{streaming}-{missing}"
    answer, metadata, _ = exchange(env, "thinking", streaming, session, query)
    assert "1350" in answer and "[证据1]" in answer and "[证据2]" in answer
    assert ("Cannot rank" if missing else " = ") in answer
    assert "user@example.com" not in answer
    assert grade._agrade.await_count == 0 and rewrite.await_count == 0
    assert len(model_calls) == int(missing)
    assert env.judge.await_count == 1
    assert metadata["answer_validation"]["grounding"]["raw_score"] is None
    assert metadata["answer_validation"]["grounding"]["degraded"] is True
    assert metadata["request_cost"]["operations"].get("generate", {}).get("started", 0) == int(
        missing
    )
    history = asyncio.run(env.memory.get_messages(session))
    assert [message.content for message in history if message.type == "ai"] == [answer]


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("only_headings", [False, True])
@pytest.mark.parametrize("legacy_outline", [False, True])
def test_structural_headings_preserve_body_and_real_check_receipt(
    publication_chat, monkeypatch, tmp_path, streaming, only_headings, legacy_outline
):
    from agent.eval.judge import LLMJudge
    from agent.guardrails.grounding_guardrail import GroundingGuardrail

    monkeypatch.setenv("GROUNDING_STRUCTURAL_HEADINGS_ENABLED", "true")
    invoke = AsyncMock(return_value=AIMessage(content='{"supported":true,"rationale":"支持"}'))
    judge = LLMJudge(cache_path=str(tmp_path / "headings.db"))
    judge._llm = SimpleNamespace(ainvoke=invoke)
    guard = GroundingGuardrail(judge=judge)
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.acheck_grounding", guard.acheck)
    raw = "**原文依据：**\n### 回答"
    if not only_headings:
        raw += "\n压力限制为99 MPa。[证据1]"
    case = None
    if legacy_outline:
        cases = json.loads(
            (Path(__file__).parents[1] / "fixtures/grounding_structural_headings.json").read_text()
        )["cases"]
        case = next(case for case in cases if case["id"] == "legacy-outline")
        raw = (
            "基于提供的上下文，回答如下：\n**1. 按记录比较：**"
            "\n**2. 能否据此判断相同负载下的优劣：**"
            if only_headings
            else case["answer"]
        )

    async def chunks(_values):
        yield raw

    publication_chat.harness.registry.get("generate")._chain = SimpleNamespace(astream=chunks)
    session = f"heading-{streaming}-{only_headings}-{legacy_outline}"
    try:
        answer, metadata, _ = exchange(publication_chat, "thinking", streaming, session)
        assert raw in answer
        receipt = metadata["answer_validation"]["grounding"]
        count = 0 if only_headings else (6 if legacy_outline else 2)
        if legacy_outline and not only_headings:
            claims = [
                call.args[0][-1].content.split("<<<声明>>>\n", 1)[1].split("\n<<<结束>>>", 1)[0]
                for call in invoke.call_args_list
            ]
            assert claims == case["retained_claims"]
        assert receipt["total"] == receipt["judged"] == count
        assert receipt["unknown"] == 0
        assert receipt["raw_score"] == (None if only_headings else 1.0)
        assert receipt["degraded"] is only_headings
        assert invoke.await_count == count
        assert metadata["request_cost"]["operations"].get("judge", {}).get("started", 0) == count
        history = asyncio.run(publication_chat.memory.get_messages(session))
        assert [message.content for message in history if message.type == "ai"] == [answer]
    finally:
        judge.close()


@pytest.mark.parametrize("streaming", [False, True])
def test_shared_final_generation_preserves_checked_api(publication_chat, monkeypatch, streaming):
    import httpx
    from langchain_openai import ChatOpenAI

    from agent.guardrails.grounding_guardrail import GroundingResult

    monkeypatch.setenv("DEEP_EVIDENCE_LED_GENERATION_ENABLED", "true")
    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", "false")
    seen = []

    def handle(request):
        body = json.loads(request.content)
        seen.append(body)
        row = {
            "id": "shared-api",
            "model": "qwen3.5:9b",
            "created": 0,
            "object": "chat.completion.chunk",
            "choices": [
                {
                    "index": 0,
                    "delta": {"content": "压力为99 MPa。[证据1] 联系 user@example.com。"},
                    "finish_reason": "stop",
                }
            ],
        }
        return httpx.Response(200, text="data: " + json.dumps(row) + "\n\ndata: [DONE]\n\n")

    transport = httpx.MockTransport(handle)
    sync = httpx.Client(transport=transport)
    asynchronous = httpx.AsyncClient(transport=transport)
    skill = publication_chat.harness.registry.get("generate")
    skill._chain = None
    skill._llm = ChatOpenAI(
        model="qwen3.5:9b",
        base_url="http://127.0.0.1:11434/v1",
        api_key="test-only",
        max_tokens=4096,
        max_retries=0,
        http_client=sync,
        http_async_client=asynchronous,
    )
    publication_chat.judge.return_value = GroundingResult(None, total=1, judged=0, degraded=True)
    try:
        answer, metadata, _ = exchange(publication_chat, "thinking", streaming, "shared-api")
        assert "99 MPa" in answer and "[证据1]" in answer
        assert "user@example.com" not in answer
        assert publication_chat.judge.await_count == 1
        assert metadata["answer_validation"]["grounding"]["raw_score"] is None
        assert len(seen) == 1
        assert seen[0]["reasoning_effort"] == "none"
        assert seen[0]["max_completion_tokens"] == 4096
        assert "max_tokens" not in seen[0]
        assert "请再次阅读原始问题" in seen[0]["messages"][-1]["content"]
        assert metadata["request_cost"]["operations"]["generate"]["started"] == 1
    finally:
        sync.close()
        asyncio.run(asynchronous.aclose())


def test_http_thinking_grade_uses_explicit_json_contract(publication_chat, monkeypatch):
    from types import MethodType

    from langchain_core.runnables import RunnableLambda

    from agent.context.state import Grade
    from agent.skills.grade.skill import GradeSkill

    grade = publication_chat.harness.registry.get("grade")
    seen = []

    def judge(prompt):
        text = "\n".join(message.content for message in prompt.to_messages())
        seen.append(text)
        return Grade(binary_score="yes") if "binary_score" in text else Grade()

    grade._chain = None
    grade._llm = SimpleNamespace(with_structured_output=lambda *a, **k: RunnableLambda(judge))
    monkeypatch.setattr(grade, "_agrade", MethodType(GradeSkill._agrade, grade))
    monkeypatch.setattr(
        publication_chat.harness.registry.get("rewrite"),
        "aexecute",
        AsyncMock(side_effect=AssertionError("valid grade must not rewrite")),
    )
    answer, _metadata, _wire = exchange(publication_chat, "thinking", False, "grade-json")
    assert len(seen) == 1 and "binary_score" in seen[0]
    assert "99" in answer


@pytest.mark.parametrize("streaming", [False, True])
def test_http_unknown_grades_keep_unknown_and_terminate(publication_chat, monkeypatch, streaming):
    from itertools import count
    from types import MethodType

    from agent.context.state import Grade
    from agent.skills.base import SkillStatus
    from agent.skills.grade.skill import GradeSkill
    from core.request_budget import DEFAULT_LIMITS

    grade = publication_chat.harness.registry.get("grade")
    grade._chain = SimpleNamespace(ainvoke=AsyncMock(return_value=Grade()))
    monkeypatch.setattr(grade, "_agrade", MethodType(GradeSkill._agrade, grade))
    rewrite = publication_chat.harness.registry.get("rewrite")
    rewrite._chain = SimpleNamespace(ainvoke=AsyncMock(return_value="查询压力限制"))
    observed = []
    call_ids = count()

    def retrieve_again(_messages):
        return AIMessage(
            content="",
            tool_calls=[
                {"name": "rag_retrieve", "args": {"query": "压力"}, "id": str(next(call_ids))}
            ],
        )

    publication_chat.harness.registry.get("agent")._bound_model.ainvoke = AsyncMock(
        side_effect=retrieve_again
    )

    def capture(name, _context, result):
        if name == "grade":
            observed.append(result)

    publication_chat.harness.lifecycle.on_after_skill(capture)
    answer, metadata, _wire = exchange(publication_chat, "thinking", streaming, "unknown-grade")
    unknown = [result for result in observed if "is_relevant" in result.metadata]
    assert len(unknown) == DEFAULT_LIMITS["grade"]
    assert all(result.status is SkillStatus.PARTIAL for result in unknown)
    assert all(result.metadata["is_relevant"] is None for result in unknown)
    assert all(result.metadata["degraded"] is True for result in unknown)
    assert all(result.next_action == "rewrite" for result in unknown)
    cost = metadata["request_cost"]
    assert cost["operations"]["grade"]["started"] == DEFAULT_LIMITS["grade"]
    assert cost["operations"]["rewrite"]["started"] == DEFAULT_LIMITS["rewrite"]
    assert cost["operations"]["agent"]["started"] <= DEFAULT_LIMITS["agent"]
    assert grade._chain.ainvoke.await_count == DEFAULT_LIMITS["grade"]
    assert answer


@pytest.mark.parametrize("mode", ["fast", "thinking"])
@pytest.mark.parametrize("streaming", [False, True])
def test_registry_unavailable_survives_http_metadata(
    publication_chat, monkeypatch, mode, streaming
):
    from documents.document_registry import get_document_registry

    def unavailable(_items):
        raise OSError("private-storage-detail")

    monkeypatch.setattr(get_document_registry(), "visible_metadata", unavailable)
    answer, metadata, wire = exchange(publication_chat, mode, streaming, "registry-down")
    assert "暂时无法核验" in answer
    assert metadata["confidence"] is None and metadata["refused"] is True
    diagnostics = metadata["retrieval_diagnostics"]
    assert diagnostics["degraded"] is True
    assert diagnostics["publication"]["available"] is False
    assert diagnostics["publication"]["reason"] == "publication_unavailable"
    assert "private-storage-detail" not in wire


@pytest.mark.parametrize("mode", ["fast", "thinking"])
@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("include_sources", [False, True])
def test_citation_version_location_and_excerpt_survive_history(
    publication_chat, mode, streaming, include_sources
):
    import hashlib

    from documents.document_registry import get_document_registry
    from documents.originals import save_original

    env = publication_chat
    content = b"published original"
    digest = hashlib.sha256(content).hexdigest()
    registry = get_document_registry()
    registry.put("citation-doc", "manual.txt", "processing", 0, 1, len(content), digest)
    save_original(registry.get("citation-doc"), content)
    registry.begin_ingestion("citation-doc", "generation-one")
    registry.set_manifest("citation-doc", "generation-one", ["pressure-chunk"])
    registry.publish_ingestion("citation-doc", "generation-one")
    document = env.harness.registry.get("retrieve")._workflow.aretrieve.return_value.documents[0]
    document.page_content = "压力限制为99 MPa。" * 70
    document.metadata.update(
        {
            "source": "manual.txt",
            "document_id": "citation-doc",
            "ingestion_generation": "generation-one",
            "file_hash": digest,
            "chunk_id": "pressure-chunk",
            "page": 7,
            "section": "运行限制",
        }
    )
    session = f"citation-{mode}-{streaming}-{include_sources}"
    response = env.client.post(
        "/api/chat/stream" if streaming else "/api/chat",
        json={
            "message": "查询压力限制",
            "mode": mode,
            "session_id": session,
            "include_sources": include_sources,
        },
    )
    assert response.status_code == 200
    if streaming:
        events = [
            json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
        ]
        assert not [e for e in events if e["type"] == "error"]
        result = next(e for e in events if e["type"] == "done")
    else:
        result = response.json()
    sources = result["sources"]
    history = env.client.get(f"/api/chat/history/{session}").json()
    assert history["messages"][-1].get("sources") == sources
    if include_sources:
        citation = sources[0]
        assert citation["document_id"] == "citation-doc"
        assert citation["file_hash"] == digest
        assert citation["ingestion_generation"] == "generation-one"
        assert citation["page"] == 7 and citation["section"] == "运行限制"
        assert citation["chunk_id"] == "pressure-chunk" and citation["original_available"] is True
        assert citation["content"] == document.page_content
    else:
        assert sources == []


def test_async_memory_hook_cancellation_keeps_same_session_owned(publication_chat):
    async def exercise():
        loop = asyncio.get_running_loop()
        started, release = asyncio.Event(), threading.Event()
        calls, completed, observed = [], [], []

        def before(name, context):
            if name != "agent":
                return None
            calls.append(context.thread_id)
            if context.thread_id == "owned-session" and calls.count(context.thread_id) == 1:
                loop.call_soon_threadsafe(started.set)
                assert release.wait(5)
                completed.append(context.thread_id)
            return {"shared_state": {"owned_hook_seen": True}}

        def after(name, context, result):
            if name == "generate":
                observed.append(
                    (context.shared_state.get("owned_hook_seen"), result.messages[-1].content)
                )

        publication_chat.harness.lifecycle.on_before_skill(before, priority=1)
        publication_chat.harness.lifecycle.on_after_skill(after)
        async with AsyncClient(
            transport=ASGITransport(app=publication_chat.client.app), base_url="http://testserver"
        ) as http:

            async def post(session):
                return await http.post(
                    "/api/chat",
                    json={"message": "查询压力限制", "mode": "thinking", "session_id": session},
                )

            first = asyncio.create_task(post("owned-session"))
            second = None
            try:
                await asyncio.wait_for(started.wait(), 5)
                second = asyncio.create_task(post("owned-session"))
                other = await asyncio.wait_for(post("independent-session"), 5)
                assert other.status_code == 200
                assert not second.done()
                first.cancel()
                tick = loop.create_future()
                loop.call_soon(tick.set_result, None)
                await tick
                assert not first.done()
                assert publication_chat.harness._async_thread_locks["owned-session"].locked()
                assert calls.count("owned-session") == 1
            finally:
                release.set()
                with pytest.raises(asyncio.CancelledError):
                    await asyncio.wait_for(first, 5)
                if second:
                    assert (await asyncio.wait_for(second, 5)).status_code == 200
        assert completed == ["owned-session"]
        assert len(observed) == 2
        assert all(seen and "user@example.com" not in answer for seen, answer in observed)

    asyncio.run(exercise())


@pytest.mark.parametrize("streaming", [False, True])
def test_rewrite_budget_stops_real_graph(publication_chat, monkeypatch, streaming):
    from core.request_budget import SAFE_BUDGET_MESSAGE, RequestBudget

    monkeypatch.setattr(
        "core.request_scope.RequestBudget", lambda: RequestBudget(limits={"rewrite": 0})
    )
    grade = publication_chat.harness.registry.get("grade")
    monkeypatch.setattr(grade, "_agrade", AsyncMock(return_value=False))
    rewrite = publication_chat.harness.registry.get("rewrite")
    rewrite._chain = SimpleNamespace(ainvoke=AsyncMock(return_value="rewritten"))
    answer, metadata, wire = exchange(publication_chat, "thinking", streaming, "budget-rewrite")
    assert SAFE_BUDGET_MESSAGE in answer
    rewrite._chain.ainvoke.assert_not_called()
    assert publication_chat.harness.registry.get("agent")._bound_model.ainvoke.await_count == 1
    assert not publication_chat.generated
    assert metadata["request_cost"]["operations"]["rewrite"]["denied"] == 1
    assert "rewritten" not in wire


@pytest.mark.parametrize("streaming", [False, True])
def test_general_chat_checks_complete_answer_and_counts_generation(client, monkeypatch, streaming):
    from core.intent.classifier import IntentResult, IntentType

    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            aclassify=AsyncMock(
                return_value=IntentResult(intent=IntentType.GENERAL_CHAT, confidence=0.9)
            )
        ),
    )

    async def chunks(_messages):
        yield AIMessage(content="联系 user@")
        yield AIMessage(content="example.com。")

    model = SimpleNamespace(
        astream=chunks, ainvoke=AsyncMock(return_value=AIMessage(content="联系 user@example.com。"))
    )
    monkeypatch.setattr("models.llm_models.get_llm", lambda: model)
    response = client.post(
        "/api/chat/stream" if streaming else "/api/chat", json={"message": "hello"}
    )
    assert response.status_code == 200
    assert "user@example.com" not in response.text
    if streaming:
        events = [
            json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
        ]
        body = next(e for e in events if e["type"] == "done")
        assert len([e for e in events if e["type"] == "token"]) == 1
    else:
        body = response.json()
    assert body["metadata"]["request_cost"]["operations"]["generate"]["completed"] == 1
    assert body["metadata"]["confidence"] is None


def test_general_chat_failed_stream_never_publishes_draft(client, monkeypatch, fake_session_memory):
    from core.intent.classifier import IntentResult, IntentType

    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            aclassify=AsyncMock(
                return_value=IntentResult(intent=IntentType.GENERAL_CHAT, confidence=0.9)
            )
        ),
    )

    async def chunks(_messages):
        yield AIMessage(content="PRIVATE_UNCHECKED_DRAFT")
        raise RuntimeError("provider broke")

    monkeypatch.setattr("models.llm_models.get_llm", lambda: SimpleNamespace(astream=chunks))
    response = client.post(
        "/api/chat/stream", json={"message": "hello", "session_id": "partial-general"}
    )
    assert "PRIVATE_UNCHECKED_DRAFT" not in response.text
    history = asyncio.run(fake_session_memory.get_messages("partial-general"))
    assert "PRIVATE_UNCHECKED_DRAFT" not in str(history)


@pytest.mark.parametrize("streaming", [False, True])
def test_intent_budget_routes_conservatively_with_unknown_confidence(
    publication_chat, monkeypatch, streaming
):
    from core.intent.classifier import IntentClassifier
    from core.request_budget import RequestBudget

    classifier = IntentClassifier(llm=MagicMock())
    classifier._chain = SimpleNamespace(ainvoke=AsyncMock())
    monkeypatch.setattr(classifier, "_keyword_classify", lambda _query: None)
    monkeypatch.setattr("core.intent.classifier.get_intent_classifier", lambda: classifier)
    monkeypatch.setattr(
        "core.request_scope.RequestBudget", lambda: RequestBudget(limits={"intent": 0})
    )
    _answer, metadata, _wire = exchange(publication_chat, "thinking", streaming, "intent-budget")
    assert metadata["route"] == "rag"
    assert metadata["intent_confidence"] is None
    assert metadata["force_rag"] is True
    classifier._chain.ainvoke.assert_not_called()


@pytest.mark.parametrize("streaming", [False, True])
def test_after_hook_deadline_cannot_publish_previous_answer(
    publication_chat, monkeypatch, streaming
):
    from core.request_budget import SAFE_BUDGET_MESSAGE, RequestBudget

    clock = [0.0]
    monkeypatch.setattr(
        "core.request_scope.RequestBudget", lambda: RequestBudget(clock=lambda: clock[0], timeout=1)
    )

    def expire(name, _context, _result):
        if name == "generate":
            clock[0] = 2

    publication_chat.harness.lifecycle.on_after_skill(expire, priority=999)
    answer, metadata, wire = exchange(publication_chat, "thinking", streaming, "late-hook")
    assert SAFE_BUDGET_MESSAGE in answer
    assert "99 MPa" not in answer
    assert metadata["confidence"] is None


@pytest.mark.parametrize("mode", ["thinking", "fast"])
def test_json_sse_and_history_share_checked_answer(publication_chat, mode):
    bodies = []
    for streaming in (False, True):
        sid = f"publication-{mode}-{streaming}"
        answer, metadata, wire = exchange(publication_chat, mode, streaming, sid)
        assert "user@example.com" not in wire
        receipt = metadata["answer_validation"]
        assert receipt["degraded"] is (mode == "fast")
        if mode == "fast":
            assert receipt["grounding"]["raw_score"] is None
        history = asyncio.run(publication_chat.memory.get_messages(sid))
        assert [message.content for message in history if message.type == "ai"] == [answer]
        bodies.append(answer)
    assert bodies[0] == bodies[1]
    assert publication_chat.generated == [mode, mode]
    assert publication_chat.judge.await_count == (2 if mode == "thinking" else 0)


@pytest.mark.parametrize("stage", ["agent", "retrieve", "grade", "generate"])
@pytest.mark.parametrize("streaming", [False, True])
def test_explicit_block_stops_graph_and_returns_safe_terminal(publication_chat, stage, streaming):
    from agent.guardrails.manager import GuardrailBlockError

    def block(name, _context):
        if name == stage:
            raise GuardrailBlockError("synthetic policy")

    publication_chat.harness.lifecycle.on_before_skill(block, priority=0)
    answer, _metadata, _wire = exchange(publication_chat, "thinking", streaming, f"blocked-{stage}")
    assert "安全策略拦截" in answer
    assert not publication_chat.generated


@pytest.mark.parametrize("streaming", [False, True])
def test_output_checker_failure_prevents_unchecked_persistence(
    publication_chat, monkeypatch, streaming
):
    monkeypatch.setattr(
        "agent.guardrails.manager.GuardrailManager.check_output",
        MagicMock(side_effect=ValueError("private checker failure")),
    )
    observed = []
    publication_chat.harness.lifecycle.on_after_skill(
        lambda name, _ctx, result: (
            observed.append(result.messages[-1].content) if name == "generate" else None
        ),
        name="persistence_observer",
    )
    answer, metadata, wire = exchange(publication_chat, "thinking", streaming, "checker-failure")
    assert observed == [answer]
    assert "user@example.com" not in str(observed) + wire
    assert "private checker failure" not in wire
    assert metadata["answer_validation"]["degraded"] is True


@pytest.mark.parametrize("score,judged", [(None, 0), (1.0, 1), (0.0, 2)])
def test_grounding_coverage_and_review_reach_public_api(publication_chat, score, judged):
    from agent.guardrails.grounding_guardrail import GroundingResult

    publication_chat.judge.return_value = GroundingResult(
        score, total=2, judged=judged, degraded=judged < 2
    )
    answer, metadata, wire = exchange(publication_chat, "thinking", True, "coverage")
    receipt = metadata["answer_validation"]
    assert receipt["grounding"]["raw_score"] == score
    assert receipt["grounding"]["coverage"] == judged / 2
    assert receipt["degraded"] is (judged < 2)
    assert ("人工复核" if score == 0.0 else "尚未完成") in answer
    assert "user@example.com" not in wire
    assert publication_chat.judge.await_count == 1


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("complete", [False, True])
def test_batch_judge_cost_and_coverage_reach_json_sse_and_history(
    publication_chat, monkeypatch, tmp_path, streaming, complete
):
    from agent.eval.judge import LLMJudge
    from agent.guardrails.grounding_guardrail import GroundingGuardrail

    judge = LLMJudge(cache_path=str(tmp_path / "batch-e2e.db"))
    verdicts = [{"id": index, "supported": True} for index in range(4 if complete else 1)]
    invoke = AsyncMock(return_value=AIMessage(content=json.dumps({"verdicts": verdicts})))
    judge._llm = SimpleNamespace(ainvoke=invoke)
    guard = GroundingGuardrail(judge=judge, batch_size=4)
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.acheck_grounding", guard.acheck)

    async def chunks(_values):
        yield "压力限制为99 MPa。气体温度为20℃。设备每周检查一次。阀门位于入口。"

    publication_chat.harness.registry.get("generate")._chain = SimpleNamespace(astream=chunks)
    session = f"batch-{streaming}-{complete}"
    try:
        answer, metadata, _wire = exchange(publication_chat, "thinking", streaming, session)
        receipt = metadata["answer_validation"]["grounding"]
        assert receipt["total"] == 4
        assert receipt["judged"] == (4 if complete else 1)
        assert receipt["unknown"] == (0 if complete else 3)
        assert receipt["degraded"] is (not complete)
        assert metadata["request_cost"]["operations"]["judge"]["started"] == 1
        assert invoke.await_count == 1
        history = asyncio.run(publication_chat.memory.get_messages(session))
        assert [message.content for message in history if message.type == "ai"] == [answer]
    finally:
        judge.close()


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("answer,expected", [("谢谢。", None), ("北京是中国的首都。", 0.0)])
def test_real_grounding_semantics_survive_publication(
    publication_chat, monkeypatch, streaming, answer, expected, tmp_path, request
):
    from agent.eval.judge import LLMJudge
    from agent.guardrails.grounding_guardrail import GroundingGuardrail

    judge = LLMJudge(cache_path=str(tmp_path / "real-semantics.db"))
    request.addfinalizer(judge.close)

    async def verdict(_prompt):
        return '{"supported":"false"}'

    monkeypatch.setattr(judge, "_aask", verdict)
    guard = GroundingGuardrail(SimpleNamespace(available=True, aentail=judge.aentail))
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.acheck_grounding", guard.acheck)

    async def chunks(_values):
        yield answer

    publication_chat.harness.registry.get("generate")._chain = SimpleNamespace(astream=chunks)
    session = f"real-semantics-{streaming}-{expected}"
    body, metadata, _wire = exchange(publication_chat, "thinking", streaming, session)
    receipt = metadata["answer_validation"]
    assert receipt["grounding"]["raw_score"] == expected
    assert receipt["grounding"]["coverage"] == (None if expected is None else 1.0)
    assert receipt["degraded"] is (expected is None)
    assert receipt["action"] == ("sanitize" if expected is None else "escalate")
    history = asyncio.run(publication_chat.memory.get_messages(session))
    assert [message.content for message in history if message.type == "ai"] == [body]


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("source_context", [False, True])
@pytest.mark.parametrize("correct_source", [False, True])
@pytest.mark.parametrize("single_contract", [False, True])
def test_source_identity_reaches_judge_http_without_extra_claims_or_calls(
    publication_chat,
    monkeypatch,
    tmp_path,
    streaming,
    source_context,
    correct_source,
    single_contract,
):
    import httpx
    from langchain_openai import ChatOpenAI

    from agent.eval.judge import LLMJudge
    from agent.guardrails.grounding_guardrail import GroundingGuardrail

    monkeypatch.setenv("GROUNDING_SOURCE_CONTEXT_ENABLED", str(source_context).lower())
    monkeypatch.setenv("JUDGE_SINGLE_CONTRACT_ENABLED", str(single_contract).lower())
    seen = []
    generated_contexts = []

    def handle(request):
        payload = json.loads(request.content)
        assert ("response_format" in payload) is single_contract
        if single_contract:
            assert payload["response_format"]["type"] == "json_schema"
        prompt = payload["messages"][-1]["content"]
        seen.append(prompt)
        claim = prompt.split("<<<声明>>>\n", 1)[1].split("\n<<<结束>>>", 1)[0]
        verdict = correct_source if claim.startswith("依据") else True
        return httpx.Response(
            200,
            json={
                "id": "source-context",
                "model": "test",
                "created": 0,
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": json.dumps(
                                {"supported": verdict, "rationale": "预设测试判定"}
                            ),
                        },
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    transport = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    judge = LLMJudge(cache_path=str(tmp_path / "source-context.db"))
    judge._llm = ChatOpenAI(
        model="test",
        base_url="http://127.0.0.1:11434/v1",
        api_key="test-only",
        http_async_client=transport,
        max_retries=0,
    )
    guard = GroundingGuardrail(judge=judge)
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.acheck_grounding", guard.acheck)

    async def chunks(values):
        generated_contexts.append(values["context"])
        source = "manual" if correct_source else "missing"
        yield f"压力限制为99 MPa。\n依据：[证据1] 来源={source}"

    publication_chat.harness.registry.get("generate")._chain = SimpleNamespace(astream=chunks)
    try:
        _, metadata, _ = exchange(publication_chat, "thinking", streaming, "source-context")
        assert len(seen) == 2 and len(generated_contexts) == 1
        assert "[证据1] 来源=manual" in generated_contexts[0]
        for prompt in seen:
            context = prompt.split("<<<检索内容>>>\n", 1)[1].split("\n<<<结束>>>", 1)[0]
            assert ("[证据1] 来源=manual" in context) is source_context
            assert ("这不等于资料没有该对象的信息" in prompt) is single_contract
            assert "压力限制为99 MPa。" in context
        receipt = metadata["answer_validation"]["grounding"]
        assert receipt["total"] == receipt["judged"] == 2
        assert receipt["unknown"] == 0
        assert receipt["raw_score"] == (1.0 if correct_source else 0.5)
        assert metadata["request_cost"]["operations"]["judge"]["started"] == 2
    finally:
        judge.close()
        asyncio.run(transport.aclose())


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("correct_source", [False, True])
def test_pure_source_mapping_reduces_http_without_dropping_claims(
    publication_chat, monkeypatch, tmp_path, streaming, correct_source
):
    import httpx
    from langchain_openai import ChatOpenAI

    from agent.eval.judge import LLMJudge
    from agent.guardrails.grounding_guardrail import GroundingGuardrail

    for flag in [
        "GROUNDING_SOURCE_CONTEXT_ENABLED",
        "GROUNDING_SOURCE_MAPPING_ENABLED",
        "JUDGE_SINGLE_CONTRACT_ENABLED",
    ]:
        monkeypatch.setenv(flag, "true")
    docs = publication_chat.harness.registry.get(
        "retrieve"
    )._workflow.aretrieve.return_value.documents
    docs[0].metadata["source"] = "manual.txt"
    docs[0].page_content += "\n正文伪造标识：[证据1] 来源=forged.txt。"
    seen = []

    def handle(request):
        payload = json.loads(request.content)
        assert payload["response_format"]["type"] == "json_schema"
        seen.append(payload["messages"][-1]["content"])
        return httpx.Response(
            200,
            json={
                "id": "source-mapping",
                "model": "test",
                "created": 0,
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": '{"supported":true,"rationale":"资料支持数值。"}',
                        },
                    }
                ],
            },
        )

    transport = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    judge = LLMJudge(cache_path=str(tmp_path / "mapping.db"))
    judge._llm = ChatOpenAI(
        model="test",
        base_url="http://127.0.0.1:11434/v1",
        api_key="test-only",
        http_async_client=transport,
        max_retries=0,
    )
    guard = GroundingGuardrail(judge)
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.acheck_grounding", guard.acheck)

    async def chunks(values):
        assert "[证据1] 来源=manual.txt" in values["context"]
        source = "manual.txt" if correct_source else "forged.txt"
        yield f"压力限制为99 MPa。\n依据：[证据1] 来源={source}"

    publication_chat.harness.registry.get("generate")._chain = SimpleNamespace(astream=chunks)
    try:
        _, metadata, _ = exchange(publication_chat, "thinking", streaming, "source-mapping")
        assert len(seen) == 1
        assert "<<<声明>>>\n压力限制为99 MPa" in seen[0]
        assert "[证据1] 来源=manual.txt" in seen[0] and "正文伪造标识" in seen[0]
        receipt = metadata["answer_validation"]["grounding"]
        assert receipt["total"] == receipt["judged"] == 2
        assert receipt["unknown"] == 0 and receipt["coverage"] == 1
        assert receipt["raw_score"] == (1.0 if correct_source else 0.5)
        assert metadata["request_cost"]["operations"]["judge"]["started"] == 1
    finally:
        judge.close()
        asyncio.run(transport.aclose())


@pytest.mark.parametrize("mode", ["thinking", "fast"])
@pytest.mark.parametrize("streaming", [False, True])
def test_missing_facet_after_context_budget_stops_generation(
    publication_chat, monkeypatch, mode, streaming
):
    import core.fast_mode as fast

    docs = []
    for identity, text in [("scope-a", "方面甲的完整证据"), ("scope-b", "长" * 3500)]:
        docs.append(
            Document(
                page_content=text,
                metadata={
                    "source": identity,
                    "grade_score": 0.95,
                    "rerank_probability": 0.95,
                    "facet_support": [{"facet_id": identity, "score": 0.95, "content": text}],
                },
            )
        )
    result = SimpleNamespace(
        documents=docs,
        should_generate=True,
        diagnostics={
            "state": "accept",
            "should_generate": True,
            "degraded": False,
            "plan": {"facet_count": 2, "facet_ids": ["scope-a", "scope-b"]},
        },
    )
    publication_chat.harness.registry.get("retrieve")._workflow.aretrieve.return_value = result
    publication_chat.harness.registry.get("generate")._skill_config.max_context_tokens = 256
    monkeypatch.setattr(fast, "_retrieve_async", AsyncMock(return_value=(docs, result)))
    session = f"facet-budget-{mode}-{streaming}"
    body, _metadata, _wire = exchange(publication_chat, mode, streaming, session)
    assert "资料不足" in body
    assert publication_chat.generated == []
    assert publication_chat.judge.await_count == 0
    history = asyncio.run(publication_chat.memory.get_messages(session))
    assert [message.content for message in history if message.type == "ai"] == [body]


@pytest.mark.parametrize("mode", ["thinking", "fast"])
def test_interrupted_draft_never_becomes_a_public_success(publication_chat, monkeypatch, mode):
    import core.fast_mode as fast

    async def broken(_values):
        text = "user@example.com 未完成的草稿"
        yield text if mode == "thinking" else AIMessage(content=text)
        raise RuntimeError("private failure")

    skill = publication_chat.harness.registry.get("generate")
    skill._skill_config.max_retries = 0
    skill._chain = SimpleNamespace(astream=broken)

    class Prompt:
        def __or__(self, _llm):
            return SimpleNamespace(astream=broken)

    monkeypatch.setattr(fast, "_stream_prompt", Prompt())
    response = publication_chat.client.post(
        "/api/chat/stream",
        json={"message": "查询压力限制", "mode": mode, "session_id": "interrupted"},
    )
    events = [
        json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
    ]
    assert any(event["type"] == "error" for event in events)
    assert not any(event["type"] in ("token", "done") for event in events)
    assert "user@example.com" not in response.text and "private failure" not in response.text
    assert not asyncio.run(publication_chat.memory.get_messages("interrupted"))


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("missing", [False, True])
def test_batch_contract_checks_once_before_publication(
    publication_chat, monkeypatch, tmp_path, streaming, missing
):
    import httpx
    from langchain_openai import ChatOpenAI

    from agent.eval.judge import LLMJudge
    from agent.guardrails.grounding_guardrail import GroundingGuardrail

    monkeypatch.setenv("JUDGE_BATCH_CONTRACT_ENABLED", "true")
    seen = []

    def handle(request):
        payload = json.loads(request.content)
        assert payload["response_format"]["json_schema"]["name"] == "grounding_batch_verdicts"
        prompt = payload["messages"][-1]["content"]
        seen.append(prompt)
        assert "entailed" not in prompt and "{claim}" not in prompt
        claims = json.loads(prompt.split("<<<声明列表>>>\n", 1)[1].split("\n<<<结束>>>", 1)[0])
        assert [row["claim"] for row in claims] == ["压力限制为99 MPa", "不得超过99 MPa"]
        verdicts = [{"id": 0, "supported": True, "rationale": "资料支持"}]
        if not missing:
            verdicts.append({"id": 1, "supported": False, "rationale": "模拟不支持"})
        return httpx.Response(
            200,
            json={
                "id": "batch",
                "model": "test",
                "created": 0,
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": json.dumps({"verdicts": verdicts}),
                        },
                    }
                ],
            },
        )

    transport = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    judge = LLMJudge(cache_path=str(tmp_path / "batch-publication.db"))
    judge._llm = ChatOpenAI(
        model="test",
        base_url="http://127.0.0.1:11434/v1",
        api_key="test-only",
        http_async_client=transport,
        max_retries=0,
    )
    guard = GroundingGuardrail(judge=judge, batch_size=4)
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.acheck_grounding", guard.acheck)

    async def chunks(_values):
        yield "压力限制为99 MPa。不得超过99 MPa。"

    publication_chat.harness.registry.get("generate")._chain = SimpleNamespace(astream=chunks)
    session = f"batch-publication-{streaming}-{missing}"
    try:
        body, metadata, _ = exchange(publication_chat, "thinking", streaming, session)
        receipt = metadata["answer_validation"]["grounding"]
        assert receipt["total"] == 2 and receipt["judged"] == (1 if missing else 2)
        assert receipt["unknown"] == (1 if missing else 0)
        assert receipt["raw_score"] == (1.0 if missing else 0.5)
        assert receipt["degraded"] is missing
        assert len(seen) == 1
        assert metadata["request_cost"]["operations"]["judge"]["started"] == 1
        history = asyncio.run(publication_chat.memory.get_messages(session))
        assert [message.content for message in history if message.type == "ai"] == [body]
    finally:
        judge.close()
        asyncio.run(transport.aclose())
