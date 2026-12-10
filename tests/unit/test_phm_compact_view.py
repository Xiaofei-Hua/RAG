from __future__ import annotations

import copy

import pytest

from scripts.phm_system_eval.live_contracts import rows_digest


def series_record():
    rows = [[1000, 1.0], [1100, 9.0], [1200, 2.0]]
    return {
        "tool": "phm_timeseries",
        "available": True,
        "context": {"unit": "mm/s", "time_unit": "milliseconds", "source_id": "actual-source"},
        "proof": {"rows": rows, "input_rows_sha256": rows_digest(rows)},
        "raw_response": {
            "code": 200,
            "data": {
                "timestamps": [1000, 1100, 1200],
                "parameters": [
                    {"name": "vibration_mm_s", "values": [1.0, 9.0, 2.0]},
                ],
            },
        },
    }


def test_compact_summary_uses_all_rows_and_preserves_units_without_interpreting_fault():
    from scripts.phm_system_eval.live_view import compact_evidence

    row = series_record()
    original = copy.deepcopy(row)
    assert compact_evidence(row, {}) == {
        "parameter": "vibration_mm_s",
        "unit": "mm/s",
        "time_unit": "milliseconds",
        "row_count": 3,
        "start_time_ms": 1000,
        "end_time_ms": 1200,
        "min": 1.0,
        "max": 9.0,
        "mean": 4.0,
    }
    assert row == original


@pytest.mark.parametrize("failure", ["nan", "missing_value", "wrong_hash", "empty", "extra_column"])
def test_unknown_or_incomplete_series_cannot_produce_success_summary(failure):
    from scripts.phm_system_eval.live_view import compact_evidence

    row = series_record()
    data = row["raw_response"]["data"]
    if failure == "nan":
        data["parameters"][0]["values"][0] = float("nan")
    elif failure == "missing_value":
        data["parameters"][0]["values"].pop()
    elif failure == "wrong_hash":
        row["proof"]["input_rows_sha256"] = "0" * 64
    elif failure == "empty":
        row["proof"]["rows"] = []
    else:
        data["parameters"].append({"name": "unexpected", "values": [1, 2, 3]})
    with pytest.raises((ValueError, KeyError, TypeError)):
        compact_evidence(row, {})


def test_task_summary_requires_this_registered_workspace_and_identity():
    from scripts.phm_system_eval.live_view import compact_evidence

    task = {"task_id": 7, "aircraft_id": "A", "instance_id": "I", "work_dir": "/owned"}
    row = {
        "tool": "phm_task",
        "workspace": "/owned",
        "arguments": {"aircraft_number": "A"},
        "context": {"instance_id": "I"},
        "raw_response": {"tasks": [task]},
    }
    assert compact_evidence(row, {"task_id": 7})["task"] == task
    task["work_dir"] = "/another-case"
    with pytest.raises(ValueError):
        compact_evidence(row, {"task_id": 7})
