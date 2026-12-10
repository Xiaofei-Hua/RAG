"""Derive per-round context evidence without rewriting original observations."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from datetime import datetime
from pathlib import Path

from scripts.phm_system_eval.bridge import _save
from scripts.phm_system_eval.session import provider_evidence

RESULTS_DIR = Path(__file__).resolve().parents[2] / "data/phm_system_eval/analysis"


def _text(message):
    value = message.get("content", "")
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(
            p.get("text", "")
            for p in value
            if isinstance(p, dict) and isinstance(p.get("text"), str)
        )
    return ""


def analyze_case(root, path, corpus):
    raw = json.loads(path.read_text())
    manifest = raw.get("corpus", {})
    target = manifest.get("history_tokens_target", int(path.parent.name.rsplit("-", 1)[-1]))
    row = {
        k: raw.get(k)
        for k in (
            "status",
            "score",
            "report_correct",
            "model_attributed",
            "required_tools_completed",
            "completed_tools",
            "model_parameter_errors",
            "history_truncated",
            "usage_verified",
            "provider_completed",
            "max_actual_input_tokens",
            "gpu_peak_mib",
            "gpu_reserve_mib",
            "resource_gate",
            "context_allocated",
            "placement",
            "elapsed_s",
            "oracle_canary_leaked",
            "summary_messages",
            "pruned_tool_count",
        )
    }
    row.update(
        history_tokens_target=target,
        history_tokens_measured=manifest.get("history_tokens_measured"),
        source=str(path.relative_to(root)),
        seed=manifest.get("seed"),
        full_system_verified=raw.get("full_system_verified") is True
        and raw.get("evidence_kind") == "real_opencode_phm_live"
        and raw.get("live_chain", {}).get("verified") is True,
        rounds=[],
    )
    requests = []
    for reference in raw.get("provider_record_paths", []):
        record_path = root / reference
        record = json.loads(record_path.read_text())
        request_path = record_path.parent / "request.json"
        if (
            raw.get("session_id")
            and record.get("session_id") == raw["session_id"]
            and request_path.exists()
        ):
            requests.append((record, json.loads(request_path.read_text())))
    requests.sort(key=lambda pair: pair[0]["timestamp"])
    corpus_path = corpus / path.parent.name / "workspace"
    histories = [(corpus_path / f"history-{i}.txt").read_text() for i in (1, 2, 3)]
    for index, original in enumerate(raw.get("rounds", []), 1):
        probe = json.loads((path.parent / f"round-{index}-probe.json").read_text())
        user = next(
            (
                m
                for m in probe.get("messages", [])
                if m.get("info", {}).get("id") == probe.get("user_id")
            ),
            {},
        )
        prompt = "\n".join(
            p.get("text", "") for p in user.get("parts", []) if p.get("type") == "text"
        )
        started = user.get("info", {}).get("time", {}).get("created")
        ends = [
            m["info"]["time"]["completed"]
            for m in probe.get("messages", [])
            if m.get("info", {}).get("parentID") == probe.get("user_id")
            and m["info"].get("role") == "assistant"
            and not m["info"].get("summary")
            and m["info"].get("finish") not in (None, "tool-calls", "tool_calls", "unknown")
            and type(m["info"].get("time", {}).get("completed")) is int
        ]
        ended = max(ends) if ends else None
        window_known = type(started) is int and ended is not None and started <= ended
        matched = []
        for record, request in requests:
            try:
                timestamp = datetime.fromisoformat(record["timestamp"]).timestamp() * 1000
            except (ValueError, TypeError, KeyError):
                continue
            last_user = next(
                (m for m in reversed(request.get("messages", [])) if m.get("role") == "user"), {}
            )
            if (
                window_known
                and started <= timestamp <= ended
                and prompt
                and prompt == _text(last_user)
            ):
                matched.append((record, request))
        fact_hits = original.get("fact_hits", {})
        evidence = {
            "round": index,
            "status": probe["status"],
            "fact_hits": fact_hits,
            "strict_passed": original.get("strict_passed"),
            "request_match_method": "owned_session_turn_window_exact_last_user",
            "request_time_window_ms": [started, ended] if window_known else None,
            "matching_provider_requests": len(matched),
            "history_tokens_cumulative": sum(manifest.get("history_part_tokens", [])[:index]),
            "probe_actual_input_tokens": None,
            "original_history_parts_present": None,
            "tools_disabled_verified": None,
        }
        if matched:
            record, request = matched[-1]
            whole = "\n".join(_text(m) for m in request.get("messages", []))
            evidence.update(
                probe_actual_input_tokens=record.get("input_tokens"),
                original_history_parts_present=[h in whole for h in histories[:index]],
                tools_disabled_verified=all(not r.get("tools") for _, r in matched),
                **provider_evidence([r for r, _ in matched], raw.get("configured_context", 65536)),
            )
        row["rounds"].append(evidence)
    row["final_probe"] = next((r for r in row["rounds"] if r["round"] == 3), None)
    return row


def summarize_gradient(rows, required_samples=3):
    result = []
    for context in sorted({row["history_tokens_target"] for row in rows}):
        group = [r for r in rows if r["history_tokens_target"] == context]
        seeds = [r["seed"] for r in group if type(r.get("seed")) is int]
        independent = {}
        for row in group:
            if type(row.get("seed")) is int:
                independent.setdefault(row["seed"], row)
        facts = [
            v
            for r in independent.values()
            for v in (r.get("final_probe") or {}).get("fact_hits", {}).values()
        ]
        inputs = [
            r["max_actual_input_tokens"]
            for r in group
            if type(r.get("max_actual_input_tokens")) is int
        ]
        peaks = [r["gpu_peak_mib"] for r in group if type(r.get("gpu_peak_mib")) is int]
        reserves = [r["gpu_reserve_mib"] for r in group if type(r.get("gpu_reserve_mib")) is int]
        elapsed = [r["elapsed_s"] for r in group if type(r.get("elapsed_s")) in (int, float)]
        result.append(
            {
                "history_tokens_target": context,
                "samples": len(group),
                "unique_seeds": len(set(seeds)),
                "duplicate_samples": len(seeds) - len(set(seeds)),
                "unknown_seed_samples": len(group) - len(seeds),
                "missing_samples": max(0, required_samples - len(set(seeds))),
                "business_passed": sum(r.get("score") == 1 for r in group),
                "business_failed": sum(r.get("score") == 0 for r in group),
                "business_unavailable": sum(r.get("score") is None for r in group),
                "report_correct": sum(r.get("report_correct") is True for r in group),
                "report_scored": sum(type(r.get("report_correct")) is bool for r in group),
                "report_unknown": sum(type(r.get("report_correct")) is not bool for r in group),
                "final_probe_fact_hits": sum(v is True for v in facts),
                "fact_sample_policy": "first_observation_per_known_seed",
                "final_probe_fact_scored": sum(type(v) is bool for v in facts),
                "final_probe_expected_facts": required_samples * 3,
                "final_probe_fact_unknown": max(
                    0, required_samples * 3 - sum(type(v) is bool for v in facts)
                ),
                "final_probe_missing_cases": sum(not r.get("final_probe") for r in group),
                "summary_cases": sum(bool(r.get("summary_messages")) for r in group),
                "truncated_cases": sum(r.get("history_truncated") is True for r in group),
                "truncation_unknown_cases": sum(r.get("history_truncated") is None for r in group),
                "max_actual_input_tokens": max(inputs) if inputs else None,
                "gpu_peak_mib": max(peaks) if peaks else None,
                "gpu_min_reserve_mib": min(reserves) if reserves else None,
                "elapsed_median_s": statistics.median(elapsed) if elapsed else None,
                "full_system_verified_cases": sum(
                    r.get("full_system_verified") is True for r in group
                ),
                "full_system_verified": len(set(seeds)) >= required_samples
                and all(r.get("full_system_verified") is True for r in group),
            }
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--series", default="canonical", choices=["canonical", "baseline"])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    cases = [
        analyze_case(args.run_root, p, args.corpus)
        for p in sorted((args.run_root / "cases" / args.series).glob("*/result.json"))
    ]
    summary = summarize_gradient(cases)
    _save(args.output / "cases.json", cases)
    _save(args.output / "summary.json", summary)
    if summary:
        with (args.output / "summary.csv").open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(summary[0]))
            writer.writeheader()
            writer.writerows(summary)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
