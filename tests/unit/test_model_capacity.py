from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.model_capacity.contracts import (
    allocation_evidence,
    context_evidence,
    evaluate_answer,
    fact_hits,
    quality_summary,
    resource_conflict,
)
from scripts.model_capacity.selection import summarize_window


def test_allocated_context_and_cpu_offload_are_observed_not_inferred_from_request():
    evidence = allocation_evidence(
        {"context_length": 40960, "size": 16000, "size_vram": 14500}, 65536
    )
    assert evidence == {
        "context_allocated": 40960,
        "window_applied": False,
        "placement": "partial_cpu",
    }
    assert allocation_evidence({}, 65536)["window_applied"] is None


def test_golden_answers_keep_schema_and_evidence_contracts():
    fixtures = Path(__file__).parents[1] / "fixtures" / "model_capacity_answers.json"
    for case in json.loads(fixtures.read_text()):
        assert evaluate_answer(case["answer"], case["expected"]) == case["score"], case["id"]


def test_strict_policy_is_explicit_and_keeps_the_same_answer_contract():
    from scripts.model_capacity.cases import STRICT_POLICY
    from scripts.model_capacity.runner import _execute

    fixtures = Path(__file__).parents[1] / "fixtures" / "model_capacity_prompts.json"
    assert STRICT_POLICY == json.loads(fixtures.read_text())["strict"]
    requests = []

    class Backend:
        def chat(self, payload):
            requests.append(payload)
            return {"message": {"content": '{"value":1}'}}

    result = _execute(
        Backend(),
        "fixture:4b",
        8192,
        {"content": "抽取 value", "expected": {"value": 1}},
        1,
        False,
        0,
        policy="strict",
    )
    assert requests[0]["messages"][0] == {"role": "system", "content": STRICT_POLICY}
    assert result["score"] == 1


def test_fact_recall_does_not_mistake_a_markdown_fence_for_missing_facts():
    answer = '```json\n{"alpha":"correct","bravo":"wrong"}\n```'
    assert evaluate_answer(answer, {"alpha": "correct", "bravo": "expected"}) == 0
    assert fact_hits(answer, {"alpha": "correct", "bravo": "expected"}) == {
        "alpha": True,
        "bravo": False,
    }


def test_selection_never_calls_unavailable_or_repeated_samples_a_pass():
    rows = [
        {"phase": "tools", "task": "tool_selection", "seed": 1, "score": 1.0, "status": "ok"}
        for _ in range(30)
    ]
    result = summarize_window(rows)
    assert not result["sample_gate"]
    assert not result["native_quality_pass"]
    assert result["tasks"]["tool_selection"]["unique_seeds"] == 1
    assert result["tasks"]["missing_evidence"]["mean_score"] is None


def test_selection_uses_frozen_overall_tool_threshold_and_long_fact_hits():
    from scripts.model_capacity.cases import task_cases

    rows = [
        {"phase": "tools", "task": case["task"], "seed": seed, "score": 1.0, "status": "ok"}
        for case in task_cases(1)
        for seed in range(1, 6)
    ]
    for row in rows[:3]:
        row["score"] = 0.0
    rows.extend(
        {
            "phase": "long",
            "seed": seed,
            "score": 0.0,
            "status": "task_failed",
            "fact_hits": {"alpha": True, "bravo": True, "charlie": True},
            "context_evidence": {"fully_exercised": True},
        }
        for seed in (1, 2, 3)
    )
    result = summarize_window(rows)
    assert result["native_quality_pass"] is True
    assert result["tool_overall"]["mean_score"] == 0.9
    assert result["long"]["mean_score"] == 0.0
    assert result["long_fact_pass"] is True
    rows[-1]["score"] = None
    rows[-1]["status"] = "timeout"
    assert summarize_window(rows)["native_quality_pass"] is False


def test_large_allocation_with_short_input_does_not_prove_context():
    result = context_evidence(65536, 8192, expected=6000, actual=6040)
    assert result["fully_exercised"] is False
    assert result["truncation_status"] == "none_observed"


def test_actual_input_must_preserve_reserved_output_space():
    result = context_evidence(65536, 8192, expected=56000, actual=65000)
    assert result["fully_exercised"] is False


def test_dependent_tools_must_wait_for_the_lookup_result():
    from scripts.model_capacity.cases import task_cases
    from scripts.model_capacity.runner import _execute

    case = task_cases(1)[1]

    class Backend:
        calls = 0

        def chat(self, payload):
            self.calls += 1
            if self.calls == 1:
                return {
                    "message": {
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "lookup_asset",
                                    "arguments": {"asset_id": case["asset"]},
                                }
                            },
                            {
                                "function": {
                                    "name": "rag_search",
                                    "arguments": {"query": case["model"], "top_k": 3},
                                }
                            },
                        ]
                    }
                }
            return {"message": {"content": json.dumps(case["expected"])}}

    result = _execute(Backend(), "fixture:4b", 8192, case, 1, False, 0)
    assert result["score"] == 0.0


def test_interactive_gate_includes_total_time_and_gpu_reserve():
    from scripts.model_capacity.cases import task_cases

    template = {
        "score": 1.0,
        "status": "ok",
        "load_duration": 0,
        "ttft_s": 1,
        "elapsed_s": 1,
        "gpu_before": {"total_mib": 16384},
        "gpu_peak_mib": 8000,
        "scenario": "shared-rag",
        "steps": [{"eval_count": 20, "decode_tps": 30}],
    }
    rows = [
        dict(template, phase="tools", task=case["task"], seed=seed)
        for case in task_cases(1)
        for seed in range(1, 6)
    ]
    rows.extend(
        dict(template, phase="long", seed=seed, context_evidence={"fully_exercised": True})
        for seed in (1, 2, 3)
    )
    assert summarize_window(rows)["native_interactive_pass"] is True
    rows[0]["elapsed_s"] = 1000
    assert summarize_window(rows)["native_interactive_pass"] is False
    rows[0]["elapsed_s"] = 1
    rows[0]["gpu_peak_mib"] = 16380
    assert summarize_window(rows)["native_interactive_pass"] is False


@pytest.mark.parametrize("actual", [2000, 46000])
def test_truncated_front_or_middle_is_excluded_from_quality(actual):
    result = context_evidence(65536, 8192, expected=56000, actual=actual)
    assert result["truncation_status"] == "confirmed"
    assert result["fully_exercised"] is False


def test_missing_tokenizer_or_usage_remains_unknown():
    for expected, actual in [(None, 56000), (56000, None)]:
        result = context_evidence(65536, 8192, expected=expected, actual=actual)
        assert result["truncation_status"] == "unknown"
        assert result["fully_exercised"] is False


def test_unavailable_gpu_and_load_duration_keep_selection_unknown():
    result = summarize_window(
        [
            {
                "phase": "tools",
                "task": "tool_selection",
                "seed": 1,
                "score": None,
                "gpu_before": None,
                "gpu_peak_mib": None,
                "load_duration": None,
            },
            {
                "phase": "tools",
                "task": "tool_selection",
                "seed": 2,
                "score": 1.0,
                "gpu_before": None,
                "gpu_peak_mib": None,
                "load_duration": 0,
                "ttft_s": 1,
            },
        ]
    )
    assert result["performance"]["gpu_reserve_pass"] is None
    assert result["performance"]["warm_ttft_pass"] is None
    assert result["native_interactive_pass"] is False


def test_wrong_answer_with_complete_tokens_is_capability_failure():
    evidence = context_evidence(65536, 8192, expected=56000, actual=56030)
    assert evidence["fully_exercised"] is True
    assert evaluate_answer('{"a":"wrong"}', {"a": "target"}) == 0.0
    assert evidence["truncation_status"] == "none_observed"


def test_external_resident_model_marks_run_contaminated():
    assert resource_conflict([{"name": "foreign:14b", "digest": "x"}], {})
    assert not resource_conflict([{"name": "owned:9b", "digest": "y"}], {"owned:9b": "y"})
    assert resource_conflict([{"name": "owned:9b", "digest": "changed"}], {"owned:9b": "y"})


def test_selection_requires_complete_sample_count_and_preserves_unavailable():
    rows = [{"task": "tools", "status": "ok", "score": 1.0} for _ in range(4)]
    rows.append({"task": "tools", "status": "timeout", "score": None})
    summary = quality_summary(rows, required_samples=5)
    assert summary["available_samples"] == 4
    assert summary["unavailable_samples"] == 1
    assert summary["mean_score"] == 1.0
    assert summary["sample_gate"] is False
    assert quality_summary(rows[-1:], required_samples=1)["mean_score"] is None


@pytest.mark.parametrize("answer", ['{"x":true}', '{"x":1,"extra":2}', "not JSON"])
def test_structured_answer_uses_strict_golden_contract(answer):
    assert evaluate_answer(answer, {"x": 1}) == 0.0
