"""Keep record headings, requested properties and explicit absences distinct."""

import json
from pathlib import Path

import pytest
from langchain_core.documents import Document

from core.retrieval.comparison import comparison_witness
from core.retrieval.comparison_plan import build_comparison_plan, render_comparison_plan
from core.retrieval.planner import QueryType, RetrievalPlanner

MULTI = (
    "Compare the recorded airflow rates and power consumption of the Alder blower and "
    "the Birch blower, expressing airflow in cubic metres per hour, and say which has "
    "the larger value for each property."
)


def test_actual_heading_records_deliver_complete_comparison():
    cases = json.loads(
        (Path(__file__).parents[1] / "fixtures/comparison_evidence_boundaries.json").read_text()
    )
    for case in cases:
        plan = build_comparison_plan(case["question"], case["evidence"])
        assert plan is not None
        answer = render_comparison_plan(plan)
        assert case["relation"] in answer
        for fragment in case["required"]:
            assert fragment in answer
        assert "[证据1]" in answer and "[证据2]" in answer


def test_output_instructions_are_not_retrieval_facets(monkeypatch):
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "true")
    plan = RetrievalPlanner().plan(MULTI, final_k=3)
    assert plan.query_type is QueryType.COMPARISON
    assert plan.facet_anchors == ("Alder blower", "Birch blower")
    assert plan.facets == tuple(
        f"{entity} recorded airflow rates and power consumption" for entity in plan.facet_anchors
    )
    assert (plan.candidate_k, plan.rerank_k, plan.final_k, plan.retry_budget) == (12, 8, 3, 1)


@pytest.mark.parametrize(
    "text,expected",
    [
        ("The recorded airflow rate is 0.4 m³/s. Power consumption is 190 W.", True),
        ("Power consumption is 190 W. The recorded airflow rate is 0.4 m³/s.", True),
        ("The recorded airflow rate is 0.4 m³/s.", False),
        ("The recorded airflow rate is 0.4 m³/s. Birch blower power consumption is 190 W.", False),
        ("The recorded airflow rate is 0.4 m³/s. Cedar blower power consumption is 190 W.", False),
    ],
)
def test_all_properties_belong_to_same_subject(text, expected):
    assert (
        comparison_witness(
            "Alder blower specification. " + text,
            "Alder blower",
            "recorded airflow rates and power consumption",
            ("Alder blower", "Birch blower"),
        )
        is expected
    )


@pytest.mark.parametrize(
    "middle,attribute,expected",
    [
        (
            "The static pressure setting is 45 Pa. The supply voltage is 24 V.",
            "recorded airflow rates",
            True,
        ),
        ("The supply voltage is 24 V.", "nominal airflow rates", False),
        ("The supply voltage is 24 V.", "rated airflow rates", False),
        ("The supply voltage references a Cedar fan.", "recorded airflow rates", False),
        ("Cedar fan operates at 24 V.", "recorded airflow rates", False),
        ("Birch fan operates at 24 V.", "recorded airflow rates", False),
    ],
)
def test_explicit_missing_record_is_information_not_zero(middle, attribute, expected):
    from core.retrieval.coverage import mark_facet

    text = f"Alder fan operating record. {middle} No airflow rate is specified in this record."
    for score in (0.9, None):
        marked = mark_facet(
            Document(page_content=text, metadata={"rerank_probability": score}),
            "left",
            attribute,
            anchor="Alder fan",
            attribute=attribute,
            peers=("Alder fan", "Birch fan"),
        )
        receipt = marked.metadata["facet_support"][0]
        assert receipt["score"] == (score if expected else None)
        assert receipt["content"] == (text if expected else "")


def test_spanish_output_hint_and_evidence_language_golden():
    from core.prompts.answer_language import answer_language_hint
    from core.prompts.domain_profile import DomainProfile

    assert answer_language_hint("Compare the flow rates. Answer in Spanish.") == "西班牙语"
    assert answer_language_hint("比较风量。请用西班牙语回答。") == "西班牙语"
    assert answer_language_hint("Answer in Spanish. Reply in Chinese.") is None
    golden = json.loads(
        (Path(__file__).parents[1] / "fixtures/fast_evidence_led_prompt.json").read_text()
    )
    rules = DomainProfile.general().prompts["fast_evidence_led_rules"]
    assert "依据部分也须使用该语言复述" in rules
    assert rules == golden["rules"]


def test_chinese_attribute_name_is_not_split_on_a_character():
    assert not comparison_witness(
        "甲设备规格。饱和压力为9 MPa。温度为30摄氏度。",
        "甲设备",
        "饱和温度",
        ("甲设备", "乙设备"),
    )
