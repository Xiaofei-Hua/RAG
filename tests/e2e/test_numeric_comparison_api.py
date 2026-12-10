"""Exercise the three Fast entries and HTTP publication with an actual model adapter."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from langchain_core.documents import Document
from langchain_openai import ChatOpenAI

from core.fast_mode import fast_generate_async as real_fast_async


@pytest.mark.parametrize("entry", ["sync", "async", "stream", "json", "sse"])
@pytest.mark.parametrize("enabled", [False, True])
def test_numeric_data_reaches_one_http_and_checked_publication(
    client, monkeypatch, fake_session_memory, entry, enabled
):
    import core.fast_mode as fast
    from core.intent.classifier import IntentResult, IntentType

    for flag in (
        "FAST_EVIDENCE_LED_ANSWER_ENABLED",
        "FAST_CITATION_PROMPT_ENABLED",
        "FAST_QUERY_REREAD_ENABLED",
        "FAST_LLM_NO_THINK_ENABLED",
    ):
        monkeypatch.setenv(flag, "true")
    monkeypatch.setenv("FAST_NUMERIC_COMPARISON_ENABLED", str(enabled).lower())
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
    monkeypatch.setattr("models.llm_models.get_llm", lambda: model)
    query = "比较甲风机和乙风机的标称风量，统一为m³/h。"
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
        assert len(seen) == 1
        human = seen[0]["messages"][-1]["content"]
        assert expected_context in human
        assert ("<<<DERIVED_RECORD_VALUES>>>" in human) is enabled
        assert ("须在正文明确说明换算结果及对应的原文数值和单位" in human) is enabled
        if enabled:
            derived = json.loads(
                human.split("<<<DERIVED_RECORD_VALUES>>>\n", 1)[1].split(
                    "\n<<<END_DERIVED_RECORD_VALUES>>>", 1
                )[0]
            )
            assert derived["relation"] == "<"
            assert [x["source_number"] for x in derived["records"]] == [2, 1]
        assert "user@example.com" not in body
        assert receipt["grounding"]["raw_score"] is None
        assert receipt["grounding"]["judged"] == 0
        assert receipt["grounding"]["degraded"] is True
    finally:
        sync.close()
        asyncio.run(async_client.aclose())
