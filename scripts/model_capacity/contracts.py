"""Pure evidence and scoring contracts, independent of inference availability."""

from __future__ import annotations

import json
import re


def fact_hits(text: str, expected: dict) -> dict[str, bool]:
    text = text.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*\n(.*)\n```", text, re.DOTALL)
    try:
        answer = json.loads(fenced.group(1) if fenced else text)
        if not isinstance(answer, dict):
            answer = {}
    except (ValueError, TypeError):
        answer = {}
    return {
        key: type(answer.get(key)) is type(value) and answer.get(key) == value
        for key, value in expected.items()
    }


def allocation_evidence(resident: dict, requested: int) -> dict:
    allocated = resident.get("context_length")
    total, vram = resident.get("size"), resident.get("size_vram")
    return {
        "context_allocated": allocated,
        "window_applied": allocated >= requested if isinstance(allocated, int) else None,
        "placement": ("full_gpu" if vram >= total * 0.98 else "partial_cpu")
        if total and vram is not None
        else "unknown",
    }


def context_evidence(window: int, output: int, *, expected: int | None, actual: int | None) -> dict:
    budget = window - output - 512
    if expected is None or actual is None:
        return {"fully_exercised": False, "truncation_status": "unknown", "fill_ratio": None}
    status = "confirmed" if actual < expected - 32 else "none_observed"
    ratio = expected / budget if budget > 0 else None
    return {
        "fully_exercised": status == "none_observed"
        and ratio is not None
        and 0.9 <= ratio <= 1
        and actual + output <= window,
        "truncation_status": status,
        "fill_ratio": ratio,
        "output_budget_preserved": actual + output <= window,
    }


def evaluate_answer(text: str, expected: dict) -> float:
    try:
        answer = json.loads(text.strip())
    except (ValueError, TypeError):
        return 0.0
    if not isinstance(answer, dict) or answer.keys() != expected.keys():
        return 0.0
    return float(
        all(
            type(answer[key]) is type(value) and answer[key] == value
            for key, value in expected.items()
        )
    )


def resource_conflict(residents: list[dict], owned: dict[str, str]) -> bool:
    return any(
        owned.get(row.get("name")) != row.get("digest") or row.get("name") not in owned
        for row in residents
    )


def quality_summary(rows: list[dict], required_samples: int) -> dict:
    scores = [row["score"] for row in rows if row.get("score") is not None]
    return {
        "available_samples": len(scores),
        "unavailable_samples": len(rows) - len(scores),
        "mean_score": sum(scores) / len(scores) if scores else None,
        "sample_gate": len(scores) >= required_samples and len(scores) == len(rows),
    }
