"""Exercise the real rewritten turn shape and the full bounded output contract."""

import asyncio
import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent.skills.base import SkillContext
from agent.skills.generate.skill import GenerateSkill
from core.local_rag_generation import GroundedAnswer, build_generation_request, complete_draft

CASE = json.loads((Path(__file__).parents[1] / "fixtures/rewrite_attribute.json").read_text())


def context(field="最长续租期限", count=2):
    question = CASE["question"].replace("最长续租期限", field)
    messages = []
    for i in range(count + 1):
        query = question if not i else CASE["query"].replace("最长续租期限", field)
        call = {"name": "rag_retrieve", "id": str(i), "args": {"query": query}}
        messages.extend(
            [
                HumanMessage(content=question),
                AIMessage(content="", tool_calls=[call]),
                ToolMessage(content=CASE["text"], tool_call_id=str(i)),
            ]
        )
    meta = {"rerank_score": CASE["scores"][count], "rerank_applied": True}
    item = {
        "content": CASE["text"],
        "source": CASE["source"],
        "metadata": meta,
        "title": "",
        "degraded": False,
        "score": 0.91,
    }
    return SkillContext(
        messages=messages,
        rewrite_count=count,
        max_rewrites=2,
        shared_state={
            "correction_original_question": question,
            "retrieval_evidence": [item],
            "retrieval_diagnostics": dict(
                state="accept", should_generate=True, degraded=False, document_count=1
            ),
        },
    )


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "true")
    monkeypatch.setenv("LOCAL_RAG_SINGLE_PASSAGE", "true")
    monkeypatch.setenv("THINKING_RETRIEVAL_EARLY_STOP_ENABLED", "false")


def draft(conclusion="不同义"):
    return dict(
        basis=[dict(text=CASE["fact"], source_ids=[1])],
        conditions=[],
        conclusion=dict(text=conclusion, source_ids=[1]),
    )


def request(ctx, model):
    step = GenerateSkill(llm=model)._generate_steps(ctx, streaming=False)
    route, payload = next(step)
    step.close()
    assert route == "bounded"
    return payload


def test_first_turn_field_request_still_accepts_fields(bounded_local_model):
    model, calls, out = bounded_local_model
    out["text"] = '{"supported":true}'
    chain = build_generation_request(model, [CASE["source"]], single=True, fields=True)
    chain.invoke(
        dict(question=CASE["question"], context=CASE["text"], requested="甲", recorded="乙")
    )
    (call,) = calls
    assert call["response_format"]["json_schema"]["schema"]["required"] == ["supported"]


@pytest.mark.parametrize("async_call", [False, True])
@pytest.mark.parametrize("field", ["最长续租期限", "租赁期限"])
def test_rewritten_answer(bounded_local_model, field, async_call):
    model, calls, out = bounded_local_model
    missing = field == "最长续租期限"
    out["text"] = json.dumps(draft("不同义" if missing else "同义"))
    chain, values = request(context(field), model)
    assert values["rewrite_count"] == 2
    result = asyncio.run(chain.ainvoke(values)) if async_call else chain.invoke(values)
    body, flags = complete_draft(result, values)
    assert body == CASE["missing" if missing else "supported"]
    assert bool(flags.get("refused")) is missing
    if missing:
        assert flags["confidence"] is None and flags["reason"] == "unsupported_passage"
    (call,) = calls
    assert call["temperature"] == 0
    schema = call["response_format"]["json_schema"]["schema"]
    assert schema["required"] == ["basis", "conditions", "conclusion"]
    assert call["max_tokens"] == 256
    example = call["messages"][0]["content"].splitlines()[-1]
    assert GroundedAnswer.model_validate_json(example).model_dump_json() == example
    basis = schema["properties"]["basis"]
    assert basis["maxItems"] == 1
    assert basis["items"]["properties"]["text"]["enum"] == [CASE["fact"]]
    assert (
        field in call["messages"][1]["content"] and CASE["text"] in call["messages"][1]["content"]
    )


@pytest.mark.parametrize("change", ["basis", "condition", "source", "claim", "finish", "extra"])
def test_invalid_rewritten_draft_is_unavailable(bounded_local_model, change):
    model, calls, out = bounded_local_model
    value = draft()
    if change == "basis":
        value["basis"][0]["text"] = "设备的最长续租期限为6周。"
    if change == "condition":
        value["conditions"] = [{"text": "归还手续会限制续租。", "source_ids": [1]}]
    if change == "source":
        value["basis"][0]["source_ids"] = [1, 1]
    if change == "claim":
        value["conclusion"]["text"] = "设备的最长续租期限是6周。"
    if change == "finish":
        out["finish"] = None
    if change == "extra":
        value["basis"] *= 2
    out["text"] = json.dumps(value)
    chain, values = request(context(), model)
    with pytest.raises(ValueError):
        chain.invoke(values)
    assert len(calls) == 1


@pytest.mark.parametrize(
    "change",
    [
        "history",
        "mixed",
        "broken",
        "action",
        "unknown",
        "transform",
        "unit",
        "changed",
        "rollback",
        "failed",
        "scope",
        "supplement",
    ],
)
def test_rewrite_bypass(change, bounded_local_model, monkeypatch):
    model, _, _ = bounded_local_model
    ctx = context()
    first = ctx.messages[1].tool_calls[0]
    if change == "history":
        ctx.messages.insert(0, HumanMessage(content="之前的问题"))
    if change == "mixed":
        ctx.messages[1].tool_calls.append(dict(name="calculator", args={}, id="x"))
    if change == "broken":
        ctx.messages[2].tool_call_id = "another"
    if change == "failed":
        ctx.messages[2].status = "error"
    if change == "action":
        ctx.shared_state["relevant_memories"] = ["other"]
    if change == "transform":
        first["args"]["transform"] = "hyde"
    if change == "unit":
        ctx.messages[3].content = "需要换算到天"
    if change == "scope":
        first["args"]["filter_expr"] = "other"
    if change == "unknown":
        ctx.shared_state["retrieval_evidence"][0]["metadata"]["rerank_score"] = None
    if change == "changed":
        first["args"]["query"] = "另一个问题"
    if change == "rollback":
        monkeypatch.setenv("LOCAL_RAG_SINGLE_PASSAGE", "false")
    if change == "supplement":
        ctx.shared_state["retrieval_evidence"][0]["content"] += "最长续租期限为2周。"
    _, values = request(ctx, model)
    assert not values.get("attribute_pair")


@pytest.mark.parametrize("synchronous", [True, False])
@pytest.mark.parametrize(
    "case",
    [
        "unique",
        "disabled",
        "unknown",
        "missing",
        "new_grade",
        "lower_grade",
        "ambiguous",
        "no_title",
        "changed",
        "older",
        "failed",
    ],
)
def test_only_complete_named_repeat_stops(monkeypatch, bounded_local_model, synchronous, case):
    from unittest.mock import AsyncMock, Mock

    from agent.skills.base import SkillResult
    from agent.skills.grade.skill import GradeSkill
    from agent.skills.retrieve.progress import record_progress
    from core.retrieval.planner import safe_default_plan
    from core.retrieval.scoring import rerank_probability

    monkeypatch.setenv("THINKING_RETRIEVAL_EARLY_STOP_ENABLED", "true")
    ctx = context(count=1)
    item = ctx.shared_state["retrieval_evidence"][0]
    item["metadata"].update(document_id="a", ingestion_generation="v", chunk_id="c", file_hash="h")
    item["score"] = rerank_probability(item["metadata"])
    prev = {**item, "metadata": {**item["metadata"], "rerank_score": CASE["scores"][0]}}
    prev["score"] = rerank_probability(prev["metadata"])
    info = ctx.shared_state["retrieval_diagnostics"]
    info.update(
        filter_kind="none",
        filter_fingerprint="none",
        max_relevance=item["score"],
        plan=safe_default_plan(4).to_metadata(),
    )
    old = {
        **info,
        "max_relevance": prev["score"],
        "thinking_progress": {"round": 0, "stalled": False},
    }
    ctx.shared_state["thinking_rewrite_round"] = 1
    if case == "new_grade":
        item["metadata"]["grade_score"] = 0.98
    if case == "lower_grade":
        prev["metadata"]["grade_score"] = 0.90
        item["metadata"]["grade_score"] = 0.80
    if case == "changed":
        prev["content"] = "资料有变化"
    if case == "older":
        old["filter_fingerprint"] = "old"
    if case == "failed":
        ctx.shared_state["thinking_rewrite_round"] = None
    if case == "disabled":
        monkeypatch.setenv("LOCAL_RAG_SINGLE_PASSAGE", "false")
    if case == "no_title":
        item["source"] = prev["source"] = "另一文件.txt"
    result = SkillResult(state_updates={"shared_state": ctx.shared_state})
    record_progress(ctx, old, [prev], [result], result)
    lookup = Mock(return_value=case != "ambiguous")
    if case == "missing":
        lookup.side_effect = OSError
    monkeypatch.setattr(
        "documents.document_registry.DocumentRegistry.covers_published_file", lookup
    )
    grade = GradeSkill(llm=bounded_local_model[0])
    value = None if case == "unknown" else False
    grade._grade = Mock(return_value=value)
    grade._agrade = AsyncMock(return_value=value)
    answer = grade.execute(ctx) if synchronous else asyncio.run(grade.aexecute(ctx))
    assert answer.next_action == ("generate" if case == "unique" else "rewrite")
    assert not answer.state_updates and not answer.messages
    assert answer.metadata["is_relevant"] is value
    assert lookup.call_count == int(case in {"unique", "missing", "ambiguous"})
