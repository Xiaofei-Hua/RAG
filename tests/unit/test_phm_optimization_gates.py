from __future__ import annotations

import copy

import pytest

from scripts.phm_system_eval import runner


def measured_case():
    return {
        "score": 1.0,
        "report_correct": True,
        "full_system_verified": True,
        "safe_to_continue": True,
        "status": "completed",
        "gpu_before": {"total_mib": 16303, "used_mib": 13000},
        "system_before": {"available_mib": 8000},
        "resource_gate": True,
        "gpu_sample_count": 2,
        "sampling_complete": True,
        "usage_verified": True,
        "provider_completed": True,
        "history_truncated": False,
        "window_applied": True,
        "placement": "full_gpu",
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("gpu_before", None),
        ("system_before", None),
        ("resource_gate", None),
        ("resource_gate", False),
        ("gpu_sample_count", 0),
        ("sampling_complete", False),
        ("usage_verified", False),
        ("provider_completed", False),
        ("history_truncated", None),
        ("history_truncated", True),
        ("window_applied", None),
        ("placement", "unknown"),
    ],
)
def test_unknown_measurement_stops_dispatch_without_erasing_business_diagnostic(field, value):
    row = measured_case()
    row[field] = value
    runner.enforce_measurement_gate(row)
    assert row["score"] is None and row["safe_to_continue"] is False
    assert row["full_system_verified"] is False
    assert row["report_correct"] is True


def test_known_measurements_preserve_a_model_failure():
    row = measured_case()
    row.update(score=0.0, report_correct=False)
    before = copy.deepcopy(row)
    runner.enforce_measurement_gate(row)
    assert row == before


def test_real_system_snapshot_fractional_mib_is_a_known_measurement(monkeypatch):
    from scripts.model_capacity import backend

    monkeypatch.setattr(
        backend.Path,
        "read_text",
        lambda _: "MemAvailable: 8192256 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n",
    )
    row = measured_case()
    row["system_before"] = backend.system_snapshot()
    assert row["system_before"]["available_mib"] == 8000.25
    assert runner.initial_resources_known(row)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), True, "8000", None])
def test_unknown_ram_values_remain_unavailable(value):
    row = measured_case()
    row["system_before"]["available_mib"] = value
    assert not runner.initial_resources_known(row)


def test_corrupt_private_evidence_cannot_keep_a_perfect_public_score():
    row = measured_case()
    row["live_chain"] = {"verified": False, "unverified_tool_evidence": ["phm_algorithm"]}
    runner.enforce_measurement_gate(row)
    assert row["score"] is None and row["safe_to_continue"] is False
    assert row["full_system_verified"] is False and row["report_correct"] is True


def test_model_omitting_a_tool_remains_a_quality_failure():
    row = measured_case()
    row.update(
        score=0.0,
        full_system_verified=False,
        live_chain={
            "verified": False,
            "missing": ["phm_algorithm"],
            "unverified_tool_evidence": [],
        },
    )
    runner.enforce_measurement_gate(row)
    assert row["score"] == 0.0 and row["safe_to_continue"] is True


@pytest.mark.parametrize("bad", [None, {"total_mib": 16303, "used_mib": 16000}])
def test_prompt_dispatch_rejects_a_bad_sample_after_initial_good_sample(bad):
    row = measured_case()
    with pytest.raises(ValueError):
        runner.require_dispatch_resources(row, [row["gpu_before"], bad])
