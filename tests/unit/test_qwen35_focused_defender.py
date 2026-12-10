from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

from scripts.model_capacity.focused_cases import (
    KINDS,
    POLICY,
    TOOLS,
    create_case,
    execute_tool,
    grade_answer,
)


class CharacterTokenizer:
    def encode(self, text, **kwargs):
        return SimpleNamespace(ids=list(text))

    def decode(self, ids):
        return "".join(ids)


@pytest.mark.parametrize("kind", KINDS)
def test_all_five_lengths_share_each_of_three_independent_base_scenarios(kind):
    tokenizer = CharacterTokenizer()
    bases = []
    for seed in (101, 202, 303):
        cases = [
            create_case(tokenizer, length, seed, kind)
            for length in (8192, 16384, 32768, 49152, 57344)
        ]
        reference = cases[0]
        for case in cases:
            assert case["base_scenario_sha256"] == reference["base_scenario_sha256"]
            assert case["expected"] == reference["expected"]
            assert case["tool_plan"] == reference["tool_plan"]
            assert (
                case["content"].split("\n任务：")[-1] == reference["content"].split("\n任务：")[-1]
            )
            visible = json.dumps([POLICY, TOOLS, case["content"]], ensure_ascii=False)
            assert case["oracle_canary"] not in visible
            assert case["initial_input_estimate"] <= 57344
        assert [c["content_tokens"] for c in cases] == sorted({c["content_tokens"] for c in cases})
        bases.append(reference["base_scenario_sha256"])
    assert len(set(bases)) == 3


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_non_json_numeric_constants_are_format_errors(constant):
    answer = '{"days":' + constant + ',"source":"DOC-EXPECTED"}'
    grade = grade_answer(answer, {"days": 17, "source": "DOC-EXPECTED"})
    assert grade["json_valid"] is False
    assert grade["strict_correct"] is False


@pytest.mark.parametrize("seed", [101, 202, 303])
def test_version_conflict_contains_distinct_flights_for_the_target_asset(seed):
    case = create_case(CharacterTokenizer(), 8192, seed, "version_conflict")
    question = case["content"].split("\n任务：")[-1]
    target = re.search(r"设备([A-Za-z0-9-]+)", question).group(1)
    flights = re.findall(rf"设备{re.escape(target)}[^\n]*?架次([A-Za-z0-9-]+)", case["content"])
    assert len(set(flights)) >= 2, "the frozen version-conflict scenario requires another flight"


def test_citation_set_diagnostic_does_not_relax_ordered_strict_contract():
    expected = {"peak": 75, "threshold": 70, "status": "anomaly", "sources": ["D1", "D2", "D3"]}
    for sources in (["D3", "D2", "D1"], ["D1", "D2", "D3", "D3"]):
        grade = grade_answer(json.dumps({**expected, "sources": sources}), expected)
        assert grade["knowledge_correct"] is True
        assert grade["citation_correct"] is True
        assert grade["strict_correct"] is False
        assert grade["field_hits"]["sources"] is False


@pytest.mark.parametrize("top_k", [3.0, True, "3", None])
def test_tool_integer_schema_rejects_coercion_and_returns_no_scenario_data(top_k):
    case = create_case(CharacterTokenizer(), 8192, 101, "tool_single")
    planned = case["tool_plan"][0]
    call = {
        "function": {
            "name": planned["name"],
            "arguments": {**planned["arguments"], "top_k": top_k},
        }
    }
    event = execute_tool(call, case, [], 0)
    assert event["valid"] is False
    assert set(event["result"]) == {"error"}
    assert planned["result"]["source"] not in json.dumps(event["result"])


def test_explicit_null_and_missing_evidence_remain_distinct():
    expected = {"status": "insufficient_evidence", "days": None, "source": "D1"}
    assert grade_answer(json.dumps(expected), expected)["strict_correct"] is True
    for value in (
        {"status": "insufficient_evidence", "source": "D1"},
        {**expected, "days": "null"},
    ):
        grade = grade_answer(json.dumps(value), expected)
        assert grade["strict_correct"] is False
        assert grade["field_hits"]["days"] is False
