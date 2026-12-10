from __future__ import annotations

from pathlib import Path

from scripts.phm_system_eval.runner import _permissions
from scripts.phm_system_eval.session import grade_probe, provider_evidence, turn_state


def test_report_permission_matches_opencode_worktree_relative_paths():
    permissions = _permissions(report=Path("/synthetic/workspace/report.json"))
    assert permissions == [
        {"permission": name, "pattern": "report.json", "action": "allow"}
        for name in ("read", "edit")
    ]


def test_provider_counts_do_not_turn_missing_usage_or_truncated_history_into_success():
    row = {
        "status": "completed",
        "usage_available": False,
        "input_tokens": None,
        "role_text_tokens_estimated": {"user": 40000},
    }
    assert provider_evidence([row], 65536)["usage_verified"] is False
    row.update(usage_available=True, input_tokens=32768)
    evidence = provider_evidence([row], 65536)
    assert evidence["history_truncated"] is True
    assert evidence["max_actual_input_tokens"] == 32768


def test_probe_requires_strict_answer_and_separates_fact_recovery():
    expected = {"ticket": "SYN-34AE"}
    assert grade_probe('{"ticket":"SYN-34AE"}', expected)["strict_passed"] is True
    fenced = grade_probe('```json\n{"ticket":"SYN-34AE"}\n```', expected)
    assert fenced["strict_passed"] is False and fenced["fact_hits"] == {"ticket": True}


def test_previous_completed_assistant_does_not_finish_current_prompt():
    old = {
        "info": {
            "id": "old",
            "role": "assistant",
            "parentID": "old_user",
            "time": {"completed": 1},
            "finish": "stop",
        },
        "parts": [],
    }
    assert turn_state([old], "new_user", {"old"}) == "pending"
    new = {
        "info": {
            "id": "new",
            "role": "assistant",
            "parentID": "new_user",
            "time": {"completed": 2},
            "finish": "tool-calls",
        },
        "parts": [],
    }
    assert turn_state([old, new], "new_user", {"old"}) == "pending"
    new["info"]["error"] = {"name": "APIError"}
    assert turn_state([old, new], "new_user", {"old"}) == "model_error"
