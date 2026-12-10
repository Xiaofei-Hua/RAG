"""The opt-in factory budget reaches HTTP without bypassing Fast output checks."""

import json
from unittest.mock import AsyncMock

import httpx
import pytest
from langchain_core.documents import Document

from core.fast_mode import fast_generate_async as real_fast_generate_async
from models.llm_models import create_custom_llm as real_create_custom_llm
from models.llm_models import get_llm as real_get_llm


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("judge_only", [False, True])
def test_factory_budget_preserves_checked_json_and_sse(
    client, monkeypatch, streaming, judge_only, tmp_path
):
    import core.fast_mode as fast
    import models.llm_models as models

    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", str(not judge_only).lower())
    monkeypatch.setenv("JUDGE_TOKEN_LIMIT_COMPAT_ENABLED", str(judge_only).lower())
    monkeypatch.setenv("FAST_LLM_NO_THINK_ENABLED", "true")
    monkeypatch.setenv("FAST_CITATION_PROMPT_ENABLED", "true")
    monkeypatch.setattr(models, "_llm_instance", None)
    monkeypatch.setattr(models, "_llm_cache", False)
    monkeypatch.setattr(models, "OPENAI_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr(models, "OPENAI_API_KEY", "test-only")
    monkeypatch.setattr(models, "get_llm", real_get_llm)
    monkeypatch.setattr(models, "create_custom_llm", real_create_custom_llm)
    monkeypatch.setattr(fast, "fast_generate_async", real_fast_generate_async)
    monkeypatch.setattr(fast, "_chain", None)
    monkeypatch.setattr(
        fast,
        "_retrieve_async",
        AsyncMock(
            return_value=(
                [
                    Document(page_content="额定压力为9 MPa。", metadata={"source": "manual.txt"}),
                ],
                None,
            )
        ),
    )
    seen = []
    original_send, original_asend = httpx.Client.send, httpx.AsyncClient.send

    def respond(request):
        payload = json.loads(request.content)
        seen.append(payload)
        text = "额定压力为9 MPa [证据1]。联系电话18512345678。"
        if "<<<声明>>>" in str(payload["messages"]):
            text = '{"supported":true}'
        meta = {"id": "test", "created": 0, "model": "qwen3.5:9b"}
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
                request=request,
                headers={"content-type": "text/event-stream"},
                text="data: " + json.dumps(row) + "\n\ndata: [DONE]\n\n",
            )
        return httpx.Response(
            200,
            request=request,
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

    def send(instance, request, **kwargs):
        return (
            respond(request)
            if request.url.port == 11434
            else original_send(instance, request, **kwargs)
        )

    async def asend(instance, request, **kwargs):
        return (
            respond(request)
            if request.url.port == 11434
            else await original_asend(instance, request, **kwargs)
        )

    monkeypatch.setattr(httpx.Client, "send", send)
    monkeypatch.setattr(httpx.AsyncClient, "send", asend)
    response = client.post(
        "/api/chat/stream" if streaming else "/api/chat",
        json={
            "message": "设备额定压力是多少？",
            "mode": "fast",
            "session_id": "budget-factory",
        },
    )
    assert response.status_code == 200
    if streaming:
        events = [
            json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
        ]
        body = next(event for event in events if event["type"] == "done")
        assert "18512345678" not in "".join(event.get("content", "") for event in events)
        answer = body["full_response"]
    else:
        body = response.json()
        answer = body["response"]
    assert "9 MPa" in answer and "[证据1]" in answer and "18512345678" not in answer
    grounding = body["metadata"]["answer_validation"]["grounding"]
    assert grounding["raw_score"] is None and grounding["judged"] == 0
    assert len(seen) == 1
    if judge_only:
        assert seen[0]["max_completion_tokens"] == 4096 and "max_tokens" not in seen[0]
        from agent.eval.judge import LLMJudge

        judge = LLMJudge(cache_path=str(tmp_path / "api-judge.db"))
        try:
            assert judge.entail("额定压力9 MPa。", "额定压力9 MPa。").supported is True
        finally:
            judge.close()
        assert len(seen) == 2
        assert seen[1]["max_tokens"] == 4096 and "max_completion_tokens" not in seen[1]
    else:
        assert seen[0]["max_tokens"] == 4096 and "max_completion_tokens" not in seen[0]
    assert seen[0]["reasoning_effort"] == "none"
