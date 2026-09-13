from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.model_capacity.focused_cases import KINDS, create_case, execute_tool, grade_answer
from scripts.model_capacity.focused_eval import input_budget, resident_verified


class CharacterTokenizer:
    def encode(self, value, **kwargs):
        return SimpleNamespace(ids=list(value))

    def decode(self, values):
        return "".join(values)


@pytest.mark.parametrize("kind", KINDS)
def test_length_changes_padding_without_changing_business_truth(kind):
    tokenizer = CharacterTokenizer()
    short = create_case(tokenizer, 8192, 101, kind)
    long = create_case(tokenizer, 16384, 101, kind)
    assert short["base_scenario_sha256"] == long["base_scenario_sha256"]
    assert short["expected"] == long["expected"]
    assert short["tool_plan"] == long["tool_plan"]
    assert short["content_tokens"] < long["content_tokens"]
    assert short["oracle_canary"] not in short["content"]
    assert short["expected"] != create_case(tokenizer, 8192, 202, kind)["expected"]
    assert all(0 <= v <= 1 for v in short["evidence_positions"].values())
    if kind == "tool_chain":
        for step in short["tool_plan"]:
            assert step["result"]["source"] not in short["content"]


def test_answer_golden_separates_format_values_types_and_absent_null():
    fixture = Path(__file__).parents[1] / "fixtures/qwen35_focused_answers.json"
    for case in json.loads(fixture.read_text()):
        result = grade_answer(case["answer"], case["expected"])
        assert result["strict_correct"] is case["strict"]
        assert result["json_valid"] is case["format"]
        assert sum(result["field_hits"].values()) == case["hits"]


def test_tool_dependencies_require_prior_assistant_round_and_record_recovery():
    case = create_case(CharacterTokenizer(), 8192, 101, "tool_chain")
    plan = case["tool_plan"]

    def call(i):
        return {"function": {"name": plan[i]["name"], "arguments": plan[i]["arguments"]}}

    events = [execute_tool(call(0), case, [], 0)]
    assert events[0]["valid"]
    events.append(execute_tool(call(1), case, events, 0))
    assert not events[1]["valid"]
    events.append(execute_tool(call(1), case, events, 1))
    assert events[2]["valid"]
    assert len(events) == 3


def test_budget_counts_tool_schema_and_assistant_arguments_and_results():
    tokenizer = CharacterTokenizer()
    payload = {
        "messages": [{"role": "user", "content": "small"}],
        "tools": [{"schema": "x" * 60000}],
    }
    assert not input_budget(tokenizer, payload)["within_budget"]
    payload.pop("tools")
    payload["messages"].append({"role": "assistant", "tool_calls": [{"args": "x" * 60000}]})
    assert not input_budget(tokenizer, payload)["within_budget"]
    payload["messages"][-1] = {"role": "tool", "content": "x" * 60000}
    assert not input_budget(tokenizer, payload)["within_budget"]


def test_resident_must_be_exact_64k_and_the_owned_model_digest():
    row = {
        "name": "fixture",
        "digest": "original",
        "context_length": 65536,
        "size": 10,
        "size_vram": 10,
    }
    assert resident_verified([row], "fixture", "original")
    assert not resident_verified([{**row, "context_length": 131072}], "fixture", "original")
    assert not resident_verified([{**row, "digest": "foreign"}], "fixture", "original")
    assert not resident_verified([row, row], "fixture", "original")
