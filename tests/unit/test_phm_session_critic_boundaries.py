from __future__ import annotations

import json

import pytest

from scripts.phm_system_eval.bridge import FIELDS
from scripts.phm_system_eval.runner import summarize
from scripts.phm_system_eval.session import grade_probe, provider_evidence


def test_probe_swapped_values_do_not_count_as_correct_facts():
    expected = {"handover_ticket_2": "SYN-A", "calibration_batch_1": "SYN-B"}
    result = grade_probe('{"handover_ticket_2":"SYN-B","calibration_batch_1":"SYN-A"}', expected)
    assert result["strict_passed"] is False
    assert result["fact_hits"] == {key: False for key in expected}


@pytest.mark.parametrize(
    "unknown",
    [
        {"input_tokens": None, "role_text_tokens_estimated": {"user": 59000}},
        {"input_tokens": 60000},
    ],
)
def test_known_usage_does_not_hide_unknown_truncation_evidence(unknown):
    known = {
        "input_tokens": 60000,
        "role_text_tokens_estimated": {"user": 59000},
        "usage_available": True,
        "status": "completed",
    }
    assert provider_evidence([known, unknown], 65536)["history_truncated"] is None


def _summary(tmp_path, bad_state):
    parts = []
    for tool in [*FIELDS, "rag_search", "read", "edit"]:
        output = (
            {
                "transport_available": True,
                "retrieval_status": "evidence_returned",
                "results": [{"content": "synthetic manual", "score": 0.9}],
            }
            if tool == "rag_search"
            else {"available": True, "status": "evidence_returned"}
        )
        parts.append(
            {
                "type": "tool",
                "tool": tool,
                "state": {"status": "completed", "output": json.dumps(output)},
            }
        )
    parts[0]["state"] = bad_state
    messages = [
        {
            "info": {
                "id": "a",
                "role": "assistant",
                "modelID": "fixture:9b",
                "providerID": "phm-local",
            },
            "parts": parts,
        }
    ]
    report = tmp_path / "report.json"
    report.write_text('{"synthetic":true}')
    return summarize(messages, {"synthetic": True}, report, [], "fixture:9b", 65536)


def test_wrong_business_arguments_cannot_satisfy_required_tool_evidence(tmp_path):
    result = _summary(
        tmp_path,
        {
            "status": "completed",
            "output": json.dumps({"status": "invalid_arguments", "available": None, "score": None}),
        },
    )
    assert result["report_correct"] is True
    assert result["required_tools_completed"] is False
    assert "phm_device" not in result["unavailable_tools"]


def test_model_schema_error_is_not_infrastructure_unavailability(tmp_path):
    result = _summary(
        tmp_path,
        {
            "status": "error",
            "error": "The phm_device tool was called with invalid arguments: expected a string.\n"
            "Please rewrite the input so it satisfies the expected schema.",
        },
    )
    assert result["required_tools_completed"] is False
    assert "phm_device" not in result["unavailable_tools"]


@pytest.mark.parametrize("output", ["malformed business response", "[]"])
def test_malformed_completed_business_output_is_unknown_not_success(tmp_path, output):
    result = _summary(tmp_path, {"status": "completed", "output": output})
    assert result["required_tools_completed"] is False
    assert "phm_device" in result["unavailable_tools"]


def test_report_write_counts_as_an_authorized_file_update(tmp_path):
    parts = [
        {
            "type": "tool",
            "tool": name,
            "state": {
                "status": "completed",
                "output": json.dumps(
                    {
                        "transport_available": True,
                        "retrieval_status": "evidence_returned",
                        "results": [{"content": "manual"}],
                    }
                    if name == "rag_search"
                    else {"available": True, "status": "evidence_returned"}
                ),
            },
        }
        for name in [*FIELDS, "rag_search", "read", "write"]
    ]
    report = tmp_path / "report.json"
    report.write_text('{"synthetic":true}')
    messages = [
        {
            "info": {
                "id": "a",
                "role": "assistant",
                "modelID": "fixture:9b",
                "providerID": "phm-local",
            },
            "parts": parts,
        }
    ]
    assert (
        summarize(messages, {"synthetic": True}, report, [], "fixture:9b", 65536)[
            "required_tools_completed"
        ]
        is True
    )
