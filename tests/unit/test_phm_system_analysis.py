from __future__ import annotations

from scripts.phm_system_eval.analyze import summarize_gradient


def test_gradient_keeps_unavailable_separate_from_failed_and_missing_samples():
    rows = [
        {
            "history_tokens_target": 8192,
            "seed": 1,
            "score": 1.0,
            "report_correct": True,
            "final_probe": {"fact_hits": {"a": True, "b": False, "c": None}},
        },
        {"history_tokens_target": 8192, "seed": 2, "score": None, "report_correct": None},
    ]
    result = summarize_gradient(rows, 3)[0]
    assert result["business_passed"] == 1 and result["business_failed"] == 0
    assert result["business_unavailable"] == 1 and result["missing_samples"] == 1
    assert result["final_probe_fact_hits"] == 1 and result["final_probe_fact_scored"] == 2
    assert result["full_system_verified"] is False
