"""Paired in-process SSE measurement with real local inference and fixed retrieval."""

import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from langchain_core.documents import Document

from core.fast_mode import fast_generate_async
from models.llm_models import get_llm

CASES = [
    (
        "校准记录.txt",
        "根据校准记录，仪器在正常连续使用时的校准周期是多少天？",
        "正常连续使用时，检测仪的校准周期为120天。",
        "120",
    ),
    (
        "收件说明.txt",
        "根据收件说明，工作日当天寄件的截止时间是几点？",
        "工作日当天寄件的截止时间是18点，周末暂停收寄。",
        "18",
    ),
    (
        "仓库手册.txt",
        "根据仓库手册，冷藏柜的温度上限是多少摄氏度？",
        "入库验收时冷藏柜温度上限为7摄氏度。",
        "7",
    ),
]


@pytest.mark.requires_ollama
def test_local_turn_cost(client, monkeypatch):
    from agent.harness import AgentHarness, HarnessConfig
    from core import fast_mode
    from core.intent.classifier import IntentClassifier
    from models import llm_models

    model = get_llm(llm_models.LLMConfig())
    model.cache = False
    calls = []
    original = httpx.AsyncClient.send

    async def counted(self, request, *args, **kwargs):
        if request.url.path.endswith("/chat/completions"):
            calls.append(1)
        return await original(self, request, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "send", counted)
    monkeypatch.setattr(llm_models, "get_llm", lambda *a, **k: model)
    monkeypatch.setattr(fast_mode, "fast_generate_async", fast_generate_async)
    classifier = IntentClassifier(llm=model)
    monkeypatch.setattr("core.intent.classifier.get_intent_classifier", lambda: classifier)
    result = SimpleNamespace(
        documents=[],
        should_generate=True,
        diagnostics={
            "state": "accept",
            "should_generate": True,
            "degraded": False,
        },
    )

    async def retrieve(*args, **kwargs):
        return result

    workflow = SimpleNamespace(aretrieve=retrieve, retrieve=lambda *a, **kw: result)
    monkeypatch.setattr("core.retrieval.workflow.get_retrieval_workflow", lambda: workflow)
    harness = AgentHarness(llm=model, config=HarnessConfig(use_memory=False))
    harness.register_defaults()
    harness.registry.get("retrieve")._workflow = workflow
    monkeypatch.setattr("agent.harness.get_agent_harness", lambda *a, **k: harness)
    rows = []
    first = [None]
    # 在 ASGI 发送处记录首段，避免 TestClient 缓冲整条流造成偏差。
    app = client.app

    async def measured(scope, receive, send):
        async def timed(event):
            if event["type"] == "http.response.body" and first[0] is None:
                for line in event.get("body", b"").decode().splitlines():
                    if line.startswith("data: ") and json.loads(line[6:]).get("type") == "token":
                        first[0] = time.perf_counter()
            await send(event)

        await app(scope, receive, timed)

    monkeypatch.setattr(client._transport, "app", measured)
    try:
        for idx in range(-1, int(os.getenv("RAG_PROBE_ROUNDS", "2")) * len(CASES)):
            name, question, passage, value = CASES[idx % len(CASES)]
            result.documents = [
                Document(
                    page_content=passage,
                    metadata={
                        "source": name,
                        "rerank_prob": 0.98,
                        "rerank_applied": True,
                        "rerank_score": 4.0,
                    },
                )
            ]
            for mode in ("fast", "thinking"):
                first[0], started = None, time.perf_counter()
                calls.clear()
                response = client.post(
                    "/api/chat/stream",
                    json={
                        "message": question,
                        "session_id": f"perf-{mode}-{idx}",
                        "mode": mode,
                    },
                )
                end = time.perf_counter()
                events = [
                    json.loads(line[6:])
                    for line in response.text.splitlines()
                    if line.startswith("data: ")
                ]
                done = next(e for e in events if e["type"] == "done")
                answer = done["full_response"]
                assert first[0] is not None and response.status_code == 200
                assert "".join(e["content"] for e in events if e["type"] == "token") == answer
                if idx >= 0:
                    rows.append(
                        dict(
                            mode=mode,
                            case=idx % len(CASES),
                            calls=len(calls),
                            correct=value in answer
                            and (name in answer or "[证据1]" in answer)
                            and any(item.get("source") == name for item in done["sources"]),
                            first_ms=round((first[0] - started) * 1000, 2),
                            full_ms=round((end - started) * 1000, 2),
                            answer=answer,
                        )
                    )
                    Path(os.environ["RAG_PROBE_RESULTS"]).write_text(
                        json.dumps(rows, ensure_ascii=False, indent=2) + "\n"
                    )
    finally:
        harness.close()
    assert all(row["correct"] for row in rows)
