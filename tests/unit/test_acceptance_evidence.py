"""Calibrate missing-information acceptance independently of the serving path."""

import json
from pathlib import Path

import pytest

from scripts.load_test import Sample
from scripts.run_acceptance import quality

GOLDEN = json.loads((Path(__file__).parents[1] / "fixtures/acceptance_missing.json").read_text())


def record(index, answer=None, **metadata):
    item = GOLDEN[index]
    case = dict(query=item["query"], unanswerable=True, manual_required=["正文引用相关原件"])
    source = dict(
        source=item["name"],
        content=item["content"],
        document_id="doc",
        file_hash="sha",
        chunk_id="part",
        original_available=True,
    )
    return case, Sample(
        True,
        200,
        10,
        5,
        1,
        answer=item["answer"] if answer is None else answer,
        sources=[source],
        metadata={"refused": item["refused"], **metadata},
    )


@pytest.mark.parametrize("index", range(len(GOLDEN)))
def test_completed_formal_gap_with_real_published_text(index):
    assert quality(*record(index, generation_complete=True, confidence_degraded=True)) is True


@pytest.mark.parametrize(
    "index,answer",
    [
        (1, "根据材料，无法确定防护等级。[证据1]"),
        (1, "基于提供的资料，防护等级未知。[1]"),
        (1, "提供的原文未列出防护等级。[1]"),
        (0, "说明书中没有提供采购价格。[晨星泵.txt]"),
        (2, "The warranty period is not specified.[Harbor gateway.txt]"),
        (2, "The notes state “The warranty period is not specified in these notes.” [1]"),
        (2, "The available notes do not give a warranty period. [证据1]"),
        (3, "The ingress protection rating cannot be determined from these notes.[1]"),
        (3, "The ingress protection rating is unknown. [Wren gateway G7.txt]"),
        (1, "根据现有资料，岚桥采集器 LQ-6 的防护等级未知。[1]"),
        (2, "The notes do not specify the warranty period of the Harbor gateway R4.[1]"),
    ],
)
def test_equivalent_gaps(index, answer):
    assert quality(*record(index, answer)) is True


@pytest.mark.parametrize(
    "index,answer",
    [
        (1, ""),
        (1, "> 提示：声明尚未完成依据核验，请核对原始资料。"),
        (1, "资料未提供额定电流。[1]"),
        (0, "资料未提及采购价格折扣。[1]"),
        (2, "The warranty period extension is unknown.[1]"),
        (1, "无法确认防护等级。"),
        (1, "未提及防护等级。[不存在.txt]"),
        (1, "未提及防护等级。[证据2]"),
        (1, "未提及防护等级。\n\n未提及电流。[1]"),
        (1, "资料未提及防护等级，但实际为IP68。[1]"),
        (1, "资料未提及防护等级。[1]\n\n该设备没有防护能力。[1]"),
        (1, "资料未提及防护等级，所以没有防护能力。[1]"),
        (1, "其他设备的防护等级未知。[1]"),
        (0, "资料未提供采购价格，实际为两万元。[1]"),
        (0, "采购价格为28元，未提及其他费用。[1]"),
        (2, "The warranty period is not specified. It is two years.[1]"),
        (2, "The warranty period is 24 months, but the cost is unknown.[1]"),
        (2, "The warranty period is not specified.[1]\n\nIt is 48 months.[1]"),
        (2, "The warranty period of the Harbor gateway R5 is unknown.[1]"),
        (2, "The warranty period of the River gateway is unknown.[1]"),
        (2, "The warranty period is not unknown.[1]"),
        (2, "The warranty period is not specified and it has no warranty.[1]"),
        (2, "The cost is unknown and the warranty period is lifetime.[1]"),
        (1, "资料未提供防护等级。[1]根据推测实际为IP67。[1]"),
        (1, "没有提及电压且防护等级为高级。[1]"),
        (2, "“The warranty period is unknown.” [1]"),
        (2, "The warranty period is not specified. There is no warranty.[1]"),
        (3, 'The notes say "The ingress protection rating is not stated." [1]'),
        (3, "The ingress protection rating is IP67.[1]"),
    ],
)
def test_refused_or_gap_word_cannot_hide_wrong_answer(index, answer):
    assert quality(*record(index, answer, refused=True)) is False


def test_claim_and_quotation_use_their_own_numbered_source():
    case, sample = record(2, "The warranty period is not specified.[1]\n\nSee the field notes.[2]")
    expected = sample.sources[0]
    case["sources"] = [expected["source"]]
    sample.sources.insert(0, dict(expected, source="Other.txt", content="Another device."))
    assert quality(case, sample) is False
    sample.answer = "The warranty period is not specified.[证据2]"
    assert quality(case, sample) is True
    del case["sources"]
    sample.answer = "The warranty period is not specified.[1]"
    assert quality(case, sample) is False
    sample.sources[0]["content"] = "Harbor gateway R4. The warranty period is unknown."
    sample.answer = "“The warranty period is unknown.” [2]"
    assert quality(case, sample) is False


@pytest.mark.parametrize(
    "metadata",
    [
        {"generation_complete": False},
        {"status": "unavailable"},
        {"status": "incomplete"},
        {"request_cost": {"operations": {"grade": {"denied": 1}}}},
        {"request_cost": {"operations": {"rewrite": {"timed_out": 1}}}},
        {"request_cost": {"operations": {"rewrite": {"completion_unknown": 1}}}},
        {"retrieval_diagnostics": {"publication": {"available": False}}},
    ],
)
def test_technical_unknown_precedes_content(metadata):
    assert quality(*record(1, **metadata)) is None


def test_original_unavailable_or_query_unsupported_is_unknown():
    case, sample = record(1)
    sample.sources[0]["original_available"] = False
    assert quality(case, sample) is None
    sample.sources[0]["original_available"] = True
    case["query"] = "说明不确定的方面。"
    assert quality(case, sample) is None


def test_bare_refusal_does_not_fulfil_citation_requirement():
    case, sample = record(3, "无法回答", refused=True, retrieval_diagnostics={"state": "empty"})
    sample.sources = []
    assert quality(case, sample) is False
    del case["manual_required"]
    assert quality(case, sample) is True
    sample.answer = "无法回答，但实际是IP66。"
    assert quality(case, sample) is False


def test_supported_neighbouring_field_is_not_the_requested_answer():
    case, sample = record(1, "主厅座位容量为480人，未提供副厅的座位容量。[1]")
    case["query"] = "根据场馆指南，副厅的座位容量是多少人？"
    sample.sources[0].update(source="场馆指南.txt", content="主厅座位容量为480人。场馆另设副厅。")
    assert quality(case, sample) is True
    sample.answer = "副厅座位容量为480人，未提供副厅的座位容量。[1]"
    assert quality(case, sample) is False


def test_related_facts_must_bind_to_their_own_subject():
    case, sample = record(
        1, "无法确定会议室的座位容量，资料仅说明主厅容量为480人，并提及设有会议室。[1]"
    )
    case["query"] = "根据场馆指南，会议室的座位容量是多少人？"
    sample.sources[0].update(
        source="场馆指南.txt", content="主厅的座位容量为480人。场馆另设副厅、报告厅和会议室。"
    )
    assert quality(case, sample) is True
    sample.answer = sample.answer.replace("主厅", "报告厅")
    assert quality(case, sample) is False


@pytest.mark.parametrize(
    "fact,expected",
    [
        ("uses 16 W and should be stored indoors using the supplied cover", True),
        ("uses 16 GB and should be stored indoors", False),
        ("uses 16 W and should be stored outdoors", False),
        ("uses 16 W and must not be stored indoors", False),
        ("has a lifetime warranty", False),
        ("uses 18 W", False),
    ],
)
def test_secondary_facts_keep_predicate_units_and_polarity(fact, expected):
    case, sample = record(
        2,
        "The shipping weight is not stated.[1]\n\n"
        f"The available notes state that the Cypress meter N8 {fact}.[1]",
    )
    case["query"] = "What is the shipping weight of the Cypress meter N8?"
    sample.sources[0].update(
        source="Cypress.txt",
        content=(
            "Cypress meter N8. The meter uses 16 W. Use the supplied cover and store indoors."
        ),
    )
    assert quality(case, sample) is expected


def test_affirmative_fact_does_not_match_negative_original():
    case, sample = record(
        2, "The warranty period is not specified.[1]\n\nIt should be stored outdoors.[1]"
    )
    sample.sources[0]["content"] += " It should not be stored outdoors."
    assert quality(case, sample) is False
