"""Derive bounded tool views from verified observations, without diagnostic truth."""

from __future__ import annotations

import copy
import math

from scripts.phm_system_eval.live_contracts import normalize_series, rows_digest, validate_inference


def public_evidence(record, binding, view, raw_sha256):
    if view not in ("raw", "compact"):
        raise ValueError("unknown evidence view")
    public = copy.deepcopy(record)
    public["raw_evidence_sha256"] = raw_sha256
    if view == "compact":
        public["view"] = "compact-v1"
        if public["available"]:
            public["summary"] = compact_evidence(record, binding)
        public.pop("raw_response", None)
    if "proof" in public:
        public["proof"] = {
            k: v
            for k, v in public["proof"].items()
            if k not in ("rows", "http_evidence", "result", "before", "after")
        }
    for key in ("identity_before", "identity_after"):
        if key in public:
            public[key] = {
                k: v
                for k, v in public[key].items()
                if k in ("source_sha", "effective_files_sha256")
            }
    return public


def statistics(values):
    if not values or any(type(v) not in (float, int) or not math.isfinite(v) for v in values):
        raise ValueError("unknown numeric evidence")
    mean = math.fsum(values) / len(values)
    if not math.isfinite(mean):
        raise ValueError("non-finite aggregate")
    return {"min": min(values), "max": max(values), "mean": mean}


def compact_evidence(row, entry):
    raw, name, context = row["raw_response"], row["tool"], row["context"]
    if name == "phm_timeseries":
        rows = row["proof"]["rows"]
        if not isinstance(rows, list) or not rows:
            raise ValueError("missing verified rows")
        normalized = normalize_series(raw, start=rows[0][0], end=rows[-1][0], count=len(rows))
        if normalized != rows or rows_digest(normalized) != row["proof"]["input_rows_sha256"]:
            raise ValueError("summary input differs from verified database rows")
        if (
            not isinstance(context.get("unit"), str)
            or not context["unit"]
            or context.get("time_unit") != "milliseconds"
        ):
            raise ValueError("unknown sensor units")
        return {
            "parameter": raw["data"]["parameters"][0]["name"],
            "unit": context["unit"],
            "time_unit": context["time_unit"],
            "row_count": len(rows),
            "start_time_ms": rows[0][0],
            "end_time_ms": rows[-1][0],
            **statistics([r[1] for r in rows]),
        }
    if name == "phm_algorithm":
        result, count = row["proof"]["result"], context["input_row_count"]
        if not validate_inference(result, count):
            raise ValueError("unknown or incomplete algorithm output")
        return {
            "output_row_count": count,
            "batches": [
                {
                    "row_count": len(batch["ids"]),
                    "loss": batch["loss"],
                    "output_statistics": statistics([values[0] for values in batch["outputs"]]),
                }
                for batch in result
            ],
        }
    if name == "phm_task":
        tasks = [
            task
            for task in raw["tasks"]
            if isinstance(task, dict)
            and type(task.get("task_id")) is int
            and task["task_id"] == entry["task_id"]
        ]
        if len(tasks) != 1 or any(
            tasks[0].get(key) != expected
            for key, expected in (
                ("work_dir", row["workspace"]),
                ("aircraft_id", row["arguments"]["aircraft_number"]),
                ("instance_id", context["instance_id"]),
            )
        ):
            raise ValueError("registered task identity differs from business evidence")
        return {"task": tasks[0]}
    if name == "phm_device":
        devices = [
            device
            for device in raw["data"]
            if isinstance(device, dict)
            and device.get("aircraftNumber") == row["arguments"]["aircraft_number"]
        ]
        if not devices:
            raise ValueError("missing target device")
        return {"devices": devices}
    raise ValueError("unsupported compact tool")
