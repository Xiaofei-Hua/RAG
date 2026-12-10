import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.documents import Document

from core.fast_mode import fast_generate_async as real_fast_generate
from core.intent.classifier import IntentResult, IntentType
from core.retrieval.hybrid_retriever import HybridRetriever, HybridRetrieverConfig, RetrievalResult
from core.retrieval.workflow import RetrievalWorkflow


@pytest.mark.parametrize("oversize,streaming", [(False, False), (True, False), (True, True)])
def test_fast_chat_uses_the_only_answer_that_fits(client, monkeypatch, oversize, streaming):
    import core.fast_mode as fast

    fact = "寄件截止时间为十八点。"
    docs = [
        Document(
            page_content="资料" * 595,
            metadata={"source": name, "status": "active", "grade_score": 0.01},
        )
        for name in ("会议室", "绿化")
    ]
    docs.append(
        Document(
            page_content=fact + "甲" * (3900 if oversize else 1180),
            metadata={"source": "寄件规则", "grade_score": 0.93},
        )
    )
    backend = SimpleNamespace(retrieve=lambda *args, **kwargs: docs)
    monkeypatch.setattr("core.retrieval.workflow._workflow", RetrievalWorkflow(backend))
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    monkeypatch.setattr(fast, "fast_generate_async", real_fast_generate)
    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            aclassify=AsyncMock(
                return_value=IntentResult(intent=IntentType.RAG_QUERY, confidence=0.95)
            )
        ),
    )
    chain = SimpleNamespace(ainvoke=AsyncMock(return_value=fact + "[证据1]"))
    monkeypatch.setattr(fast, "_get_chain", lambda _: chain)
    response = client.post(
        "/api/chat/stream" if streaming else "/api/chat",
        json={"message": "寄件截止时间是几点？", "mode": "fast"},
    )
    assert response.status_code == 200
    if streaming:
        events = [
            json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
        ]
        data = next(event for event in events if event["type"] == "done")
    else:
        data = response.json()
    meta = data["metadata"]
    assert meta["retrieval_diagnostics"]["should_generate"] is not oversize
    assert meta["request_cost"]["operations"].get("generate", {}).get("started", 0) == int(
        not oversize
    )
    if oversize:
        assert fact not in data.get("response", data.get("full_response", ""))
        chain.ainvoke.assert_not_awaited()
    else:
        assert fact in chain.ainvoke.call_args.args[0]["context"]
        assert data["sources"][0]["source"] == "寄件规则"


@pytest.mark.parametrize("mode", ["fast", "thinking"])
@pytest.mark.parametrize("enabled", [False, True])
def test_chat_uses_the_optional_grade_before_generating(tool_chat, monkeypatch, enabled, mode):
    import core.fast_mode as fast

    question = "RFC-9110 规定什么？"
    fact = "RFC-9110 规定 HTTP 语义。"
    doc = Document(page_content=fact, metadata={"source": "http.txt", "chunk_id": "section-1"})
    backend = HybridRetriever(
        config=HybridRetrieverConfig(
            enable_reranker=False, enable_mmr=False, enable_native_sparse=False, enable_graph=False
        )
    )
    legs = ([RetrievalResult(doc, 0.92, "dense", 1)], [RetrievalResult(doc, 8.0, "sparse", 1)], [])
    monkeypatch.setattr(backend, "_aparallel_retrieve", AsyncMock(return_value=legs))
    monkeypatch.setattr(backend, "_parallel_retrieve", lambda *args: legs)
    monkeypatch.setenv("RETRIEVAL_CACHE_ENABLED", "false")
    monkeypatch.setenv("RAG_ARCHITECTURE", "configured")
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    monkeypatch.setenv("RETRIEVAL_SUPPORT_GRADE_ENABLED", str(enabled))
    monkeypatch.setenv("EMBEDDING_PROVIDER", "api")
    workflow = RetrievalWorkflow(backend)
    monkeypatch.setattr("core.retrieval.workflow._workflow", workflow)
    retrieve = tool_chat.harness.registry.require("retrieve")
    retrieve._workflow, retrieve._mcp_client = workflow, None
    tool_chat.calls.append({"name": "rag_retrieve", "args": {"query": question}, "id": "rfc"})
    monkeypatch.setattr(fast, "fast_generate_async", real_fast_generate)
    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            aclassify=AsyncMock(
                return_value=IntentResult(intent=IntentType.RAG_QUERY, confidence=0.95)
            )
        ),
    )
    model = Mock(model_name="api-model")
    message = SimpleNamespace(
        content=json.dumps({"verdicts": [{"id": 1, "supported": True, "quote": fact}]})
    )
    judge = AsyncMock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=message)]))
    model.root_async_client.with_options.return_value.chat.completions.create = judge
    monkeypatch.setattr("models.llm_models.get_llm", lambda: model)
    prompts = []

    def answer(values):
        prompts.append(values["context"])
        return fact + "[证据1]"

    async def stream(values):
        yield answer(values)

    monkeypatch.setattr(
        fast, "_get_chain", lambda _: SimpleNamespace(ainvoke=AsyncMock(side_effect=answer))
    )
    tool_chat.harness.registry.require("generate")._chain = SimpleNamespace(astream=stream)
    try:
        response = tool_chat.client.post("/api/chat", json={"message": question, "mode": mode})
        assert response.status_code == 200
        body = response.json()
        assert judge.await_count == int(enabled)
        assert body["metadata"]["retrieval_diagnostics"]["should_generate"] is enabled
        if enabled:
            assert prompts and all(fact in prompt for prompt in prompts)
            assert fact in body["response"] and "[证据1]" in body["response"]
            assert [item["source"] for item in body["sources"]] == ["http.txt"]
        else:
            assert prompts == [] and fact not in body["response"]
    finally:
        backend.close()
