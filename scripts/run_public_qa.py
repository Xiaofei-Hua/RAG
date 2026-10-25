"""Measure public QA quality and Thinking latency against an isolated real app."""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import time
import uuid
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx

from scripts.acceptance_runtime import runtime_environment
from scripts.acceptance_support import create_run_root, percentile
from scripts.control_call_options import (
    add_policy_options,
    observed_latency_summary,
    policy_environment,
)
from scripts.load_test import run_one
from scripts.model_profile import summarize_spans
from scripts.public_qa_metrics import score_response
from scripts.run_acceptance import free_port, hardware, ollama_identity, stop_owned, wait_ready


async def ingest_bundle(client, base, documents):
    for index, (source, document) in enumerate(documents.items(), 1):
        content = document["title"] + "\n\n" + document["text"]
        response = await client.post(
            base + "/api/documents/upload",
            files={"file": (source, content.encode(), "text/plain")},
        )
        response.raise_for_status()
        identity = response.json()["id"]
        deadline = time.monotonic() + 240
        while True:
            response = await client.get(base + "/api/documents/" + identity)
            response.raise_for_status()
            status = response.json()["status"]
            if status == "indexed":
                break
            if status == "failed" or time.monotonic() >= deadline:
                raise RuntimeError(f"ingestion failed: {source}, {status}")
            await asyncio.sleep(0.1)
        if index % 40 == 0:
            print(f"ingested {index}/{len(documents)}", flush=True)


def grounding_summary(rows):
    """Aggregate reported claims without treating absent assessments as zero."""
    reports = [
        grounding
        for row in rows
        if (grounding := row["scores"].get("grounding")) is not None
        and grounding.get("total") is not None
    ]
    totals = {
        field: sum(report[field] for report in reports) if reports else None
        for field in ("total", "judged", "unknown")
    }
    return {
        "reported_answers": len(reports),
        "unreported_answers": len(rows) - len(reports),
        **totals,
        "coverage": totals["judged"] / totals["total"] if totals["total"] else None,
    }


def summarize(rows, *, planned_cases=None, passes=1):
    groups = defaultdict(list)
    planned = Counter()
    for case in planned_cases or []:
        for name in ("all", case["dataset"], case["dataset"] + "/" + case["kind"]):
            planned[name] += passes
            groups[name]
    for row in rows:
        groups["all"].append(row)
        groups[row["dataset"]].append(row)
        groups[row["dataset"] + "/" + row["kind"]].append(row)
    result = {}
    for name, samples in groups.items():
        known = [row for row in samples if row["scores"]["available"]]
        metrics = {}
        for field in ("em", "f1", "answer_included"):
            values = [row["scores"][field] for row in known if row["scores"][field] is not None]
            metrics[field] = {
                "mean": sum(values) / len(values) if values else None,
                "measured": len(values),
            }
        for field in ("generation_evidence", "citation"):
            for metric in ("recall", "precision"):
                values = [
                    row["scores"][field][metric]
                    for row in known
                    if row["scores"][field][metric] is not None
                ]
                metrics[field + "_" + metric] = {
                    "mean": sum(values) / len(values) if values else None,
                    "measured": len(values),
                }
        costs = [row["response"].get("metadata", {}).get("request_cost") or {} for row in samples]
        latencies = [row["latency_ms"] for row in samples if row["http_ok"]]
        result[name] = {
            "all_attempts": observed_latency_summary(
                [
                    (row["http_ok"], row["latency_ms"], row.get("first_checked_body_ms"))
                    for row in samples
                ]
            ),
            "planned": planned.get(name, len(samples)),
            "observed": len(samples),
            "unmeasured": max(0, planned.get(name, len(samples)) - len(samples)),
            "scored": len(known),
            "unknown": len(samples) - len(known),
            "unknown_reasons": dict(
                Counter(
                    row["scores"].get("unavailable_reason", "unspecified")
                    for row in samples
                    if not row["scores"]["available"]
                )
            ),
            "routes": dict(
                Counter(
                    row["response"].get("metadata", {}).get("route", "unknown") for row in samples
                )
            ),
            "http_success": sum(row["http_ok"] for row in samples),
            "latency_ms": {"p50": percentile(latencies, 0.5), "p95": percentile(latencies, 0.95)},
            "model_operations": sum(cost.get("model_operations", 0) for cost in costs),
            "judge_calls": sum(
                cost.get("operations", {}).get("judge", {}).get("started", 0) for cost in costs
            ),
            "judge_cache_hits": sum(
                cost.get("operations", {}).get("judge", {}).get("cache_hits", 0) for cost in costs
            ),
            "grounding": grounding_summary(samples),
            "abstention": {
                "true_positive": sum(
                    row["scores"]["abstained"] and row["scores"]["expected_abstention"]
                    for row in known
                ),
                "false_positive": sum(
                    row["scores"]["abstained"] and not row["scores"]["expected_abstention"]
                    for row in known
                ),
                "false_negative": sum(
                    not row["scores"]["abstained"] and row["scores"]["expected_abstention"]
                    for row in known
                ),
            },
            **metrics,
        }
    return result


def rescore_report(report, bundle):
    """Recompute deterministic scores from saved model responses and receipts."""
    settings = report["settings"]
    cases = [case for case in bundle["cases"] if case["split"] == settings["split"]]
    if settings.get("limit"):
        cases = cases[: settings["limit"]]
    by_id = {case["id"]: case for case in cases}
    for row in report["rows"]:
        receipt = row.get("receipt") or {}
        row["scores"] = score_response(
            by_id[row["id"]],
            row["response"],
            receipt.get("generation_sources", []),
            scope_applied=bool(receipt),
        )
    report["scoring_version"] = "public-qa-v3-multilingual-inclusion"
    report["summary"] = summarize(report["rows"], planned_cases=cases, passes=settings["passes"])
    report["by_iteration"] = {
        str(iteration): summarize(
            [row for row in report["rows"] if row["iteration"] == iteration],
            planned_cases=cases,
        )
        for iteration in range(settings["passes"])
    }
    return report


async def run(args):
    bundle_path = args.bundle.resolve()
    bundle = json.loads(bundle_path.read_text())
    cases = [case for case in bundle["cases"] if case["split"] == args.split]
    if args.limit:
        cases = cases[: args.limit]
    root = create_run_root(args.output)
    runtime = create_run_root(root / "runtime")
    environment = runtime_environment(runtime, args.model, args.embedding, args.reranker)
    if args.reranker_device is not None:
        environment["RERANKER_DEVICE"] = args.reranker_device
    environment["GROUNDING_BATCH_SIZE"] = str(args.batch_size)
    environment["REQUEST_PROFILE_ENABLED"] = "true"
    environment["LLM_TEMPERATURE"] = "0"
    environment["RETRIEVAL_CANDIDATE_FUNNEL_ENABLED"] = "false"
    environment["RAG_DIRECT_RETRIEVAL_ENABLED"] = str(args.direct_retrieval).lower()
    environment["RETRIEVAL_COMPARISON_FACETS_ENABLED"] = str(args.comparison_facets).lower()
    environment.update(policy_environment(args))
    nltk_dir = ROOT / "data/performance-cache/nltk"
    import nltk

    nltk.data.path.insert(0, str(nltk_dir))
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    report = {
        "settings": vars(args) | {"bundle": str(bundle_path), "output": str(root)},
        "git_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "hardware": hardware(),
        "ollama_before": ollama_identity(args.model),
        "planned": len(cases) * args.passes,
        "generation_temperature": 0,
        "candidate_funnel": False,
        "rows": [],
        "limits": [
            "sampled public development corpus, not official leaderboard",
            "shared Ollama; application cache state is distinct from provider cache",
            "SSE first nonempty checked body"
            if getattr(args, "stream", False)
            else "HTTP JSON full-response latency; not streaming TTFT",
        ],
    }
    output = root / "report.json"

    def save():
        report["summary"] = summarize(report["rows"], planned_cases=cases, passes=args.passes)
        report["by_iteration"] = {
            str(iteration): summarize(
                [row for row in report["rows"] if row["iteration"] == iteration],
                planned_cases=cases,
            )
            for iteration in range(args.passes)
        }
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str))

    with (runtime / "server.log").open("w") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "scripts.public_qa_runtime",
                "--root",
                str(runtime),
                "--bundle",
                str(bundle_path),
                "--port",
                str(port),
            ],
            cwd=runtime,
            env=environment,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            async with httpx.AsyncClient(timeout=args.timeout, trust_env=False) as client:
                await wait_ready(client, base, process)
                await ingest_bundle(client, base, bundle["documents"])
                warm = await client.post(
                    "http://127.0.0.1:11434/api/chat",
                    json={
                        "model": args.model,
                        "messages": [{"role": "user", "content": "只回复OK。/no_think"}],
                        "stream": False,
                        "options": {"temperature": 0, "num_predict": 16},
                    },
                )
                warm.raise_for_status()
                report["warmup"] = {
                    key: value
                    for key, value in warm.json().items()
                    if key.endswith("duration") or key.endswith("count")
                }
                for iteration in range(args.passes):
                    semaphore = asyncio.Semaphore(args.concurrency)

                    async def one(case):
                        async with semaphore:
                            session = "public-" + uuid.uuid4().hex
                            start = time.perf_counter()
                            response, receipt, http_ok = {}, {}, False
                            first_checked_body_ms = None
                            try:
                                if getattr(args, "stream", False):
                                    sample = await run_one(
                                        client,
                                        asyncio.Semaphore(1),
                                        base + "/api/chat/stream",
                                        case["query"],
                                        "thinking",
                                        session_id=session,
                                    )
                                    latency, http_ok = sample.latency_ms, sample.ok
                                    first_checked_body_ms = sample.ttft_ms
                                    response = {
                                        "response": sample.answer,
                                        "sources": sample.sources,
                                        "metadata": sample.metadata,
                                    }
                                    if sample.error:
                                        response["error"] = sample.error
                                else:
                                    result = await client.post(
                                        base + "/api/chat",
                                        json={
                                            "message": case["query"],
                                            "mode": "thinking",
                                            "session_id": session,
                                        },
                                    )
                                    latency = (time.perf_counter() - start) * 1000
                                    result.raise_for_status()
                                    response = result.json()
                                    http_ok = isinstance(response.get("response"), str)
                                    if not http_ok:
                                        response["error"] = "missing_answer"
                                receipt_response = await client.get(
                                    base + "/_benchmark/receipt/" + session
                                )
                                receipt_response.raise_for_status()
                                receipt = receipt_response.json()
                            except Exception as exc:
                                latency = (time.perf_counter() - start) * 1000
                                response["error"] = type(exc).__name__
                            row = {
                                "id": case["id"],
                                "dataset": case["dataset"],
                                "kind": case["kind"],
                                "iteration": iteration,
                                "cache": "application_first_pass"
                                if iteration == 0
                                else "repeated_pass",
                                "http_ok": http_ok,
                                "latency_ms": latency,
                                "first_checked_body_ms": first_checked_body_ms,
                                "response": response,
                                "receipt": receipt,
                                "scores": score_response(
                                    case,
                                    response,
                                    receipt.get("generation_sources", []),
                                    scope_applied=bool(receipt),
                                ),
                                "profile": summarize_spans(
                                    response.get("metadata", {}).get("request_cost") or {}
                                ),
                            }
                            report["rows"].append(row)
                            save()
                            print(
                                f"completed {len(report['rows'])}/{report['planned']}: {case['id']} {latency / 1000:.1f}s",
                                flush=True,
                            )

                    await asyncio.gather(*(one(case) for case in cases))
                report["loaded"] = (await client.get(base + "/_acceptance/identity")).json()
        except Exception as exc:
            report["run_error"] = type(exc).__name__ + ": " + str(exc)[:200]
        finally:
            stop_owned(process)
    report["ollama_after"] = ollama_identity(args.model)
    report["unmeasured"] = report["planned"] - len(report["rows"])
    save()
    print(output, flush=True)
    return 1 if report.get("run_error") or report["unmeasured"] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bundle", type=Path, default=ROOT / "data/benchmark/public_qa/bundle.json"
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--rescore",
        type=Path,
        help="Read a saved report; write rescored JSON to --output without model calls",
    )
    parser.add_argument("--split", choices=["development", "holdout"], default="development")
    parser.add_argument("--batch-size", type=int, choices=[1, 2, 4], default=1)
    parser.add_argument("--direct-retrieval", action="store_true")
    parser.add_argument("--comparison-facets", action="store_true")
    parser.add_argument("--stream", action="store_true")
    add_policy_options(parser)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--passes", type=int, default=1)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--timeout", type=float, default=240)
    parser.add_argument("--model", default="qwen3.5:9b")
    parser.add_argument("--reranker-device", choices=("cpu", "cuda"))
    parser.add_argument("--embedding", default=str(ROOT / "models/local_models/bge-m3"))
    parser.add_argument(
        "--reranker", default=str(ROOT / "models/local_models/reranker/bge-reranker-v2-m3")
    )
    args = parser.parse_args()
    if args.concurrency < 1 or args.passes < 1:
        parser.error("concurrency and passes must be positive")
    if args.rescore:
        import nltk

        nltk.data.path.insert(0, str(ROOT / "data/performance-cache/nltk"))
        report = rescore_report(
            json.loads(args.rescore.read_text()), json.loads(args.bundle.read_text())
        )
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
