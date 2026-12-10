"""Summarize native evidence without mistaking missing samples for passes."""

from __future__ import annotations

from scripts.model_capacity.cases import task_cases
from scripts.model_capacity.contracts import quality_summary
from scripts.model_capacity.runner import ACCEPTANCE


def summarize_window(rows: list[dict]) -> dict:
    tasks = {}
    for case in task_cases(1):
        name = case["task"]
        samples = [r for r in rows if r.get("phase") == "tools" and r.get("task") == name]
        summary = quality_summary(samples, ACCEPTANCE["min_tool_seeds"])
        summary["unique_seeds"] = len({r["seed"] for r in samples if r.get("score") is not None})
        summary["sample_gate"] &= summary["unique_seeds"] >= ACCEPTANCE["min_tool_seeds"]
        tasks[name] = summary
    long_rows = [r for r in rows if r.get("phase") == "long"]
    long_summary = quality_summary(long_rows, ACCEPTANCE["min_long_seeds"])
    long_summary["sample_gate"] &= len(
        {r["seed"] for r in long_rows if r.get("score") is not None}
    ) >= ACCEPTANCE["min_long_seeds"] and all(
        r.get("context_evidence", {}).get("fully_exercised") for r in long_rows
    )
    sample_gate = (
        all(task["sample_gate"] for task in tasks.values()) and long_summary["sample_gate"]
    )
    tool_overall = quality_summary(
        [r for r in rows if r.get("phase") == "tools"],
        len(tasks) * ACCEPTANCE["min_tool_seeds"],
    )
    long_fact_pass = long_summary["sample_gate"] and all(
        set(row.get("fact_hits", {})) == {"alpha", "bravo", "charlie"}
        and all(value is True for value in row["fact_hits"].values())
        if "fact_hits" in row
        else row.get("score") == 1.0
        for row in long_rows
    )
    required = ("evidence_qa", "missing_evidence", "untrusted_evidence")
    quality_pass = sample_gate and (
        tool_overall["mean_score"] >= ACCEPTANCE["tool_success_rate"]
        and all(tasks[name]["mean_score"] == 1 for name in required)
        and long_fact_pass
    )
    warm = [
        r.get("ttft_s") if r.get("load_duration") is not None else None
        for r in rows
        if r.get("phase") == "tools"
        and (r.get("load_duration") is None or r["load_duration"] < 1e9)
    ]
    filled = [r.get("ttft_s") for r in long_rows]
    decode = [
        step.get("decode_tps")
        for r in rows
        for step in r.get("steps", [])
        if (step.get("eval_count") or 0) >= 16
    ]

    def bounded(values, bound, *, minimum=False):
        if not values or any(value is None for value in values):
            return None
        return min(values) >= bound if minimum else max(values) <= bound

    performance = {
        "warm_ttft_pass": bounded(warm, ACCEPTANCE["warm_ttft_s"]),
        "filled_ttft_pass": bounded(filled, ACCEPTANCE["filled_64k_ttft_s"]),
        "decode_pass": bounded(decode, ACCEPTANCE["decode_tps"], minimum=True),
        "task_duration_pass": bounded(
            [r.get("elapsed_s") for r in rows if r.get("phase") == "tools"],
            ACCEPTANCE["task_timeout_s"],
        ),
        "gpu_reserve_pass": bounded(
            [
                r["gpu_before"]["total_mib"] - r["gpu_peak_mib"]
                if (r.get("gpu_before") or {}).get("total_mib") is not None
                and r.get("gpu_peak_mib") is not None
                else None
                for r in rows
            ],
            ACCEPTANCE["gpu_reserve_mib"],
            minimum=True,
        ),
    }
    return {
        "tasks": tasks,
        "long": long_summary,
        "long_fact_pass": long_fact_pass,
        "tool_overall": tool_overall,
        "sample_gate": sample_gate,
        "native_quality_pass": quality_pass,
        "performance": performance,
        "native_interactive_pass": quality_pass
        and all(value is True for value in performance.values()),
        "deployment_recommendation": "requires_separate_shared_rag_and_opencode_evidence",
    }
