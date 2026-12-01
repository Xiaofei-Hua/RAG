"""Complete comparison plans control delivered facts without a model."""

import asyncio
import json
from pathlib import Path

import pytest
from langchain_core.documents import Document

CASES = json.loads((Path(__file__).parents[1] / "fixtures/comparison_plan.json").read_text())
QUERY = "比较甲风机和乙风机的标称风量，统一为m³/h。"


def docs(a="1", b="5000"):
    return [
        Document(page_content=f"乙风机标称风量为{b} m³/h。", metadata={"source": "b.txt"}),
        Document(page_content=f"甲风机标称风量为{a} m³/s。", metadata={"source": "a.txt"}),
    ]


def build(question=QUERY, texts=None):
    from core.retrieval.comparison_plan import build_comparison_plan

    return build_comparison_plan(
        question,
        texts or [{"content": d.page_content} for d in docs()],
    )


def test_complete_delivery_golden_and_source_order():
    from core.retrieval.comparison_plan import render_comparison_plan

    for case in CASES:
        plan = build(case["question"], case["evidence"])
        assert plan is not None
        assert render_comparison_plan(plan) == case["answer"]
        assert [r.evidence_text for r in plan.records] == [
            case["evidence"][i - 1]["content"] for i in case["sources"]
        ]
        reversed_plan = build(case["question"], list(reversed(case["evidence"])))
        assert render_comparison_plan(reversed_plan) == case["answer"].replace("[证据1]", "[证据3]")


@pytest.mark.parametrize("a,b,relation", [("0", "0", "="), ("-1", "0", "<"), ("2", "100", ">")])
def test_exact_zero_negative_equal_and_reverse_conversion(a, b, relation):
    from core.retrieval.comparison_plan import render_comparison_plan

    plan = build(texts=[{"content": d.page_content} for d in docs(a, b)])
    assert plan.relation == relation
    assert f" {relation} " in render_comparison_plan(plan)
    reverse = build(
        QUERY.replace("m³/h", "m³/s"),
        [{"content": "甲风机标称风量为1800 m³/h。"}, {"content": "乙风机标称风量为0.5 m³/s。"}],
    )
    assert reverse.relation == "="
    assert (
        build(
            QUERY.replace("m³/h", "m³/s"),
            [{"content": "甲风机标称风量为1 m³/h。"}, {"content": "乙风机标称风量为2 m³/s。"}],
        )
        is None
    )


@pytest.mark.parametrize(
    "question",
    [
        QUERY + "请说明保修。",
        QUERY.replace("标称风量", "标称风量和功率"),
        "不要" + QUERY,
        QUERY + "请用英文回答。",
        QUERY.replace("m³/h", "L/s"),
    ],
)
def test_whole_question_must_be_covered(question):
    assert build(question) is None


def test_calculation_routes_only_complete_conversion_without_broad_typed_planning(monkeypatch):
    from core.retrieval.planner import RetrievalPlanner

    planner = RetrievalPlanner()
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "false")
    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "false")
    inputs = [
        QUERY,
        QUERY + "请比较保修期限。",
        "Compare the storage capacities of Alba and Acorn, giving both values.",
        "按附录B比较甲风机和乙风机的标称风量，统一为m³/h。",
        "比较甲风机和乙风机的标称风量。",
        "将单位统一为m³/s，比较甲风机和乙风机的标称风量，统一为m³/h。",
    ]
    before = [planner.plan(query) for query in inputs]
    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "true")
    after = [planner.plan(query) for query in inputs]
    assert after[0].facet_anchors == ("甲风机", "乙风机")
    assert after[0].facet_attribute == "标称风量"
    assert after[1:] == before[1:]


def test_calculation_only_route_preserves_custom_profile_plan(monkeypatch):
    from dataclasses import replace

    from core.prompts.domain_profile import DomainProfile
    from core.retrieval.planner import RetrievalPlanner

    profile = replace(DomainProfile.general(), section_template="专用结果表")
    monkeypatch.setattr("core.prompts.domain_profile.get_active_profile", lambda: profile)
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "false")
    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "false")
    ordinary = RetrievalPlanner().plan(QUERY)
    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "true")
    assert RetrievalPlanner().plan(QUERY) == ordinary


@pytest.mark.parametrize("flag", ["1", "on", "true "])
def test_disabled_calculator_value_preserves_planner(monkeypatch, flag):
    from core.retrieval.planner import RetrievalPlanner

    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "false")
    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "false")
    ordinary = RetrievalPlanner().plan(QUERY)
    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", flag)
    assert RetrievalPlanner().plan(QUERY) == ordinary


@pytest.mark.parametrize(
    "tail",
    ["仅适用于版本V2。", "测试温度为25摄氏度。", "标称风量约为另一个数值。", "本记录不适用。"],
)
def test_entire_relevant_record_must_be_consumed(tail):
    evidence = [{"content": d.page_content} for d in docs()]
    evidence[1]["content"] += tail
    assert build(texts=evidence) is None


def test_duplicate_multi_owner_and_missing_values_are_unknown():
    evidence = [{"content": d.page_content} for d in docs()]
    assert build(texts=evidence + evidence[:1]) is None
    assert build(texts=[{"content": "".join(x["content"] for x in evidence)}]) is None
    assert build(texts=[evidence[0]]) is None


def test_same_pressure_is_bound_and_missing_is_not_equal():
    from core.retrieval.comparison_plan import render_comparison_plan

    case = CASES[1]
    evidence = [dict(d) for d in case["evidence"][:2]]
    for item in evidence:
        item["content"] = item["content"].split(" This record")[0].replace("100 Pa", "0 Pa")
    answer = render_comparison_plan(build(case["question"], evidence))
    assert "recorded static pressure of 0 Pa" in answer
    assert "overall performance" in answer
    evidence[0]["content"] = evidence[0]["content"].replace(" at a static pressure of 0 Pa", "")
    assert build(case["question"], evidence) is None
    evidence[0]["content"] += " This record contains no airflow measurement at 0 Pa."
    assert build(case["question"], evidence) is None


def test_loaded_general_and_custom_profile(monkeypatch):
    import core.fast_mode as fast
    from core.prompts.domain_profile import load_domain_profile

    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "true")
    profile = load_domain_profile("general")
    monkeypatch.setattr("core.prompts.domain_profile.get_active_profile", lambda: profile)
    raw = docs()
    _, kept, _ = fast._prepare_documents(raw)
    assert fast._planned_result(QUERY, raw, kept, None, 0) is not None
    profile.prompts["generate_human"] += "\n请额外解释原因。"
    assert fast._planned_result(QUERY, raw, kept, None, 0) is None


def test_preparation_cannot_hide_condition_tail(monkeypatch):
    import core.fast_mode as fast

    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "true")
    raw = docs()
    raw[1].page_content = raw[1].page_content.ljust(4000) + "仅适用于版本V2。"
    _, kept, _ = fast._prepare_documents(raw)
    assert len(kept) == 2
    assert "版本V2" not in kept[1].page_content
    assert fast._planned_result(QUERY, raw, kept, None, 0) is None
    raw = docs()
    assert fast._planned_result(QUERY, raw, raw[:1], None, 0) is None
    assert fast._planned_result(QUERY, raw, list(reversed(raw)), None, 0) is None


def test_failed_plan_and_default_off_preserve_unknown(monkeypatch):
    import core.fast_mode as fast

    raw = docs()
    monkeypatch.delenv("FAST_COMPARISON_PLAN_ENABLED", raising=False)
    assert fast._planned_result(QUERY, raw, raw, None, 0) is None
    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "true")

    def broken(*args):
        raise ValueError("unavailable")

    monkeypatch.setattr("core.retrieval.comparison_plan.build_comparison_plan", broken)
    assert fast._planned_result(QUERY, raw, raw, None, 0) is None


def test_deadline_and_failed_check_do_not_publish_draft(monkeypatch):
    import core.fast_mode as fast
    from agent.guardrails.manager import GuardrailManager
    from core import request_budget as work

    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "true")
    raw = docs()

    def expired():
        raise work.BudgetExceeded("deadline")

    monkeypatch.setattr(work, "check_active", expired)
    assert fast._planned_result(QUERY, raw, raw, None, 0).answer == work.SAFE_BUDGET_MESSAGE
    monkeypatch.setattr(work, "check_active", lambda: None)

    def failed(*args, **kwargs):
        raise ValueError("check unavailable")

    monkeypatch.setattr(GuardrailManager, "finalize_output", failed)
    result = fast._planned_result(QUERY, raw, raw, None, 0)
    assert result.answer == GuardrailManager.unavailable_output().sanitized_content
    assert result.answer_validation["degraded"] is True


def test_plan_keeps_pii_checks_and_cancellation(monkeypatch):
    import core.fast_mode as fast

    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "true")
    raw = docs()
    raw[1].page_content = raw[1].page_content.replace("甲", "甲13800138000")
    result = fast._planned_result(QUERY.replace("甲", "甲13800138000"), raw, raw, None, 0)
    assert "13800138000" not in result.answer
    assert result.answer_validation["grounding"]["raw_score"] is None

    def cancelled(*args):
        raise asyncio.CancelledError

    monkeypatch.setattr("core.retrieval.comparison_plan.build_comparison_plan", cancelled)
    with pytest.raises(asyncio.CancelledError):
        fast._planned_result(QUERY, raw, raw, None, 0)


def test_interleaved_requests_keep_their_own_plan(monkeypatch):
    import core.fast_mode as fast

    monkeypatch.setenv("FAST_COMPARISON_PLAN_ENABLED", "true")

    async def exercise():
        arrived, release = asyncio.Event(), asyncio.Event()

        async def retrieve(question, *args):
            if "甲" in question:
                arrived.set()
                await asyncio.wait_for(release.wait(), 5)
                return docs(), None
            release.set()
            other = docs("2")
            for record in other:
                record.page_content = record.page_content.replace("甲", "丙")
            return other, None

        monkeypatch.setattr(fast, "_retrieve_async", retrieve)

        def no_model():
            pytest.fail("complete plans must not acquire the model")

        monkeypatch.setattr("models.llm_models.get_llm", no_model)
        first = asyncio.create_task(fast.fast_generate_async(QUERY))
        await asyncio.wait_for(arrived.wait(), 5)
        second = await fast.fast_generate_async(QUERY.replace("甲", "丙"))
        one = await asyncio.wait_for(first, 5)
        assert "3600" in one.answer and "7200" not in one.answer
        assert "7200" in second.answer and "3600" not in second.answer
        assert one.request_cost["model_operations"] == second.request_cost["model_operations"] == 0

    asyncio.run(exercise())
