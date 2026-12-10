"""Permanent contracts for explicit verdicts, claim coverage and metric identity."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from agent.eval.judge import LLMJudge, _parse_bool_answer, split_claims
from agent.guardrails.grounding_guardrail import GroundingGuardrail, GroundingResult


@pytest.mark.parametrize(
    "value,expected",
    [
        (True, True),
        (False, False),
        ("true", True),
        ("false", False),
        (None, None),
        (1, None),
        (0.9, None),
        ([], None),
        ({}, None),
        ("truthful", None),
        ("unsupported", None),
    ],
)
def test_structured_verdict_types_agree_across_consumers(
    monkeypatch, value, expected, tmp_path, request
):
    judge = LLMJudge(cache_path=str(tmp_path / "types.db"))
    request.addfinalizer(judge.close)
    for field in ("supported", "relevant"):
        text = json.dumps({field: value, "answer": True, "rationale": "evidence"})
        monkeypatch.setattr(judge, "_ask", lambda _prompt: text)

        async def ask(_prompt):
            return text

        monkeypatch.setattr(judge, "_aask", ask)
        if field == "relevant":
            assert judge._is_context_relevant("question", "context") is expected
        else:
            for result in (
                judge.entail("claim", "ctx"),
                asyncio.run(judge.aentail("claim", "ctx")),
            ):
                assert (None if result is None else result.supported) is expected
                if result is not None:
                    assert result.rationale == "evidence"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("notable", None),
        ("truthful", None),
        ("unsupported", None),
        ("Yes, supported.", True),
        ("No, unsupported.", False),
        ("支持该声明", True),
        ("不支持", False),
        ('{"supported":null,"answer":true}', None),
    ],
)
def test_free_text_verdict_requires_unambiguous_token(text, expected):
    assert _parse_bool_answer(text) is expected


@pytest.mark.parametrize(
    "answer,count",
    [
        ("北京是中国的首都。", 1),
        ("Paris is in France. Berlin is in Germany.", 2),
        ("1) 检查容器日志 2) 测量响应时间 3) 重启服务进程", 3),
        ("压力为3.5 MPa。", 1),
    ],
)
@pytest.mark.parametrize("asynchronous", [False, True])
def test_general_facts_and_steps_are_actually_checked(answer, count, asynchronous):
    calls = []

    def entail(claim, _context):
        calls.append(claim)
        return SimpleNamespace(supported=False)

    async def aentail(claim, context):
        return entail(claim, context)

    guard = GroundingGuardrail(SimpleNamespace(available=True, entail=entail, aentail=aentail))
    result = (
        asyncio.run(guard.acheck(answer, ["依据"]))
        if asynchronous
        else guard.check(answer, ["依据"])
    )
    assert len(calls) == count
    assert result.total == result.judged == count
    assert result.faithfulness == 0.0
    assert not result.degraded
    if "3.5" in answer:
        assert "3.5" in calls[0]


@pytest.mark.parametrize("asynchronous", [False, True])
def test_zero_claims_have_unknown_receipt(asynchronous):
    guard = GroundingGuardrail(SimpleNamespace(available=True))
    result = (
        asyncio.run(guard.acheck("谢谢。", ["依据"]))
        if asynchronous
        else guard.check("谢谢。", ["依据"])
    )
    assert result.to_dict() == {
        "faithfulness": None,
        "supported": 0,
        "total": 0,
        "unsupported_claims": [],
        "degraded": True,
        "reason": "no_verifiable_claims",
        "judged": 0,
        "unknown": 0,
        "coverage": None,
    }
    assert GroundingResult(1.0).faithfulness is None


@pytest.mark.parametrize("contexts,available", [([], True), (["依据"], False)])
def test_unavailable_keeps_general_claim_population(contexts, available):
    result = GroundingGuardrail(SimpleNamespace(available=available)).check(
        "北京是中国的首都。", contexts
    )
    assert result.total == result.unknown == 1
    assert result.judged == 0 and result.faithfulness is None


def test_claim_bounds_keep_unchecked_population_visible():
    calls = []

    def entail(claim, _context):
        calls.append(claim)
        return SimpleNamespace(supported=True)

    guard = GroundingGuardrail(SimpleNamespace(available=True, entail=entail))
    result = guard.check("。".join(f"事实项目{i}属于本系统" for i in range(20)), ["依据"])
    assert len(calls) == result.judged == 16
    assert result.total == 20 and result.unknown == 4 and result.coverage == 0.8
    assert result.degraded


def test_async_claim_work_has_bounded_active_calls():
    async def run():
        entered = asyncio.Event()
        release = asyncio.Event()
        active = peak = calls = 0

        async def entail(_claim, _context):
            nonlocal active, peak, calls
            active += 1
            calls += 1
            peak = max(peak, active)
            if active == 2:
                entered.set()
            try:
                await release.wait()
                return SimpleNamespace(supported=True)
            finally:
                active -= 1

        guard = GroundingGuardrail(SimpleNamespace(available=True, aentail=entail))
        task = asyncio.create_task(
            guard.acheck("。".join(f"事实项目{i}属于本系统" for i in range(20)), ["依据"])
        )
        try:
            await asyncio.wait_for(entered.wait(), 2)
            assert peak == 2
        finally:
            release.set()
            result = await asyncio.wait_for(task, 2)
        assert calls == result.judged == 16
        assert peak == 2 and result.unknown == 4 and result.degraded

    asyncio.run(run())


@pytest.mark.parametrize(
    "flags,expected",
    [
        ([True] * 4, 1.0),
        ([False, True, True], (0.5 + 2 / 3) / 2),
        ([False, False], 0.0),
        ([True, None], None),
        ([False, None], None),
    ],
)
def test_judge_context_precision_is_average_precision(monkeypatch, flags, expected):
    judge = LLMJudge.__new__(LLMJudge)
    results = iter(flags)
    monkeypatch.setattr(judge, "_is_context_relevant", lambda *_: next(results))
    value, _reason = judge.context_precision("question", [str(i) for i in range(len(flags))])
    assert value == pytest.approx(expected) if expected is not None else value is None


def test_hallucination_does_not_exempt_general_facts(monkeypatch):
    judge = LLMJudge.__new__(LLMJudge)
    monkeypatch.setattr(judge, "_entail", lambda *_: SimpleNamespace(supported=False))
    assert judge.hallucination_score("北京是中国的首都。", ["无关材料"])[0] == 1.0
    assert judge.hallucination_score("谢谢。", ["无关材料"])[0] is None
    assert split_claims("压力为3.5 MPa。") == ["压力为3.5 MPa"]


def test_historical_semantics_are_not_silently_upgraded(tmp_path, monkeypatch):
    from agent.eval import history
    from agent.eval.types import EvalRunSummary

    current = EvalRunSummary(
        dataset="fixture",
        total_cases=1,
        passed=1,
        average_score=1.0,
        case_ids=["a"],
        metric_coverage={"average_score": ["a"]},
        judge_requested=False,
    )
    legacy = current.to_dict()
    legacy.pop("metric_semantics_version", None)
    path = tmp_path / "history.jsonl"
    path.write_text(json.dumps(legacy) + "\n" + json.dumps(current.to_dict()) + "\n")
    monkeypatch.setattr(history, "HISTORY_PATH", path)
    old, new = history.load_history()
    assert old.metric_semantics_version == 1 and new.metric_semantics_version == 3
    previous = EvalRunSummary.from_dict({**current.to_dict(), "metric_semantics_version": 2})
    assert history.compare_runs(previous, previous).passed
    assert not history.compare_runs(previous, new).passed
    assert not history.compare_runs(old, new).passed
    assert history.compare_runs(new, new).passed
    assert EvalRunSummary.from_dict(legacy).metric_semantics_version == 1


@pytest.mark.parametrize("version", [None, True, 0, 4, "2"])
def test_invalid_semantic_versions_are_not_comparable(version):
    from agent.eval.history import compare_runs
    from agent.eval.types import EvalRunSummary

    run = EvalRunSummary(
        dataset="fixture",
        total_cases=1,
        passed=1,
        average_score=1.0,
        case_ids=["a"],
        metric_coverage={"average_score": ["a"]},
        judge_requested=False,
    )
    run.metric_semantics_version = version
    assert not compare_runs(run, run).passed


@pytest.mark.parametrize(
    "text",
    [
        " ",
        "True or false, depending on missing context.",
        "Yes and no; the evidence is insufficient.",
        '{"answer": true}',
    ],
)
def test_ambiguous_or_wrong_field_verdicts_remain_unknown(text):
    assert _parse_bool_answer(text, field="supported") is None


def test_short_steps_and_sentence_final_values_are_preserved():
    assert split_claims("The retention period is 90.") == ["The retention period is 90"]
    assert split_claims("服务运行正常。\n1. 停机。\n2. 断电。") == ["服务运行正常", "停机", "断电"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_claims": 0},
        {"max_claims": 17},
        {"max_claims": True},
        {"max_concurrency": 0},
        {"max_concurrency": 3},
    ],
)
def test_invalid_verification_bounds_are_rejected(kwargs):
    with pytest.raises(ValueError):
        GroundingGuardrail(**kwargs)


@pytest.mark.parametrize(
    "text",
    [
        "Yes, and no; the evidence is insufficient.",
        "True, or false depending on missing context.",
        "是，或者不是，证据不足。",
        "支持，但也不支持该声明。",
        "Yes, I cannot determine from the evidence.",
    ],
)
def test_contradictory_or_uncertain_explanations_are_unknown(text):
    assert _parse_bool_answer(text) is None


@pytest.mark.parametrize("score,action", [(None, "sanitize"), (0.0, "escalate")])
def test_safety_text_composes_with_grounding_and_pii(score, action):
    from agent.guardrails.output_guardrails import OutputGuardrail

    receipt = {
        "raw_score": score,
        "total": 1,
        "judged": int(score is not None),
        "unknown": int(score is None),
        "coverage": 0.0 if score is None else 1.0,
        "degraded": score is None,
    }
    result = OutputGuardrail().validate(
        "联系工程师电话13812345678。",
        sources=["doc"],
        contexts=["evidence"],
        grounding_assessment=receipt,
    )
    assert result.action.value == action
    assert "仅供参考" in result.sanitized_content
    assert "13812345678" not in result.sanitized_content
    if score is None:
        assert "尚未完成依据核验" in result.sanitized_content


@pytest.mark.parametrize("text", ["", "   ", "\n\t", None])
def test_empty_entailment_remains_unmeasured(text):
    assert LLMJudge._entail_verdict(text) is None
