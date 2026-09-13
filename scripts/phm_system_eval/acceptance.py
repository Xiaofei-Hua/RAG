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
    if len(expected_ids) != 12:
        raise ValueError("live holdout requires twelve frozen cases")
    strict = strict_acceptance(rows, expected_ids, 11)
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
        "planned_facts": 36,
        "observed_facts": observed,
        "correct_facts": hits,
        "full_chains": chains,
        "passed": strict["passed"] and chains == 12 and observed == 36 and hits >= 33,
    }
