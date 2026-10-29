"""Full Fast API publication keeps record ownership and single-call generation."""

import asyncio
import json

import httpx
import pytest
from langchain_core.documents import Document
from langchain_openai import ChatOpenAI

from core.fast_mode import fast_generate_async as real_fast_generate_async
from core.retrieval.workflow import RetrievalWorkflow


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("missing", [False, True])
def test_record_fields_reach_one_checked_generation(client, monkeypatch, streaming, missing):
    import core.fast_mode as fast

    for flag in [
        "RETRIEVAL_TYPED_COMPARISON_ENABLED",
        "FAST_CITATION_PROMPT_ENABLED",
        "FAST_LLM_NO_THINK_ENABLED",
        "FAST_EVIDENCE_LED_ANSWER_ENABLED",
        "FAST_COMPACT_EVIDENCE_ENABLED",
    ]:
        monkeypatch.setenv(flag, "true")
    if missing:
        query = "比较桂航电源和峦港电源的额定输出功率。"
        texts = [
            "桂航电源规格。额定输出功率为650 W。",
            "峦港电源记录。待机输入功率为4.5 W。本记录未提供额定输出功率。",
        ]
        answer = "桂航电源额定输出功率650 W[证据1]。峦港电源该项未提供，无法比较[证据2]。"
    else:
        query = "比较沙汀接口盒V5.2和沙汀接口盒V5.7的同时输出通道数。"
        texts = [
            f"沙汀接口盒V{v}配置记录。硬件型号为ST-9。固件版本为V{v}。"
            f"在连续输出模式下，同时输出通道数为{n}路。本记录只适用于固件V{v}。"
            for v, n in [("5.2", 6), ("5.7", 10)]
        ]
        answer = "连续输出模式下，V5.2的6路[证据1] < V5.7的10路[证据2]。"
    docs = [
        Document(page_content=t, metadata={"source": f"record-{i}.txt", "rerank_probability": 0.9})
        for i, t in enumerate(texts)
    ]
    retrievals, requests = [], []

    class Retriever:
        async def aretrieve(self, query, **kwargs):
            retrievals.append(query)
            return docs

    workflow = RetrievalWorkflow(retriever=Retriever())

    async def retrieve(query, top_k, filter_expr):
        result = await workflow.aretrieve(
            query, final_k=top_k, filter_expr=filter_expr, include_corrections=False
        )
        return result.documents, result

    def handle(request):
        payload = json.loads(request.content)
        requests.append(payload)
        meta = {"id": "record-test", "model": "qwen3.5:9b", "created": 0}
        message = {"role": "assistant", "content": answer}
        if payload.get("stream"):
            data = meta | {
                "object": "chat.completion.chunk",
                "choices": [{"index": 0, "delta": message, "finish_reason": "stop"}],
            }
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                text="data: " + json.dumps(data) + "\n\ndata: [DONE]\n\n",
            )
        return httpx.Response(
            200,
            json=meta | {"choices": [{"index": 0, "message": message, "finish_reason": "stop"}]},
        )

    transport = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    llm = ChatOpenAI(
        model="qwen3.5:9b",
        base_url="http://127.0.0.1:11434/v1",
        api_key="test-only",
        http_async_client=transport,
        max_retries=0,
    )
    monkeypatch.setattr("models.llm_models.get_llm", lambda: llm)
    monkeypatch.setattr(fast, "fast_generate_async", real_fast_generate_async)
    monkeypatch.setattr(fast, "_chain", None)
    monkeypatch.setattr(fast, "_retrieve_async", retrieve)
    try:
        response = client.post(
            "/api/chat/stream" if streaming else "/api/chat",
            json={"message": query, "mode": "fast"},
        )
        assert response.status_code == 200
        if streaming:
            events = [
                json.loads(line[6:])
                for line in response.text.splitlines()
                if line.startswith("data: ")
            ]
            body = next(e for e in events if e["type"] == "done")
            public = body["full_response"]
        else:
            body = response.json()
            public = body["response"]
        assert public.startswith(answer)
        assert len(requests) == 1 and len(retrievals) == 2
        assert requests[0]["reasoning_effort"] == "none"
        assert "不重复另列依据" in requests[0]["messages"][1]["content"]
        assert all(t in requests[0]["messages"][1]["content"] for t in texts)
        assert body["metadata"]["answer_validation"]["grounding"]["raw_score"] is None
    finally:
        asyncio.run(transport.aclose())
