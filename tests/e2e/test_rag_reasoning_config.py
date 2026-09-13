"""Exercise the real HTTP fast route and async provider serialization in process."""

import json

import httpx
import pytest
from langchain_core.documents import Document
from langchain_openai import ChatOpenAI

from core.fast_mode import fast_generate_async as real_fast_generate_async
from models.llm_models import get_llm as real_get_llm


@pytest.mark.parametrize("effort", [None, "none", "high"])
def test_http_fast_route_sends_effort_and_returns_grounded_answer(client, monkeypatch, effort):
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

    def build(**kwargs):
        kwargs["cache"] = False
        return ChatOpenAI(**kwargs, http_async_client=async_client)

    monkeypatch.setattr(models, "ChatOpenAI", build)
    monkeypatch.setattr(models, "LLM_REASONING_EFFORT", effort, raising=False)
    monkeypatch.setattr(models, "_llm_instance", None)
    monkeypatch.setattr(models, "get_llm", real_get_llm)
    monkeypatch.setattr(fast, "_chain", None)
    monkeypatch.setattr(fast, "_retrieve_async", retrieve)
    monkeypatch.setattr(fast, "fast_generate_async", real_fast_generate_async)
    response = client.post("/api/chat", json={"message": "DOC-17 维护周期", "mode": "fast"})
    assert response.status_code == 200
    assert response.json()["response"] == "维护周期为 17 天，来源 DOC-17。"
    assert response.json()["sources"][0]["source"] == "DOC-17"
    assert len(requests) == 1
    if effort is None:
        assert "reasoning_effort" not in requests[0]
    else:
        assert requests[0]["reasoning_effort"] == effort
