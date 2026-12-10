"""Paired in-process SSE measurement with real local inference and fixed retrieval."""

import json
import os
import re
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from langchain_core.documents import Document

from core.fast_mode import fast_generate_async
from core.retrieval.planner import safe_default_plan
from models.llm_models import get_llm

CASES = [
    (
        "校准记录.txt",
        "根据校准记录，仪器在正常连续使用时的校准周期是多少天？",
        "正常连续使用时，检测仪的校准周期为120天。",
        "120天",
    ),
    (
        "收件说明.txt",
        "根据收件说明，工作日当天寄件的截止时间是几点？",
        "工作日当天寄件的截止时间是18点，周末暂停收寄。",
        "18点",
    ),
    (
        "仓库手册.txt",
        "根据仓库手册，冷藏柜的温度上限是多少摄氏度？",
        "入库验收时冷藏柜温度上限为7摄氏度。",
        "7摄氏度",
    ),
]


HOLDOUT = [
    ("场馆指南.txt", "根据场馆指南，主厅的座位容量是多少人？", "主厅的座位容量为480人。", "480人"),
    ("出借须知.txt", "根据出借须知，设备的租用期限是多少周？", "设备的租用期限为6周。", "6周"),
    (
        "运费说明.txt",
        "根据运费说明，普通包裹的单件费用是多少元？",
        "普通包裹的单件费用为23元。",
        "23元",
    ),
    (
        "场馆指南.txt",
        "根据场馆指南，副厅的座位容量是多少人？",
        "主厅的座位容量为480人。",
        ("主厅", "副厅", "480人"),
    ),
    (
        "出借须知.txt",
        "根据出借须知，设备的保修期限是多少周？",
        "设备的租用期限为6周。",
        ("租用", "保修", "6周"),
    ),
    (
        "运费说明.txt",
        "根据运费说明，冬季普通包裹的单件费用是多少元？",
        "仅夏季普通包裹的单件费用为23元。",
        ("夏季", "冬季", "23元"),
    ),
]


def _correct(answer, name, value, sources):
    cited = (name in answer or "[证据1]" in answer) and any(
        item.get("source") == name for item in sources
    )
    if isinstance(value, tuple):
        supported, missing, recorded = value
        lead = answer.splitlines()[0] if answer else ""
        if not cited or not re.search(r"无法确认|无法确定|未知|没有提供|未提供|未提及", lead):
            return False
        # 可解释另一个对象的实际记录，但不能将该量值绑定到缺项上。
        for clause in re.split(r"[，,。；;！？\n]", re.sub(r"[ \t]|\[证据\d+\]", "", answer)):
            if re.search(r"\d", clause) and (
                missing in clause or supported not in clause or recorded not in clause
            ):
                return False
        return True
    normalized = re.sub(r"\s+", "", answer).replace("℃", "摄氏度").replace("18:00", "18点")
    return cited and bool(re.search(r"(?<![\d.-])" + re.escape(value), normalized))


def test_missing_field_scoring():
    name, _, _, value = HOLDOUT[4]
    sources = [{"source": name}]
    lead = "保修期限未知，"
    assert _correct(lead + "租用期限为6周。[证据1]", name, value, sources)
    for wrong in ("保修期限为6周", "6周", "租用期限为7周"):
        assert not _correct(lead + wrong + "。[证据1]", name, value, sources)
    assert not _correct(lead + "租用期限为6周。[无效引用]", name, value, sources)


def _paired_order(idx, size):
    round_number, case = divmod(idx, size)
    return ("on", "off") if (case + round_number) % 2 else ("off", "on")


@pytest.mark.parametrize("size", [3, 6])
def test_each_case_swaps_order_between_rounds(size):
    for case in range(size):
        first = _paired_order(case, size)
        assert first == (("on", "off") if case % 2 else ("off", "on"))
        assert _paired_order(case + size, size) == first[::-1]


@pytest.mark.requires_ollama
def test_local_turn_cost(client, monkeypatch):
    from agent.harness import AgentHarness, HarnessConfig
    from core import fast_mode
    from core.intent.classifier import IntentClassifier
    from models import llm_models

    model = get_llm(llm_models.LLMConfig())
    model.cache = False
    selection = os.getenv("RAG_PROBE_HOLDOUT")
    cases = {"1": HOLDOUT, "answerable": HOLDOUT[:3]}.get(selection, CASES)
    attributes = selection == "attributes"
    if attributes:
        sample = json.loads(
            (Path(__file__).parents[1] / "fixtures/attribute_choice.json").read_text()
        )
        cases = [
            (
                "出借须知.txt",
                item["question"],
                sample["text"],
                "6周" if item["supported"] else ("租用", item["attribute"][:-2], "6周"),
            )
            for item in sample["cases"]
        ]
    paired = attributes or os.getenv("RAG_PROBE_PROGRESS") == "1"
    calls, steps = [], []
    choices = []
    original = httpx.AsyncClient.send

    async def counted(self, request, *args, **kwargs):
        if request.url.path.endswith("/chat/completions"):
            calls.append(1)
            schema = json.loads(request.content).get("response_format", {}).get("json_schema", {})
            if "supported" in schema.get("schema", {}).get("properties", {}):
                choices.append(1)
        return await original(self, request, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "send", counted)
    monkeypatch.setattr(llm_models, "get_llm", lambda *a, **k: model)
    monkeypatch.setattr(fast_mode, "fast_generate_async", fast_generate_async)
    classifier = IntentClassifier(llm=model)
    monkeypatch.setattr("core.intent.classifier.get_intent_classifier", lambda: classifier)
    result = SimpleNamespace(
        plan=safe_default_plan(final_k=3),
        documents=[],
        should_generate=True,
        diagnostics={
            "state": "accept",
            "should_generate": True,
            "degraded": False,
            "document_count": 1,
            "retry_action": None,
        },
    )

    if paired:
        result.diagnostics.update(
            plan=result.plan.to_metadata(),
            filter_fingerprint="none",
            filter_kind="none",
            max_relevance=0.98,
            primary_channel_status={},
        )

    async def retrieve(*args, **kwargs):
        return result

    workflow = SimpleNamespace(aretrieve=retrieve, retrieve=lambda *a, **kw: result)
    monkeypatch.setattr("core.retrieval.workflow.get_retrieval_workflow", lambda: workflow)
    harness = AgentHarness(llm=model, config=HarnessConfig(use_memory=False))
    harness.register_defaults()
    if paired:
        harness.lifecycle.on_before_skill(lambda name, _: steps.append(name), name="count")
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
                    if line.startswith("data: "):
                        payload = json.loads(line[6:])
                        if payload.get("type") == "token" and payload.get("content", "").strip():
                            first[0] = time.perf_counter()
                            break
            await send(event)

        await app(scope, receive, timed)

    monkeypatch.setattr(client._transport, "app", measured)
    try:
        for idx in range(-1, int(os.getenv("RAG_PROBE_ROUNDS", "2")) * len(cases)):
            name, question, passage, value = cases[idx % len(cases)]
            score = sample["cases"][idx % len(cases)]["score"] if attributes else 0.98
            if attributes:
                result.diagnostics["max_relevance"] = score
            result.documents = [
                Document(
                    page_content=passage,
                    metadata={
                        "source": name,
                        "rerank_prob": score,
                        "rerank_applied": True,
                        "rerank_score": score if attributes else 4.0,
                        **({"rerank_output_space": "probability"} if attributes else {}),
                    },
                )
            ]
            variants = ("fast", "thinking")
            if paired:
                variants = _paired_order(idx, len(cases))
            for variant in variants:
                mode = "thinking" if paired else variant
                if paired:
                    monkeypatch.setenv(
                        "LOCAL_RAG_SINGLE_PASSAGE"
                        if attributes
                        else "THINKING_RETRIEVAL_EARLY_STOP_ENABLED",
                        str(variant == "on"),
                    )
                steps.clear()
                first[0], started = None, time.perf_counter()
                calls.clear()
                choices.clear()
                response = client.post(
                    "/api/chat/stream",
                    json={
                        "message": question,
                        "session_id": f"perf-{variant}-{idx}",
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
                            case=idx % len(cases),
                            calls=len(calls),
                            **(
                                dict(
                                    arm=variant,
                                    retrievals=steps.count("retrieve"),
                                    rewrites=steps.count("rewrite"),
                                    grades=steps.count("grade"),
                                )
                                if paired
                                else {}
                            ),
                            single_passage=bool(choices),
                            refused=done.get("metadata", {}).get("refused"),
                            correct=_correct(answer, name, value, done["sources"]),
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
    if attributes:
        # 关闭组保留错误样本，专门测量同一题、同一模型的旧路径。
        assert all(
            row["calls"] == 3 and row["retrievals"] == 1 and row["rewrites"] == 0 for row in rows
        )
        rows = [row for row in rows if row["arm"] == "on"]
        assert rows and all(row["single_passage"] for row in rows)
    assert all(row["correct"] for row in rows)
    for row in rows:
        if row["single_passage"] and isinstance(cases[row["case"]][-1], tuple):
            assert row["refused"] is True
