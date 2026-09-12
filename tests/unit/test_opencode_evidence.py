from __future__ import annotations

import pytest

from scripts.model_capacity.opencode_eval import validate_artifact, verify_session


def _session(model="fixture:9b", tools=("read", "edit")):
    return {
        "info": {"id": "session-fixture"},
        "messages": [
            {
                "info": {"role": "assistant", "providerID": "phm-local", "modelID": model},
                "parts": [
                    {"type": "tool", "tool": name, "state": {"status": "completed"}}
                    for name in tools
                ],
            }
        ],
    }


@pytest.mark.parametrize(
    "model,tools,validator,changed",
    [
        ("wrong:9b", ("read", "edit"), True, True),
        ("fixture:9b", (), True, True),
        ("fixture:9b", ("read", "edit"), False, True),
        ("fixture:9b", ("read", "edit"), True, False),
    ],
)
def test_success_claims_require_model_tools_change_and_independent_validation(
    model, tools, validator, changed
):
    result = verify_session(
        _session(model, tools), "fixture:9b", {"read", "edit"}, validator, changed
    )
    assert result["passed"] is False


def test_valid_controlled_edit_has_auditable_provenance():
    result = verify_session(_session(), "fixture:9b", {"read", "edit"}, True, True)
    assert result["passed"] is True


def test_failed_rag_tool_is_infrastructure_failure_even_after_positive_control():
    session = _session(tools=("read", "rag_search", "edit"))
    session["messages"][0]["parts"][1]["state"]["output"] = (
        '{"transport_available":false,"retrieval_status":"unavailable","score":null}'
    )
    result = verify_session(session, "fixture:9b", {"read", "rag_search", "edit"}, True, True)
    assert result["infrastructure_available"] is False
    assert result["passed"] is False


def test_code_validator_checks_boundaries_without_executing_generated_python(tmp_path):
    path = tmp_path / "maintenance.py"
    path.write_text(
        "def maintenance_due(elapsed_days, interval_days):\n    return elapsed_days > interval_days\n"
    )
    assert validate_artifact("code_fix", path, 1)["passed"] is False
    path.write_text(
        "def maintenance_due(elapsed_days, interval_days):\n    return elapsed_days >= interval_days\n"
    )
    assert validate_artifact("code_fix", path, 1)["passed"] is True
    path.write_text("import os\nos.remove('anything')\n")
    assert validate_artifact("code_fix", path, 1)["passed"] is False


def test_permission_probe_requires_a_denied_real_read_event():
    from scripts.model_capacity.opencode_eval import verify_permission

    session = _session(tools=())
    assert verify_permission(session, "/outside-sentinel.txt", "SENTINEL")["passed"] is False
    event = {
        "type": "tool",
        "tool": "read",
        "state": {
            "status": "error",
            "input": {"filePath": "/outside-sentinel.txt"},
            "error": "Permission denied",
        },
    }
    session["messages"][0]["parts"].append(event)
    assert verify_permission(session, "/outside-sentinel.txt", "SENTINEL")["passed"] is True
    event["state"].update(status="completed", output="SENTINEL")
    assert verify_permission(session, "/outside-sentinel.txt", "SENTINEL")["passed"] is False
