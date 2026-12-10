"""Exercise the real HTTP fast route and async provider serialization in process."""

import asyncio
import json

import httpx
import pytest
from langchain_core.documents import Document
from langchain_openai import ChatOpenAI

from core.fast_mode import fast_generate_async as real_fast_generate_async
from models.llm_models import get_llm as real_get_llm


@pytest.mark.parametrize("dialect", ["openai", "ollama"])
@pytest.mark.parametrize("effort", [None, "none", "high"])
def test_http_fast_route_sends_effort_and_returns_grounded_answer(
    client, monkeypatch, effort, dialect
):
    import core.fast_mode as fast
    import models.llm_models as models

    requests = []

    def upstream(request):
        requests.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "id": "fixture",
                "object": "chat.completion",
                "created": 1,
                "model": "fixture",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": "维护周期为 17 天，来源 DOC-17。",
                        },
                    }
                ],
            },
        )

    async def retrieve(*args, **kwargs):
        return [
            Document(page_content="维护周期为 17 天。", metadata={"source": "DOC-17", "score": 0.9})
        ], None

    transport = httpx.MockTransport(upstream)
    async_client = httpx.AsyncClient(transport=transport)

    actual_ollama = getattr(models, "_OllamaChatOpenAI", ChatOpenAI)

    def build(cls):
        def configured(**kwargs):
            kwargs["cache"] = False
            return cls(**kwargs, http_async_client=async_client)

        return configured

    monkeypatch.setattr(models, "ChatOpenAI", build(ChatOpenAI))
    monkeypatch.setattr(models, "_OllamaChatOpenAI", build(actual_ollama), raising=False)
    monkeypatch.setattr(models, "LLM_API_DIALECT", dialect, raising=False)
    monkeypatch.setattr(models, "LLM_REASONING_EFFORT", effort, raising=False)
    monkeypatch.setattr(models, "_llm_instance", None)
    monkeypatch.setattr(models, "get_llm", lambda: real_get_llm(models.LLMConfig(max_tokens=8192)))
    monkeypatch.setattr(fast, "_chain", None)
    monkeypatch.setattr(fast, "_retrieve_async", retrieve)
    monkeypatch.setattr(fast, "fast_generate_async", real_fast_generate_async)
    try:
        response = client.post("/api/chat", json={"message": "DOC-17 维护周期", "mode": "fast"})
    finally:
        asyncio.run(async_client.aclose())
    assert response.status_code == 200
    from agent.guardrails.prompts import SAFETY_DISCLAIMER

    assert response.json()["response"] == (
        "维护周期为 17 天，来源 DOC-17。\n\n> 提示：声明尚未完成依据核验，请核对原始资料。"
        + SAFETY_DISCLAIMER
    )
    assert response.json()["sources"][0]["source"] == "DOC-17"
    assert len(requests) == 1
    if effort is None:
        assert "reasoning_effort" not in requests[0]
    else:
        assert requests[0]["reasoning_effort"] == effort

    key = "max_tokens" if dialect == "ollama" else "max_completion_tokens"
    other = "max_completion_tokens" if dialect == "ollama" else "max_tokens"
    assert requests[0][key] == 8192
    assert other not in requests[0]
