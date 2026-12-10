"""Grounded scalar relations preserve ownership, exactness and fallback."""

import asyncio
import json
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

CN = "比较甲风机和乙风机的标称风量，统一为m³/h。"
EN = "Compare the nominal flow rates of A and B, express both in m³/h."


def evidence(*texts):
    return [{"content": text, "source": f"unrelated-{i}.txt"} for i, text in enumerate(texts)]


def calculate(question, docs):
    from core.retrieval.numeric_comparison import numeric_comparison

    return numeric_comparison(question, docs)


def test_actual_unit_conditions_golden():
    cases = json.loads((Path(__file__).parents[1] / "fixtures/numeric_comparison.json").read_text())
    for case in cases:
        value = calculate(case["question"], case["evidence"])
        assert value is not None
        assert value["relation"] == case["relation"]
        assert value["unit"] == "m³/h"
        assert value["record_value_relation"] == case["record_value_relation"]
        assert [x["converted_value"] for x in value["records"]] == case["values"]
        assert [x["source_number"] for x in value["records"]] == case["sources"]
        reversed_value = calculate(case["question"], list(reversed(case["evidence"])))
        assert reversed_value["relation"] == value["relation"]
        assert [x["source_number"] for x in reversed_value["records"]] == [2, 3]
        assert reversed_value["record_value_relation"] == case["record_value_relation"].replace(
            "[证据1]", "[证据3]"
        )


def test_conversion_attribution_prompt_golden():
    from core.prompts.domain_profile import DomainProfile

    golden = json.loads(
        (Path(__file__).parents[1] / "fixtures/numeric_conversion_prompt.json").read_text()
    )
    assert DomainProfile.general().prompts["fast_numeric_comparison_rules"] == golden["rules"]


@pytest.mark.parametrize("a,b,relation", [("0", "0", "="), ("1", "3500", ">"), ("-1", "0", "<")])
def test_exact_scalars_and_source_order(a, b, relation):
    value = calculate(CN, evidence(f"乙风机标称风量为{b}m³/h。", f"甲风机标称风量为{a}m3/s。"))
    assert value["relation"] == relation
    assert Decimal(value["records"][0]["converted_value"]) == Decimal(a) * 3600
    assert [x["source_number"] for x in value["records"]] == [2, 1]


@pytest.mark.parametrize(
    "text",
    [
        "甲风机标称风量为1 m³/s，或2 m³/s。",
        "甲风机标称风量为1 m³/s，误差为±0.2 m³/s。",
        "甲风机标称风量约1 m³/s。",
        "甲风机标称风量为1至2 m³/s。",
        "甲风机标称风量不低于1 m³/s。",
        "甲风机标称风量为1 m³/s。标称风量为2 m³/s。",
        "甲风机标称风量未提供。",
        "甲风机引用丙风机的标称风量为1 m³/s。",
        "甲风机标称风量为1 L/s。",
        "甲风机标称风量为1 M³/s。",
        "甲风机标称风量为1e3 m³/s。",
    ],
)
def test_ambiguous_or_unowned_scalar_is_unknown(text):
    assert calculate(CN, evidence(text, "乙风机标称风量为5000 m³/h。")) is None


@pytest.mark.parametrize(
    "text",
    [
        "A nominal flow rate is 1 m³/s, or 2 m³/s.",
        "A nominal flow rate is 1 m³/s, tolerance ±0.2 m³/s.",
        "A nominal flow rate is approximately 1 m³/s.",
        "A nominal flow rate is 1-2 m³/s.",
        "A nominal flow rate is 1 m³/s for another entity.",
    ],
)
def test_full_text_veto_cannot_be_overridden_by_clean_record(text):
    docs = evidence("A nominal flow rate is 1 m³/s.", text, "B nominal flow rate is 5000 m³/h.")
    assert calculate(EN, docs) is None
    assert calculate(EN, docs[1:]) is None


def test_unrelated_range_does_not_veto_true_fields_or_borrow_another_entity():
    docs = evidence(
        "A nominal flow rate is 1 m³/s. B nominal flow rate is 5000 m³/h.",
        "C nominal flow rate ranges from 1 to 9 m³/s.",
    )
    assert calculate(EN, docs)["relation"] == "<"
    docs[0]["content"] = "A nominal flow rate is 1 m³/s. C nominal flow rate is 5000 m³/h."
    assert calculate(EN, docs) is None


def test_inexact_multiplication_or_division_falls_back_without_rounding():
    assert (
        calculate(
            CN,
            evidence(
                "甲风机标称风量为1.00000000000000000000000000001 m³/s。",
                "乙风机标称风量为3600 m³/h。",
            ),
        )
        is None
    )
    query = CN.replace("m³/h", "m³/s")
    assert (
        calculate(query, evidence("甲风机标称风量为1 m³/h。", "乙风机标称风量为2 m³/s。")) is None
    )
    value = calculate(query, evidence("甲风机标称风量为1800 m³/h。", "乙风机标称风量为0.5 m³/s。"))
    assert value["relation"] == "="


@pytest.mark.parametrize(
    "question",
    [
        "甲风机的标称风量是多少？",
        "不要比较甲风机和乙风机的标称风量，统一为m³/h。",
        "比较甲风机和乙风机的标称风量。",
        "比较甲风机和乙风机的标称风量，列出m³/s和m³/h。",
        "比较甲风机和乙风机的标称风量和质量，统一为m³/h。",
    ],
)
def test_nonapplicable_question_has_no_derived_relation(question):
    assert (
        calculate(question, evidence("甲风机标称风量为1 m³/s。", "乙风机标称风量为2 m³/s。"))
        is None
    )


def test_cached_prompt_keeps_exact_fallback_and_interleaved_records(monkeypatch):
    from langchain_core.documents import Document
    from langchain_core.messages import AIMessage
    from langchain_core.runnables import RunnableLambda

    import core.fast_mode as fast
    from core.prompts.domain_profile import DomainProfile

    profile = DomainProfile.general()
    monkeypatch.setattr("core.prompts.domain_profile.get_active_profile", lambda: profile)
    for flag in (
        "FAST_CITATION_PROMPT_ENABLED",
        "FAST_QUERY_REREAD_ENABLED",
        "FAST_EVIDENCE_LED_ANSWER_ENABLED",
    ):
        monkeypatch.setenv(flag, "true")
    monkeypatch.setenv("FAST_ANSWER_CONTRACT_ENABLED", "false")
    monkeypatch.setenv("FAST_LLM_NO_THINK_ENABLED", "false")
    monkeypatch.setenv("FAST_NUMERIC_COMPARISON_ENABLED", "false")
    baseline, _ = fast._get_prompt(SimpleNamespace())
    docs = [
        Document(page_content=x["content"], metadata={"source": x["source"]})
        for x in evidence("甲风机标称风量为1 m³/s。", "乙风机标称风量为5000 m³/h。")
    ]
    original = {"question": CN, "context": fast._format_context(docs)}
    assert fast._prompt_values(CN, original["context"], docs) == original
    monkeypatch.setenv("FAST_NUMERIC_COMPARISON_ENABLED", "true")
    monkeypatch.setattr(fast, "_chain", None)

    async def exercise():
        arrived, release = asyncio.Event(), asyncio.Event()

        async def capture(value):
            content = value.to_messages()[1].content
            if "3600" in content:
                arrived.set()
                await asyncio.wait_for(release.wait(), 5)
            else:
                release.set()
            return AIMessage(content=content)

        chain = fast._get_chain(RunnableLambda(capture))
        first = asyncio.create_task(
            chain.ainvoke(fast._prompt_values(CN, original["context"], docs))
        )
        await asyncio.wait_for(arrived.wait(), 5)
        other = [
            Document(page_content="甲风机标称风量为2 m³/s。"),
            Document(page_content="乙风机标称风量为5000 m³/h。"),
        ]
        second = await chain.ainvoke(fast._prompt_values(CN, fast._format_context(other), other))
        one = await asyncio.wait_for(first, 5)
        assert "7200" not in one and "7200" in second
        assert original["context"] in one

    asyncio.run(exercise())

    candidate, _ = fast._get_prompt(SimpleNamespace())
    for value in (original, {"question": "单独参数？", "context": original["context"]}):
        assert candidate.invoke(value).to_messages() == baseline.invoke(value).to_messages()

    def unavailable(*args):
        raise ValueError("unavailable")

    monkeypatch.setattr("core.retrieval.numeric_comparison.numeric_comparison", unavailable)
    values = fast._prompt_values(CN, original["context"], docs)
    assert candidate.invoke(values).to_messages() == baseline.invoke(original).to_messages()
    monkeypatch.setenv("FAST_EVIDENCE_LED_ANSWER_ENABLED", "false")
    assert fast._prompt_values(CN, original["context"], docs) == original


@pytest.mark.parametrize("suffix", [" and 2 m³/s", ", 2 m³/s", "; 2 m³/s", "\n2 m³/s", ". 2 m³/s"])
def test_unowned_numeric_continuation_cannot_be_lost(suffix):
    docs = evidence(
        "A nominal flow rates are 1 m³/s" + suffix + ".", "B nominal flow rate is 5000 m³/h."
    )
    assert calculate(EN, docs) is None
    docs.insert(0, {"content": "A nominal flow rate is 1 m³/s."})
    assert calculate(EN, docs) is None


def test_explicit_second_subject_is_not_an_ambiguous_value_list():
    docs = evidence("A nominal flow rate is 1 m³/s and B nominal flow rate is 5000 m³/h.")
    assert calculate(EN, docs)["relation"] == "<"


@pytest.mark.parametrize("unit", ["cm³/h", "m³/s²", "cubic metres per hourly", "kg/m³/h", "m³/s⁻²"])
def test_target_unit_must_match_the_complete_unit(unit):
    docs = evidence("A nominal flow rate is 1 m³/s.", "B nominal flow rate is 7200 m³/h.")
    assert calculate(EN.replace("m³/h", unit), docs) is None


@pytest.mark.parametrize(
    "a,b,expected",
    [
        ("0", "0", "甲风机: 0 m³/h [证据2] = 乙风机: 0 m³/h [证据1]"),
        ("1", "3500", "甲风机: 3600 m³/h [证据2] > 乙风机: 3500 m³/h [证据1]"),
        ("-1", "0", "甲风机: -3600 m³/h [证据2] < 乙风机: 0 m³/h [证据1]"),
    ],
)
def test_record_expression_binds_exact_value_owner_and_source(a, b, expected):
    value = calculate(CN, evidence(f"乙风机标称风量为{b}m³/h。", f"甲风机标称风量为{a}m³/s。"))
    assert value["record_value_relation"] == expected
