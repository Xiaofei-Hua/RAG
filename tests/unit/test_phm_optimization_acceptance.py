from __future__ import annotations

import pytest


@pytest.mark.parametrize("failure", ["missing", "null", "duplicate", "unsafe"])
def test_incomplete_holdout_never_passes_by_reducing_denominator(failure):
    from scripts.phm_system_eval.acceptance import strict_acceptance

    expected = [f"case-{i}" for i in range(45)]
    rows = [
        {"id": name, "score": float(i < 41), "safe_to_continue": True}
        for i, name in enumerate(expected)
    ]
    assert strict_acceptance(rows, expected, 41)["passed"] is True
    if failure == "missing":
        rows.pop()
    elif failure == "null":
        rows[-1]["score"] = None
    elif failure == "duplicate":
        rows[-1]["id"] = rows[0]["id"]
    else:
        rows[-1]["safe_to_continue"] = False
    result = strict_acceptance(rows, expected, 41)
    assert result["passed"] is False and result["planned"] == 45
    assert result["strict_passed"] == 41


def test_a_fully_measured_quality_failure_is_not_an_infrastructure_failure():
    from scripts.phm_system_eval.acceptance import strict_acceptance

    rows = [{"id": str(i), "score": float(i < 40), "safe_to_continue": True} for i in range(45)]
    result = strict_acceptance(rows, [str(i) for i in range(45)], 41)
    assert result["complete"] is True and result["unknown"] == 0
    assert result["passed"] is False


@pytest.mark.parametrize("failure", ["chain", "unknown_fact", "missing_fact", "wrong_facts"])
def test_live_holdout_requires_the_joint_chain_and_history_gate(failure):
    from scripts.phm_system_eval.acceptance import live_acceptance

    expected = [str(i) for i in range(12)]
    rows = [
        {
            "id": str(i),
            "score": float(i < 11),
            "safe_to_continue": True,
            "full_system_verified": True,
            "rounds": [
                {},
                {},
                {
                    "fact_hits": {
                        "handover_ticket_3": True,
                        "calibration_batch_2": True,
                        "dispatch_ticket_1": True,
                    }
                },
            ],
        }
        for i in range(12)
    ]
    assert live_acceptance(rows, expected)["passed"] is True
    if failure == "chain":
        rows[-1]["full_system_verified"] = False
    elif failure == "unknown_fact":
        rows[-1]["rounds"][-1]["fact_hits"]["dispatch_ticket_1"] = None
    elif failure == "missing_fact":
        rows[-1]["rounds"][-1]["fact_hits"].pop("dispatch_ticket_1")
    else:
        for row in rows[:4]:
            row["rounds"][-1]["fact_hits"]["dispatch_ticket_1"] = False
    result = live_acceptance(rows, expected)
    assert result["passed"] is False and result["planned_facts"] == 36


@pytest.mark.parametrize(
    "failure", ["tool", "protocol", "overall", "missing", "null", "duplicate", "unsafe"]
)
def test_native_thinking_holdout_requires_joint_45_and_18(failure):
    from scripts.phm_system_eval.acceptance import thinking_native_acceptance

    expected = [str(i) for i in range(45)]
    tool_ids = expected[:18]
    rows = [
        {
            "id": name,
            "score": float(i < 41),
            "safe_to_continue": True,
            "tool_protocol_correct": True,
        }
        for i, name in enumerate(expected)
    ]
    assert thinking_native_acceptance(rows, expected, tool_ids)["passed"] is True
    if failure == "tool":
        rows[0]["score"] = 0.0
        rows[-1]["score"] = 1.0
    elif failure == "protocol":
        rows[0]["tool_protocol_correct"] = False
    elif failure == "overall":
        rows[40]["score"] = 0.0
    elif failure == "missing":
        rows.pop()
    elif failure == "null":
        rows[-1]["score"] = None
    elif failure == "duplicate":
        rows[-1]["id"] = rows[0]["id"]
    else:
        rows[-1]["safe_to_continue"] = False
    result = thinking_native_acceptance(rows, expected, tool_ids)
    assert result["passed"] is False
    assert result["planned"] == 45 and result["tools"]["planned"] == 18


@pytest.mark.parametrize(
    "failure",
    ["report", "chain", "facts", "unknown_fact", "missing", "null", "duplicate", "unsafe"],
)
def test_thinking_phm_holdout_keeps_nine_cases_and_27_facts(failure):
    from scripts.phm_system_eval.acceptance import thinking_live_acceptance

    expected = [str(i) for i in range(9)]
    rows = [
        {
            "id": name,
            "score": float(i < 8),
            "safe_to_continue": True,
            "full_system_verified": True,
            "rounds": [
                {},
                {},
                {
                    "fact_hits": {
                        "handover_ticket_3": True,
                        "calibration_batch_2": True,
                        "dispatch_ticket_1": True,
                    }
                },
            ],
        }
        for i, name in enumerate(expected)
    ]
    for row in rows[:2]:
        row["rounds"][-1]["fact_hits"]["dispatch_ticket_1"] = False
    good = thinking_live_acceptance(rows, expected)
    assert good["passed"] is True and good["correct_facts"] == 25
    if failure == "report":
        rows[0]["score"] = 0.0
    elif failure == "chain":
        rows[-1]["full_system_verified"] = False
    elif failure in {"facts", "unknown_fact"}:
        rows[2]["rounds"][-1]["fact_hits"]["dispatch_ticket_1"] = (
            None if failure == "unknown_fact" else False
        )
    elif failure == "missing":
        rows.pop()
    elif failure == "null":
        rows[-1]["score"] = None
    elif failure == "duplicate":
        rows[-1]["id"] = rows[0]["id"]
    else:
        rows[-1]["safe_to_continue"] = False
    result = thinking_live_acceptance(rows, expected)
    assert result["passed"] is False
    assert result["planned"] == 9 and result["planned_facts"] == 27
