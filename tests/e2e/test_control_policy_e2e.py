import asyncio
import json
from unittest.mock import AsyncMock

import httpx
import pytest
from langchain_core.documents import Document
from langchain_openai import ChatOpenAI

from core.fast_mode import fast_generate_async as real_fast_generate_async


@pytest.mark.parametrize("evidence_led", [False, True])
@pytest.mark.parametrize("model_name", ["qwen3:14b", "qwen3.5:9b"])
@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("citation_rules", [False, True])
@pytest.mark.parametrize(
    "missing_information,comparison", [(False, False), (True, False), (False, True)]
)
def test_fast_policy_reaches_model_and_keeps_output_checks(
    client,
    monkeypatch,
    streaming,
    citation_rules,
    missing_information,
    model_name,
    comparison,
    evidence_led,
):
    import core.fast_mode as fast

    monkeypatch.setenv("FAST_EVIDENCE_LED_ANSWER_ENABLED", str(evidence_led).lower())
    monkeypatch.setenv("FAST_LLM_NO_THINK_ENABLED", "true")
    monkeypatch.setenv("FAST_ANSWER_CONTRACT_ENABLED", "true")
    monkeypatch.setenv("FAST_QUERY_REREAD_ENABLED", "true")
    monkeypatch.setenv("FAST_CITATION_PROMPT_ENABLED", str(citation_rules).lower())
    seen = []
    fact = "本次资料未提供采购价格" if missing_information else "额定电压为24 V"
    if comparison:
        fact = "青岚模块的额定电压24 V高于白沙模块的12 V"
    answer = fact + "。引用：[证据1]。联系电话18512345678。"

    def handle(request):
        body = json.loads(request.content)
        seen.append(body)
        metadata = {"id": "test", "model": model_name, "created": 0}
        if body.get("stream"):
            row = metadata | {
                "object": "chat.completion.chunk",
                "choices": [
                    {
                        "index": 0,
                        "delta": {"role": "assistant", "content": answer},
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
            json=metadata
            | {
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": answer},
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    sync = httpx.Client(transport=httpx.MockTransport(handle))
    asynchronous = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    llm = ChatOpenAI(
        model=model_name,
        base_url="http://127.0.0.1:11434/v1",
        api_key="test-only",
        max_tokens=4096,
        max_retries=0,
        http_client=sync,
        http_async_client=asynchronous,
    )
    monkeypatch.setattr("models.llm_models.get_llm", lambda: llm)
    monkeypatch.setattr(fast, "fast_generate_async", real_fast_generate_async)
    monkeypatch.setattr(fast, "_chain", None)
    monkeypatch.setattr(
        fast,
        "_retrieve_async",
        AsyncMock(
            return_value=(
                [
                    Document(
                        page_content="青岚模块额定电压24 V。白沙模块额定电压12 V。"
                        if comparison
                        else "额定电压24 V。未提供采购价格。",
                        metadata={"source": "module.txt"},
                    )
                ],
                None,
            )
        ),
    )
    try:
        response = client.post(
            "/api/chat/stream" if streaming else "/api/chat",
            json={
                "message": "比较青岚模块和白沙模块的额定电压。"
                if comparison
                else "青岚模块采购价格是多少？"
                if missing_information
                else "青岚模块额定电压是多少？",
                "mode": "fast",
                "session_id": "policy-test",
            },
        )
        assert response.status_code == 200
        if streaming:
            events = [
                json.loads(line[6:])
                for line in response.text.splitlines()
                if line.startswith("data: ")
            ]
            body = next(event for event in events if event["type"] == "done")
            assert "18512345678" not in "".join(event.get("content", "") for event in events)
        else:
            body = response.json()
        public_answer = body["full_response"] if streaming else body["response"]
        assert "18512345678" not in public_answer
        assert fact in public_answer and "[证据1]" in public_answer
        assert body["metadata"]["answer_validation"]["action"] != "escalate"
        grounding = body["metadata"]["answer_validation"]["grounding"]
        assert grounding["raw_score"] is None
        assert grounding["judged"] == 0
        assert grounding["reason"] == "fast_mode"
        assert len(seen) == 1
        assert seen[0]["model"] == model_name
        assert seen[0]["reasoning_effort"] == "none"
        from core.prompts.domain_profile import get_active_profile

        assert (
            get_active_profile().prompts["fast_answer_contract"]
            in seen[0]["messages"][0]["content"]
        ) is comparison
        assert "请再次阅读原始问题" in seen[0]["messages"][1]["content"]
        if evidence_led:
            assert (
                get_active_profile()
                .prompts["fast_evidence_led_rules"]
                .format(
                    fast_response_language="原问题明确指定的语言；未指定时用原问题的主要语言",
                    fast_comparison_guidance=(
                        get_active_profile().prompts["fast_evidence_comparison_rules"]
                        if comparison
                        else ""
                    ),
                )
                in seen[0]["messages"][1]["content"]
            )
        assert "max_tokens" not in seen[0]
        assert ("快速回答引用要求" in seen[0]["messages"][0]["content"]) is citation_rules
    finally:
        sync.close()
        asyncio.run(asynchronous.aclose())
