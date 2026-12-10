"""Compare bounded grounding batches against explicit public-context truth labels."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def ordered_controls(case, index):
    """Balance positive/negative positions and homogeneous/mixed batch pairs."""
    schedules = ((0, 1, 2, 3), (1, 0, 3, 2), (0, 2, 1, 3), (1, 3, 0, 2))
    order = schedules[index % len(schedules)]
    return [case["claims"][position] for position in order], list(order)


def quality_counts(predictions, truth):
    return {
        "false_support": sum(p is True and not t for p, t in zip(predictions, truth)),
        "false_reject": sum(p is False and t for p, t in zip(predictions, truth)),
        "unknown": sum(p is None for p in predictions),
    }


def batch_order(sizes, index, iteration, repeats=2):
    rotations = [sizes[i:] + sizes[:i] for i in range(len(sizes))]
    schedules = rotations + [order[::-1] for order in rotations]
    return schedules[(index * repeats + iteration) % len(schedules)]


class RecordingJudge:
    def __init__(self, judge):
        self.judge = judge
        self.predictions = {}

    @property
    def available(self):
        return self.judge.available

    async def aentail(self, claim, context):
        verdict = await self.judge.aentail(claim, context)
        self.predictions[claim] = None if verdict is None else verdict.supported
        return verdict

    async def aentail_many(self, claims, context):
        verdicts = await self.judge.aentail_many(claims, context)
        self.predictions.update(
            (claim, None if verdict is None else verdict.supported)
            for claim, verdict in zip(claims, verdicts)
        )
        return verdicts


async def measure(args, root):
    from agent.eval.judge import LLMJudge, split_claims
    from agent.guardrails.grounding_guardrail import GroundingGuardrail
    from core.request_budget import RequestBudget
    from core.request_scope import bind_budget
    from scripts.acceptance_support import percentile
    from scripts.model_profile import summarize_spans

    fixture = json.loads(args.fixture.read_text())
    report = {
        "provenance": fixture["provenance"],
        "settings": {"batch_sizes": args.batch_sizes, "repeats": args.repeats},
        "limits": [
            "application caches disabled/fresh per measurement",
            "provider cache shared; order alternates",
        ],
        "rows": [],
    }
    for iteration in range(args.repeats):
        for index, case in enumerate(fixture["cases"]):
            order = batch_order(args.batch_sizes, index, iteration, args.repeats)
            controls, claim_order = ordered_controls(case, index)
            answer = "\n".join(claim["text"] for claim in controls)
            claims = split_claims(answer)
            if len(claims) != len(case["claims"]):
                raise ValueError("control claim segmentation changed")
            for size in order:
                judge = LLMJudge(cache_path=str(root / f"judge-{iteration}-{index}-{size}.db"))
                judge._get_llm().cache = False
                recording = RecordingJudge(judge)
                budget = RequestBudget(profile=True)
                started = time.perf_counter()
                try:
                    with bind_budget(budget):
                        result = await GroundingGuardrail(judge=recording, batch_size=size).acheck(
                            answer, [case["context"]]
                        )
                    elapsed = (time.perf_counter() - started) * 1000
                    predictions = [recording.predictions.get(claim) for claim in claims]
                    truth = [claim["supported"] for claim in controls]
                    report["rows"].append(
                        {
                            "source": case["source"],
                            "iteration": iteration,
                            "batch_size": size,
                            "latency_ms": elapsed,
                            "predictions": predictions,
                            "truth": truth,
                            "claim_order": claim_order,
                            "measurement_order": order,
                            **quality_counts(predictions, truth),
                            "assessment": result.to_dict(),
                            "cost": budget.snapshot(),
                            "profile": summarize_spans(budget.snapshot()),
                        }
                    )
                    print(
                        f"measured pass={iteration + 1} case={index + 1} batch={size}: {elapsed / 1000:.1f}s",
                        flush=True,
                    )
                    (root / "report.json").write_text(
                        json.dumps(report, ensure_ascii=False, indent=2)
                    )
                finally:
                    judge.close()
    report["summary"] = {}
    for size in args.batch_sizes:
        rows = [row for row in report["rows"] if row["batch_size"] == size]
        report["summary"][str(size)] = {
            "measurements": len(rows),
            "claims": sum(len(row["truth"]) for row in rows),
            **{
                key: sum(row[key] for row in rows)
                for key in ("false_support", "false_reject", "unknown")
            },
            "judge_calls": sum(
                row["cost"]["operations"].get("judge", {}).get("started", 0) for row in rows
            ),
            "p50_ms": percentile([row["latency_ms"] for row in rows], 0.5),
            "p95_ms": percentile([row["latency_ms"] for row in rows], 0.95),
        }
    (root / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixture", type=Path, default=ROOT / "tests/fixtures/grounding_public_controls.json"
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default="qwen3.5:9b")
    parser.add_argument("--batch-sizes", type=int, nargs="+", choices=[1, 2, 4], default=[1, 4, 2])
    parser.add_argument("--repeats", type=int, default=2)
    args = parser.parse_args()
    from scripts.acceptance_runtime import configure, runtime_environment
    from scripts.acceptance_support import create_run_root

    root = create_run_root(args.output)
    environment = runtime_environment(
        root,
        args.model,
        ROOT / "models/local_models/bge-m3",
        ROOT / "models/local_models/reranker/bge-reranker-v2-m3",
    )
    os.environ.clear()
    os.environ.update(environment)
    configure(root)
    asyncio.run(measure(args, root))


if __name__ == "__main__":
    main()
