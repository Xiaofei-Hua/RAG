"""Exercise provider budgets at the serialized HTTP boundary."""

import asyncio
import json

import httpx
import pytest
from langchain_openai import ChatOpenAI

TOOL = {
    "type": "function",
    "function": {
        "name": "lookup",
        "description": "查询资料",
        "strict": True,
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
    },
}


@pytest.mark.parametrize("factory", ["get_llm", "create_custom_llm"])
@pytest.mark.parametrize("mode", ["sync", "async", "stream", "astream"])
@pytest.mark.parametrize("override", ["config", "bind", "invoke", "conflict", "absent"])
def test_provider_budget_preserves_other_wire_fields(monkeypatch, factory, mode, override):
    import models.llm_models as models

    captured = []
    content = '{"binary_score":"yes"}'

    def upstream(request):
        payload = json.loads(request.content)
        captured.append(payload)
        base = {"id": "fixture", "created": 1, "model": "fixture"}
        if payload["stream"]:
            chunks = [
                dict(base, choices=[{"index": 0, "delta": {"content": content}}]),
                dict(base, choices=[{"index": 0, "delta": {}, "finish_reason": "stop"}]),
            ]
            body = "".join(f"data: {json.dumps(chunk)}\n\n" for chunk in chunks)
            return httpx.Response(
                200,
                content=(body + "data: [DONE]\n\n").encode(),
                headers={"content-type": "text/event-stream"},
            )
        return httpx.Response(
            200,
            json=dict(
                base,
                choices=[
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": content},
                        "finish_reason": "stop",
                    }
                ],
            ),
        )

    actual_ollama = getattr(models, "_OllamaChatOpenAI", ChatOpenAI)
    monkeypatch.setattr(models, "LLM_MODEL", "fixture")
    monkeypatch.setattr(models, "_llm_instance", None)
    transport = httpx.MockTransport(upstream)
    async_client = httpx.AsyncClient(transport=transport)
    with httpx.Client(transport=transport) as client:

        def build(cls):
            def configured(**kwargs):
                kwargs["cache"] = False
                return cls(**kwargs, http_client=client, http_async_client=async_client)

            return configured

        monkeypatch.setattr(models, "ChatOpenAI", build(ChatOpenAI))
        monkeypatch.setattr(models, "_OllamaChatOpenAI", build(actual_ollama), raising=False)
        try:
            for dialect in ("openai", "ollama"):
                monkeypatch.setattr(models, "LLM_API_DIALECT", dialect, raising=False)
                config = dict(
                    max_tokens=None if override == "absent" else 8192,
                    temperature=0.7,
                    reasoning_effort="high",
                    api_key="fixture",
                    base_url="http://provider.invalid/v1",
                )
                if factory == "get_llm":
                    llm = models.get_llm(models.LLMConfig(**config))
                else:
                    llm = models.create_custom_llm(**config)
                bound = llm.bind(tools=[TOOL])
                kwargs = {}
                expected = None if override == "absent" else 8192
                if override == "bind":
                    bound = bound.bind(max_tokens=32)
                    expected = 32
                elif override == "invoke":
                    kwargs = {"max_completion_tokens": 8}
                    expected = 8
                elif override == "conflict":
                    kwargs = {"max_tokens": 17, "max_completion_tokens": 23}
                    expected = 17

                async def run_async():
                    if mode == "async":
                        return (await bound.ainvoke("查询资料", **kwargs)).content
                    return "".join(
                        [part.content async for part in bound.astream("查询资料", **kwargs)]
                    )

                if mode == "sync":
                    answer = bound.invoke("查询资料", **kwargs).content
                elif mode == "stream":
                    answer = "".join(p.content for p in bound.stream("查询资料", **kwargs))
                else:
                    answer = asyncio.run(run_async())
                assert answer == content
                payload = captured[-1]
                key = "max_tokens" if dialect == "ollama" else "max_completion_tokens"
                other = "max_completion_tokens" if dialect == "ollama" else "max_tokens"
                assert other not in payload
                if expected is None:
                    assert key not in payload
                else:
                    assert payload[key] == expected
        finally:
            asyncio.run(async_client.aclose())
    assert len(captured) == 2
    for payload in captured:
        payload.pop("max_tokens", None)
        payload.pop("max_completion_tokens", None)
    assert captured[0] == captured[1]
    assert captured[0]["tools"] == [TOOL]
    assert captured[0]["reasoning_effort"] == "high"


def test_invalid_dialect_fails_without_echoing_value():
    from models.llm_models import LLMConfig

    with pytest.raises(ValueError) as error:
        LLMConfig(api_dialect="invalid-sensitive-value")
    assert "invalid-sensitive-value" not in str(error.value)


def test_phm_bundle_explicitly_selects_ollama(tmp_path):
    from scripts.configure_phm_component import build_launch, render_bundle

    bundle = tmp_path / "bundle"
    render_bundle(bundle)
    assert build_launch(bundle, "rag", {})["env"]["LLM_API_DIALECT"] == "ollama"
