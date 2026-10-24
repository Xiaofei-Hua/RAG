"""Reproduce a CPU-only, process-isolated AB/BA exact-score reuse study."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def quality_metrics(ids: list[str], expected: list[str], top_k: int) -> dict[str, float]:
    relevant = set(expected)
    if not relevant:
        raise ValueError("Study cases require nonempty relevance labels")
    kept = ids[:top_k]
    hits = [rank for rank, key in enumerate(kept, 1) if key in relevant]
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(top_k, len(relevant)) + 1))
    return {
        "recall": len(set(kept) & relevant) / len(relevant),
        "mrr": 1 / hits[0] if hits else 0.0,
        "ndcg": sum(1 / math.log2(rank + 1) for rank in hits) / ideal,
    }


def summarize(reports: list[dict]) -> dict:
    issues, max_delta = [], 0.0
    rounds = {report["round"] for report in reports}
    if not rounds:
        issues.append("no_observations")
    for round_id in sorted(rounds):
        pair = [report for report in reports if report["round"] == round_id]
        if len(pair) != 2 or {report["capacity"] for report in pair} != {0, 2048}:
            issues.append(f"incomplete_round:{round_id}")
            continue
        control, reuse = sorted(pair, key=lambda report: report["capacity"])
        left = {(row["case"], row["phase"]): row for row in control["rows"]}
        right = {(row["case"], row["phase"]): row for row in reuse["rows"]}
        if (
            not left
            or left.keys() != right.keys()
            or any(
                len(mapping) != len(report["rows"])
                for mapping, report in [(left, control), (right, reuse)]
            )
        ):
            issues.append(f"incomplete_rows:{round_id}")
        for key in left.keys() & right.keys():
            a, b = left[key], right[key]
            if any(a[field] != b[field] for field in ("ids", "documents", "state", "quality")):
                issues.append(f"output_changed:{round_id}:{key}")
            if len(a["scores"]) != len(b["scores"]) or len(a["scores"]) != len(a["ids"]):
                issues.append(f"score_coverage:{round_id}:{key}")
                continue
            if not all(math.isfinite(score) for score in a["scores"] + b["scores"]):
                issues.append(f"invalid_score:{round_id}:{key}")
                continue
            max_delta = max(
                max_delta,
                max(
                    (
                        abs(x - y)
                        for x, y in zip(
                            a["scores"],
                            b["scores"],
                        )
                    ),
                    default=0.0,
                ),
            )
    phases = {}
    for capacity in (0, 2048):
        rows = [
            row for report in reports if report["capacity"] == capacity for row in report["rows"]
        ]
        phases[str(capacity)] = {}
        for phase in sorted({row["phase"] for row in rows}):
            group = [row for row in rows if row["phase"] == phase]
            timings = sorted(row["elapsed_ms"] for row in group)
            phases[str(capacity)][phase] = {
                "samples": len(group),
                "p50_ms": statistics.median(timings),
                "p95_ms": timings[math.ceil(0.95 * len(timings)) - 1],
                "predicted_pairs": sum(row["predicted_pairs"] for row in group),
                "quality": {
                    key: statistics.mean(row["quality"][key] for row in group)
                    for key in ("recall", "mrr", "ndcg")
                },
            }
    cold_ratio = None
    if all({"cold", "warm", "overlap"} <= set(phases[str(size)]) for size in (0, 2048)):
        cold_ratio = phases["2048"]["cold"]["p50_ms"] / max(phases["0"]["cold"]["p50_ms"], 1e-9)
        if cold_ratio > 1.05:
            issues.append("cold_median_regression_over_5_percent")
        if any(
            phases["2048"][phase]["predicted_pairs"] >= phases["0"][phase]["predicted_pairs"]
            for phase in ("warm", "overlap")
        ):
            issues.append("no_repeat_work_reduction")
    else:
        issues.append("missing_required_phases")
    if max_delta > 1e-4:
        issues.append("score_delta_over_1e-4")
    return {
        "promotion_gate_passed": not issues,
        "issues": issues,
        "max_abs_logit_delta": max_delta,
        "cold_median_ratio": cold_ratio,
        "phases": phases,
    }


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _document_fingerprint(document) -> str:
    value = {
        "id": document.id,
        "text": document.page_content,
        "metadata": {key: item for key, item in document.metadata.items() if key != "rerank_score"},
    }
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def run_worker(args) -> dict:
    import torch
    import yaml
    from langchain_core.documents import Document

    from core.retrieval.corrective import evaluate_evidence
    from core.retrieval.planner import safe_default_plan
    from core.retrieval.reranker import Reranker, RerankerConfig

    torch.set_num_threads(args.threads)
    cases = yaml.safe_load(args.dataset.read_text(encoding="utf-8"))["cases"]
    chunks = yaml.safe_load(args.corpus.read_text(encoding="utf-8"))["chunks"]
    if not cases or len(chunks) < 2:
        raise ValueError("Study requires queries and at least two corpus chunks")
    documents = [
        Document(
            id=chunk["id"],
            page_content=chunk["text"],
            metadata={
                "source": chunk["source"],
                "title": chunk.get("title", ""),
                "score": 0.02,
            },
        )
        for chunk in chunks
    ]
    reranker = Reranker(
        RerankerConfig(
            model_path=str(args.model),
            device="cpu",
            batch_size=4,
            score_cache_size=args.capacity,
        )
    )
    start = time.perf_counter()
    if not reranker.load():
        raise RuntimeError("Local model could not load; inspect worker log")
    load_ms = (time.perf_counter() - start) * 1000
    original_predict, predicted_pairs = reranker._model.predict, 0

    def counted(pairs, **kwargs):
        nonlocal predicted_pairs
        predicted_pairs += len(pairs)
        return original_predict(pairs, **kwargs)

    reranker._model.predict = counted
    rows = []

    def measure(case, phase, candidates, query=None):
        before = predicted_pairs
        start = time.perf_counter()
        output = reranker.rerank(query or case["query"], candidates, top_k=len(candidates))
        elapsed = (time.perf_counter() - start) * 1000
        if len(output) != len(candidates) or not all(
            doc.metadata.get("rerank_applied") for doc in output
        ):
            raise RuntimeError("Scoring degraded; this cannot count as a valid speed observation")
        ids = [doc.id for doc in output]
        rows.append(
            {
                "case": case["id"],
                "phase": phase,
                "elapsed_ms": elapsed,
                "predicted_pairs": predicted_pairs - before,
                "ids": ids,
                "scores": [doc.metadata["rerank_score"] for doc in output],
                "documents": [_document_fingerprint(doc) for doc in output],
                "state": evaluate_evidence(
                    output[: args.top_k], safe_default_plan(), retry_index=1
                ).state.value,
                "quality": quality_metrics(ids, case["expected_context_ids"], args.top_k),
            }
        )

    measure(cases[0], "first_batch", documents)
    for case in cases:
        reranker.clear_score_cache()
        measure(case, "cold", documents)
        measure(case, "warm", documents)
        reranker.clear_score_cache()
        measure(case, "seed", documents[: len(documents) // 2])
        measure(case, "overlap", documents)
        updated = [doc.model_copy(deep=True) for doc in documents]
        updated[-1].metadata["index_text"] = updated[-1].page_content + "\nUpdated index context."
        measure(case, "text_update", updated)
        measure(case, "query_change", updated, case["query"] + " Please use the provided evidence.")
    return {"round": args.round, "capacity": args.capacity, "load_ms": load_ms, "rows": rows}


def study_environment(threads: int) -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        CUDA_VISIBLE_DEVICES="",
        OMP_NUM_THREADS=str(threads),
        MKL_NUM_THREADS=str(threads),
        TOKENIZERS_PARALLELISM="false",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        EMBEDDING_PROVIDER="api",
        MILVUS_SPARSE_INDEX="false",
    )
    return env


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", type=Path, required=True, help="Prepared local CrossEncoder directory"
    )
    parser.add_argument(
        "--dataset", type=Path, default=root / "data/benchmark/builtin_general.yaml"
    )
    parser.add_argument("--corpus", type=Path)
    parser.add_argument(
        "--output", type=Path, required=True, help="New directory for immutable run artifacts"
    )
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--capacity", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--round", type=int, default=0, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.model, args.dataset = args.model.resolve(), args.dataset.resolve()
    args.corpus = (
        args.corpus or args.dataset.with_name(args.dataset.stem + "_corpus.yaml")
    ).resolve()
    if not args.model.is_dir() or not args.dataset.is_file() or not args.corpus.is_file():
        parser.error("Model and dataset must already exist locally")
    if not (1 <= args.threads <= 16 and 2 <= args.repeats <= 20 and 1 <= args.top_k <= 200):
        parser.error("threads=1..16, repeats=2..20 and top-k=1..200 required")
    os.environ.update(study_environment(args.threads))
    if args.worker:
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(run_worker(args), stream, indent=2, ensure_ascii=False, allow_nan=False)
        return
    args.output.mkdir(parents=True, exist_ok=False)
    reports = []
    for round_id in range(args.repeats):
        for capacity in (0, 2048) if round_id % 2 == 0 else (2048, 0):
            name = f"round-{round_id}-cache-{capacity}"
            output = args.output / f"{name}.json"
            command = [
                sys.executable,
                str(Path(__file__).resolve()),
                "--worker",
                "--model",
                str(args.model),
                "--dataset",
                str(args.dataset),
                "--corpus",
                str(args.corpus),
                "--output",
                str(output),
                "--threads",
                str(args.threads),
                "--top-k",
                str(args.top_k),
                "--round",
                str(round_id),
                "--capacity",
                str(capacity),
            ]
            with (args.output / f"{name}.log").open("x", encoding="utf-8") as log:
                subprocess.run(
                    command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900
                )
            reports.append(json.loads(output.read_text(encoding="utf-8")))
            print(f"completed {name}", flush=True)
    result = summarize(reports)
    result["provenance"] = {
        "at_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "device": "cpu",
        "threads": args.threads,
        "top_k": args.top_k,
        "repeats": args.repeats,
        "schedule": "AB/BA alternating fresh processes",
        "packages": {
            name: importlib.metadata.version(name) for name in ("torch", "sentence-transformers")
        },
        "dataset": {str(path): _sha(path) for path in (args.dataset, args.corpus)},
        "model": {
            str(path.relative_to(args.model)): _sha(path)
            for path in sorted(args.model.rglob("*"))
            if path.is_file()
        },
        "implementation": {
            name: _sha(root / name)
            for name in (
                "core/retrieval/reranker.py",
                "scripts/run_reranker_study.py",
            )
        },
        "load_ms": [report["load_ms"] for report in reports],
        "scope": "Reranker component only; outer result cache bypassed; no GPU or end-to-end claim",
    }
    (args.output / "summary.json").write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {key: value for key, value in result.items() if key not in ("provenance", "phases")}
        )
    )


if __name__ == "__main__":
    main()
