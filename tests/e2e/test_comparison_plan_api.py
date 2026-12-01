"""Verify deterministic delivery through real Fast entries and API publication."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from langchain_core.documents import Document
from langchain_openai import ChatOpenAI

from core.fast_mode import fast_generate_async as real_fast_async


def test_calculation_only_fast_retrieves_each_required_field_before_answering(monkeypatch):
    from core.fast_mode import fast_generate
    from core.retrieval.workflow import RetrievalWorkflow

    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "true")
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "false")
    queries = []

    class Retriever:
        def retrieve(self, query, **kwargs):
            queries.append(query)
            data = {"风桥风机 标称风量": "1 m³/s", "石谷风机 标称风量": "2400 m³/h"}
            if query not in data:
                return []
            name, field = query.split()
            return [
                Document(
                    page_content=f"{name}{field}为{data[query]}。",
                    metadata={
                        "source": f"{name}.md",
                        "rerank_probability": 0.9,
                    },
                )
            ]

    monkeypatch.setattr("core.retrieval.workflow._workflow", RetrievalWorkflow(Retriever()))
    monkeypatch.setattr("models.llm_models.get_llm", lambda: pytest.fail("unnecessary LLM call"))
    answer = fast_generate("比较风桥风机与石谷风机的标称风量，统一为m³/h。")
    assert queries == ["风桥风机 标称风量", "石谷风机 标称风量"]
    assert "3600" in answer.answer and " > " in answer.answer
    assert [doc["source"] for doc in answer.sources] == ["风桥风机.md", "石谷风机.md"]
    assert answer.answer_validation["grounding"]["raw_score"] is None


@pytest.mark.parametrize("entry", ["sync", "async", "stream", "json", "sse"])
@pytest.mark.parametrize("enabled", [False, True, None])
@pytest.mark.parametrize("record_header", [False, True])
def test_plan_uses_zero_models_before_checked_publication(
    client, monkeypatch, fake_session_memory, entry, enabled, record_header
):
    import core.fast_mode as fast
    from core.intent.classifier import IntentResult, IntentType

    if enabled is None:
        from dataclasses import replace

        from utils import env_utils

        monkeypatch.setattr(
            env_utils,
            "_EMBEDDING_SETTINGS",
            replace(env_utils._EMBEDDING_SETTINGS, is_bge_m3=True, provider="local"),
        )
        monkeypatch.setattr(env_utils, "LLM_MODEL", "qwen3.5:9b")
        monkeypatch.setattr(env_utils, "OPENAI_BASE_URL", "http://127.0.0.1:11434/v1")
        for flag in (
            "RAG_ARCHITECTURE",
            "FAST_COMPARISON_PLAN_ENABLED",
            "FAST_NUMERIC_COMPARISON_ENABLED",
            "FAST_EVIDENCE_LED_ANSWER_ENABLED",
            "FAST_CITATION_PROMPT_ENABLED",
            "FAST_QUERY_REREAD_ENABLED",
            "FAST_LLM_NO_THINK_ENABLED",
            "FAST_ANSWER_CONTRACT_ENABLED",
        ):
            monkeypatch.delenv(flag, raising=False)
        enabled = True
    else:
        for flag in (
            "FAST_EVIDENCE_LED_ANSWER_ENABLED",
            "FAST_CITATION_PROMPT_ENABLED",
            "FAST_QUERY_REREAD_ENABLED",
            "FAST_LLM_NO_THINK_ENABLED",
        ):
            monkeypatch.setenv(flag, "true")
        monkeypatch.setenv("FAST_NUMERIC_COMPARISON_ENABLED", "true")
        monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", str(enabled).lower())
        monkeypatch.setenv("FAST_ANSWER_CONTRACT_ENABLED", "false")
    monkeypatch.setattr(fast, "_chain", None)
    monkeypatch.setattr(fast, "fast_generate_async", real_fast_async)
    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            aclassify=AsyncMock(
                return_value=IntentResult(intent=IntentType.RAG_QUERY, confidence=0.9)
            )
        ),
    )
    docs = [
        Document(page_content="乙风机标称风量为5000 m³/h。", metadata={"source": "second.txt"}),
        Document(page_content="甲风机标称风量为1 m³/s。", metadata={"source": "first.txt"}),
    ]
    if record_header:
        docs[0].page_content = "乙风机风量记录。测试静压为0 Pa时，风量为5000 m³/h。"
        docs[1].page_content = "甲风机风量记录。测试静压为0 Pa时，风量为1 m³/s。"
    monkeypatch.setattr(fast, "_retrieve_sync", lambda *args, **kwargs: (docs, None))
    monkeypatch.setattr(fast, "_retrieve_async", AsyncMock(return_value=(docs, None)))
    expected_context, kept, _ = fast._prepare_documents(docs)
    assert len(kept) == 2
    seen = []
    text = "乙风机记录值5000 m³/h高于甲风机换算值3600 m³/h。[证据1][证据2]联系user@example.com。"

    def handle(request):
        payload = json.loads(request.content)
        seen.append(payload)
        assert payload["reasoning_effort"] == "none"
        meta = {"id": "numeric", "created": 0, "model": "qwen3.5:9b"}
        if payload.get("stream"):
            row = meta | {
                "object": "chat.completion.chunk",
                "choices": [
                    {
                        "index": 0,
                        "delta": {"role": "assistant", "content": text},
                        "finish_reason": "stop",
                    }
                ],
            }
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                text="data: " + json.dumps(row) + "\n\ndata: [DONE]\n\n",
            )
        return httpx.Response(
            200,
            json=meta
            | {
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": text},
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    sync = httpx.Client(transport=httpx.MockTransport(handle))
    async_client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    model = ChatOpenAI(
        model="qwen3.5:9b",
        base_url="http://127.0.0.1:11434/v1",
        api_key="test-only",
        max_tokens=4096,
        max_retries=0,
        http_client=sync,
        http_async_client=async_client,
    )
    model_accesses = []

    def get_model():
        model_accesses.append(True)
        return model

    monkeypatch.setattr("models.llm_models.get_llm", get_model)
    query = "比较甲风机和乙风机的标称风量，统一为m³/h。"
    if record_header:
        query = query.replace("标称风量", "风量")
    try:
        if entry == "sync":
            result = fast.fast_generate(query)
            body, receipt = result.answer, result.answer_validation
        elif entry == "async":
            result = asyncio.run(fast.fast_generate_async(query))
            body, receipt = result.answer, result.answer_validation
        elif entry == "stream":

            async def collect():
                return [event async for event in fast.fast_generate_stream(query)]

            events = asyncio.run(collect())
            result = next(e for e in events if e["type"] == "done")
            body, receipt = result["full_response"], result["answer_validation"]
            assert "".join(e["content"] for e in events if e["type"] == "token") == body
        else:
            response = client.post(
                "/api/chat/stream" if entry == "sse" else "/api/chat",
                json={"message": query, "mode": "fast", "session_id": "numeric"},
            )
            assert response.status_code == 200
            if entry == "sse":
                events = [
                    json.loads(line[6:])
                    for line in response.text.splitlines()
                    if line.startswith("data: ")
                ]
                result = next(e for e in events if e["type"] == "done")
                body = result["full_response"]
            else:
                result = response.json()
                body = result["response"]
            receipt = result["metadata"]["answer_validation"]
            history = asyncio.run(fake_session_memory.get_messages("numeric"))
            assert [m.content for m in history if m.type == "ai"] == [body]
        assert len(seen) == (0 if enabled else 1)
        assert len(model_accesses) == (0 if enabled else 1)
        if enabled:
            assert "3600" in body and "5000" in body and " < " in body
            assert "换算为" in body and "[证据1]" in body and "[证据2]" in body
        else:
            assert expected_context in seen[0]["messages"][-1]["content"]
        assert "user@example.com" not in body
        assert receipt["grounding"]["raw_score"] is None
        assert receipt["grounding"]["judged"] == 0
        assert receipt["grounding"]["degraded"] is True
    finally:
        sync.close()
        asyncio.run(async_client.aclose())
