"""Load JSON or YAML evaluation cases and append reviewed candidates to golden datasets."""

from __future__ import annotations

import json
from dataclasses import fields
from pathlib import Path
from typing import Any

from agent.eval.types import EvalCase
from utils.log_utils import log

DEFAULT_DATASET_PATH = "data/eval/golden.yaml"


def _case_from_dict(raw: dict[str, Any]) -> EvalCase:
    """Apply EvalCase defaults to absent fields and normalize legacy collection values."""
    values = {f.name: raw[f.name] for f in fields(EvalCase) if f.name in raw}
    for key in (
        "expected_sections",
        "expected_keywords",
        "expected_context_ids",
        "answer_assertions",
        "tags",
    ):
        values[key] = list(values.get(key) or [])
    values["expected_min_sources"] = int(values.get("expected_min_sources") or 0)
    values["reference_answer"] = values.get("reference_answer") or ""
    return EvalCase(**values)


def load_dataset(path: str | None = None) -> list[EvalCase]:
    """Load YAML/JSON cases by ID, using the last row for a duplicate ID."""
    path = path or DEFAULT_DATASET_PATH
    p = Path(path)
    if not p.exists():
        log.warning(f"Eval dataset not found: {path}")
        return []

    text = p.read_text(encoding="utf-8")
    suffix = p.suffix.lower()

    if suffix in (".yaml", ".yml"):
        try:
            import yaml  # pyyaml is a project dependency
        except ImportError:  # pragma: no cover - dependency guard
            raise RuntimeError(
                "pyyaml is required to load YAML eval datasets; install it or use a JSON dataset."
            )
        data = yaml.safe_load(text)
    elif suffix == ".json":
        data = json.loads(text)
    else:
        raise ValueError(f"Unsupported dataset format: {suffix}")

    cases_raw = data.get("cases", []) if isinstance(data, dict) else data
    if not isinstance(cases_raw, list):
        raise ValueError(f"Dataset {path} must contain a top-level 'cases' list")

    seen = {}
    for raw in cases_raw:
        if isinstance(raw, dict):
            case = _case_from_dict(raw)
            seen[case.id or case.query] = case
    cases = list(seen.values())
    log.info(f"Loaded {len(cases)} eval cases from {path}")
    return cases


def append_cases(path: str, new_cases: list[EvalCase]) -> int:
    """Rewrite the single cases mapping, preserving existing order and appending new IDs."""
    existing = load_dataset(path)
    seen = {c.id for c in existing if c.id}
    to_add = [c for c in new_cases if c.id and c.id not in seen]
    if not to_add:
        return 0

    import yaml

    def _to_dict(c: EvalCase) -> dict[str, Any]:
        d = {f.name: getattr(c, f.name) for f in fields(EvalCase)}
        if context_ids := d.pop("expected_context_ids"):
            d["expected_context_ids"] = context_ids
        return d

    # Preserve existing order, then append new cases.
    all_dicts = [_to_dict(c) for c in existing] + [_to_dict(c) for c in to_add]
    p = Path(path)
    with p.open("w", encoding="utf-8") as f:
        yaml.dump(
            {"cases": all_dicts},
            f,
            allow_unicode=True,
            default_flow_style=False,
            sort_keys=False,
        )

    log.info(f"Appended {len(to_add)} cases to {path}")
    return len(to_add)
