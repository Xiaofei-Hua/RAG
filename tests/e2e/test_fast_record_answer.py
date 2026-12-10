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
@pytest.mark.parametrize(
    "scenario", ["version", "missing", "multi", "multi_selected", "english_missing"]
)
def test_record_fields_reach_one_checked_generation(client, monkeypatch, streaming, scenario):
    import core.fast_mode as fast

    for flag in [
        "RETRIEVAL_TYPED_COMPARISON_ENABLED",
        "FAST_CITATION_PROMPT_ENABLED",
        "FAST_LLM_NO_THINK_ENABLED",
        "FAST_EVIDENCE_LED_ANSWER_ENABLED",
        "FAST_COMPACT_EVIDENCE_ENABLED",
    ]:
        monkeypatch.setenv(flag, "true")
    selected = scenario == "multi_selected"
    monkeypatch.setenv("RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED", str(selected).lower())
    if scenario in {"multi", "multi_selected"}:
        query = (
            "Compare the recorded airflow rates and power consumption of the Alder blower and "
            "the Birch blower, expressing airflow in cubic metres per hour, and say which has "
            "the larger value for each property."
        )
        texts = [
            "Alder blower specification. The recorded airflow rate is 0.4 m³/s. Power consumption is 190 W.",
            "Birch blower specification. The recorded airflow rate is 0.5 m³/s. Power consumption is 210 W.",
        ]
        answer = "Alder: 1440 m³/h and 190 W [证据1]; Birch: 1800 m³/h and 210 W [证据2]. Birch is greater on both."
    elif scenario == "english_missing":
        query = "Compare the recorded airflow rates of the Alder fan and the Birch fan."
        texts = [
            "Alder fan operating record. The recorded airflow rate is 0.4 m³/s at 45 Pa.",
            "Birch fan operating record. The static pressure setting is 45 Pa. The supply voltage is 24 V. No airflow rate is specified in this record.",
        ]
        answer = "Alder: 0.4 m³/s at 45 Pa [证据1]. Birch specifies no airflow; its 24 V supply is not a flow measurement [证据2]. No order can be established."
    elif scenario == "missing":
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
    if scenario in {"multi", "multi_selected"}:
        docs.append(
            Document(
                page_content="苇溪风机风量记录。静压55 Pa时，记录风量为0.24立方米每秒。",
                metadata={"source": "unrelated.txt", "rerank_probability": 0.8},
            )
        )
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
        if scenario in {"multi", "multi_selected"}:
            assert "正文语言：英语" in requests[0]["messages"][1]["content"]
            assert ("苇溪" in requests[0]["messages"][1]["content"]) is not selected
            assert len(body["sources"]) == (2 if selected else 3)
        assert all(t in requests[0]["messages"][1]["content"] for t in texts)
        assert body["metadata"]["answer_validation"]["grounding"]["raw_score"] is None
    finally:
        asyncio.run(transport.aclose())


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize(
    "query",
    [
        "按 A4 黑白、300 dpi 的记录，比较栖澜扫描仪与牧星扫描仪的单面扫描速度；"
        "另外，牧星的保修是否覆盖意外进水损坏？",
        "Compare the rated pressure of Alder pump and Birch pump; "
        "does the Birch warranty cover water damage?",
    ],
)
def test_partial_comparison_keeps_original_request_plan(client, monkeypatch, streaming, query):
    import core.fast_mode as fast
    from core.retrieval.planner import RetrievalPlanner

    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "false")
    baseline = RetrievalPlanner().plan(query, final_k=3)
    incoming, plans = [], []

    class Planner(RetrievalPlanner):
        def plan(self, query, **kwargs):
            plan = super().plan(query, **kwargs)
            plans.append(plan)
            return plan

    class Retriever:
        async def aretrieve(self, query, **kwargs):
            return []

    workflow = RetrievalWorkflow(retriever=Retriever(), planner=Planner())

    async def retrieve(original_query, top_k, filter_expr):
        incoming.append(original_query)
        result = await workflow.aretrieve(
            original_query, final_k=top_k, filter_expr=filter_expr, include_corrections=False
        )
        return result.documents, result

    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "true")
    monkeypatch.setattr(fast, "fast_generate_async", real_fast_generate_async)
    monkeypatch.setattr(fast, "_retrieve_async", retrieve)
    response = client.post(
        "/api/chat/stream" if streaming else "/api/chat",
        json={"message": query, "mode": "fast"},
    )
    assert response.status_code == 200
    assert incoming == [query]
    assert plans and plans[0] == baseline
    assert all(plan.facets == baseline.facets and not plan.facet_anchors for plan in plans)
    if streaming:
        events = [
            json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
        ]
        result = next(event for event in events if event["type"] == "done")
    else:
        result = response.json()
    assert result["sources"] == []
    assert result["metadata"]["confidence"] is None
