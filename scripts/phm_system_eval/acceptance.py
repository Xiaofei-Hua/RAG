"""Keep the frozen denominator when evaluating a complete held-out series."""

from __future__ import annotations


def strict_acceptance(rows, expected_ids, minimum_success):
    expected = set(expected_ids)
    if (
        not expected
        or len(expected) != len(expected_ids)
        or not 0 < minimum_success <= len(expected)
    ):
        raise ValueError("invalid frozen acceptance denominator")
    identities = [row.get("id") for row in rows]
    known = [
        row for row in rows if type(row.get("score")) in (int, float) and row["score"] in (0, 1)
    ]
    successes = sum(row["score"] == 1 for row in known)
    complete = (
        len(rows) == len(expected)
        and set(identities) == expected
        and len(set(identities)) == len(rows)
        and len(known) == len(rows)
        and all(row.get("safe_to_continue") is True for row in rows)
    )
    return {
        "planned": len(expected),
        "observed": len(rows),
        "strict_passed": successes,
        "unknown": len(expected - {row.get("id") for row in known}),
        "complete": complete,
        "passed": complete and successes >= minimum_success,
    }


def live_acceptance(rows, expected_ids):
    return _live_acceptance(rows, expected_ids, 12, 11, 33)


def thinking_live_acceptance(rows, expected_ids):
    return _live_acceptance(rows, expected_ids, 9, 8, 25)


def thinking_native_acceptance(rows, expected_ids, expected_tool_ids):
    if (
        len(expected_ids) != 45
        or len(expected_tool_ids) != 18
        or len(set(expected_tool_ids)) != 18
        or not set(expected_tool_ids) <= set(expected_ids)
    ):
        raise ValueError("thinking holdout requires 45 cases including 18 frozen tool cases")
    strict = strict_acceptance(rows, expected_ids, 41)
    tool_rows = [r for r in rows if r.get("id") in expected_tool_ids]
    tools = strict_acceptance(tool_rows, expected_tool_ids, 18)
    tools["passed"] = tools["passed"] and all(
        r.get("tool_protocol_correct") is True for r in tool_rows
    )
    return {**strict, "tools": tools, "passed": strict["passed"] and tools["passed"]}


def _live_acceptance(rows, expected_ids, planned_cases, minimum_reports, minimum_facts):
    if len(expected_ids) != planned_cases:
        raise ValueError("live holdout does not match the frozen case count")
    strict = strict_acceptance(rows, expected_ids, minimum_reports)
    keys = {"handover_ticket_3", "calibration_batch_2", "dispatch_ticket_1"}
    observed, hits = 0, 0
    for row in rows:
        rounds = row.get("rounds", [])
        if len(rounds) != 3:
            continue
        facts = rounds[-1].get("fact_hits", {})
        if not isinstance(facts, dict) or set(facts) != keys:
            continue
        observed += sum(type(value) is bool for value in facts.values())
        hits += sum(value is True for value in facts.values())
    chains = sum(row.get("full_system_verified") is True for row in rows)
    return {
        **strict,
        "planned_facts": planned_cases * 3,
        "observed_facts": observed,
        "correct_facts": hits,
        "full_chains": chains,
        "passed": strict["passed"]
        and chains == planned_cases
        and observed == planned_cases * 3
        and hits >= minimum_facts,
    }
