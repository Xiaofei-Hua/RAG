"""Pure report and isolation helpers shared by real acceptance measurements."""

from __future__ import annotations

import hashlib
from pathlib import Path

from scripts.load_test import percentile


def create_run_root(path: Path) -> Path:
    path = path.resolve()
    if path.exists():
        raise ValueError("acceptance root already exists")
    path.mkdir(parents=True)
    return path


def validate_paths(root: Path, paths: dict) -> None:
    root = root.resolve()
    for name, path in paths.items():
        if not Path(path).resolve().is_relative_to(root):
            raise ValueError(f"effective path outside acceptance root: {name}")


def summarize_samples(samples, verdicts) -> dict:
    if len(samples) != len(verdicts):
        raise ValueError("every attempted sample requires a quality outcome")
    successful = [sample for sample in samples if sample.ok]
    known = [
        value
        for sample, value in zip(samples, verdicts, strict=True)
        if sample.ok and type(value) is bool
    ]
    passed = sum(known)

    def distribution(values):
        return {"p50": percentile(values, 0.5), "p95": percentile(values, 0.95)}

    return {
        "attempted": len(samples),
        "succeeded": len(successful),
        "failed": len(samples) - len(successful),
        "quality_evaluable": len(known),
        "quality_pass": passed,
        "unknown": len(samples) - len(known),
        "quality_pass_rate_all": passed / len(samples) if samples else None,
        "quality_pass_rate_evaluable": passed / len(known) if known else None,
        "latency_ms": distribution([sample.latency_ms for sample in successful]),
        "client_checked_body_ms": distribution(
            [sample.ttft_ms for sample in successful if sample.ttft_ms is not None]
        ),
    }


def weights_identity(path: str) -> dict:
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        return {"configured": path, "identity": "unknown"}
    digest = hashlib.sha256()
    files = [
        item
        for item in root.rglob("*")
        if item.is_file()
        and item.suffix in {".safetensors", ".bin", ".pt", ".json", ".txt", ".model"}
    ]
    weights = [item for item in files if item.suffix in {".safetensors", ".bin"}]
    if not weights:
        return {"configured": path, "identity": "unknown"}
    for item in sorted(files):
        digest.update(str(item.relative_to(root)).encode() + b"\0")
        with item.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
    return {
        "configured": path,
        "resolved": str(root),
        "identity": digest.hexdigest(),
        "weight_files": len(weights),
    }


def validate_memory_report(report: dict) -> dict:
    rows = report.get("samples", [])
    evaluated = passed = 0
    for count in (0, 50, 500):
        for cache in ("document_vectors_cold", "document_vectors_warm"):
            matches = [
                row for row in rows if row.get("count") == count and row.get("cache") == cache
            ]
            if len(matches) != 1 or any(
                type(matches[0].get(key)) is not int
                for key in ("returned", "documents_encoded", "queries_encoded")
            ):
                continue
            row = matches[0]
            evaluated += 1
            passed += (
                row["returned"] == min(count, 5)
                and row["queries_encoded"] == (1 if count else 0)
                and row["documents_encoded"] == (count if cache.endswith("cold") else 0)
            )
    return {
        "attempted": 6,
        "evaluable": evaluated,
        "unknown": 6 - evaluated,
        "successful": passed,
        "failed": evaluated - passed,
        "passed": passed == 6,
    }
