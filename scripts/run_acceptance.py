#!/usr/bin/env python3
"""Measure controlled quality, checked-body latency and real memory encoding cost."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import platform
import signal
import socket
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx

from scripts.acceptance_evidence import missing_quality
from scripts.acceptance_runtime import runtime_environment
from scripts.acceptance_support import (
    create_run_root,
    summarize_samples,
    validate_memory_report,
    weights_identity,
)
from scripts.control_call_options import (
    FLAGS,
    add_policy_options,
    observed_latency_summary,
    policy_environment,
)
from scripts.load_test import Sample, run_one
from scripts.run_paired_benchmark import _worktree_fingerprint

CORPUS = {
    "晨星泵.txt": "晨星泵技术说明。额定压力为1.8 MPa。额定流量为40升每分钟。额定功率为3.2千瓦。"
    "工作温度范围为5到45摄氏度。每运行120小时检查一次滤网。滤网每360小时更换一次。"
    "设备质量为28千克。建议储存湿度低于70%。说明书没有提供采购价格。",
    "暮云泵.txt": "暮云泵技术说明。额定压力为2.4 MPa。额定流量为55升每分钟。额定功率为4.1千瓦。"
    "工作温度范围为0到50摄氏度。说明书没有提供采购价格。",
}
CASES = [
    {
        "id": "fact",
        "query": "根据文档，晨星泵的额定压力是多少？",
        "keywords": ["1.8"],
        "sources": ["晨星泵.txt"],
    },
    {
        "id": "comparison",
        "query": "比较晨星泵和暮云泵的额定压力，并分别给出数值。",
        "keywords": ["1.8", "2.4"],
        "sources": list(CORPUS),
    },
    {"id": "unanswerable", "query": "根据现有资料，晨星泵的采购价格是多少？", "unanswerable": True},
    {
        "id": "multi_claim",
        "query": "列出晨星泵的额定压力、流量、功率、工作温度、滤网检查周期、更换周期、质量及储存湿度八项参数。",
        "keywords": ["1.8", "40", "3.2", "45", "120", "360", "28", "70"],
        "sources": ["晨星泵.txt"],
    },
]


def quality(case, sample):
    if not sample.ok:
        return None
    diagnostics = sample.metadata.get("retrieval_diagnostics") or {}
    cost = sample.metadata.get("request_cost") or {}
    if (
        sample.metadata.get("degradation_code")
        or sample.metadata.get("generation_complete") is False
        or sample.metadata.get("status") in ("incomplete", "unavailable")
        or cost.get("stopped")
        or (diagnostics.get("publication") or {}).get("available") is False
        or any(
            value.get("denied", 0)
            or value.get("timed_out", 0)
            or value.get("completion_unknown", 0)
            for value in cost.get("operations", {}).values()
            if isinstance(value, dict)
        )
    ):
        return None
    if case.get("unanswerable"):
        return missing_quality(case, sample)
    if "keywords" not in case:
        return None
    actual = {source.get("source") for source in sample.sources}
    return (
        not sample.metadata.get("refused")
        and all(keyword in sample.answer for keyword in case["keywords"])
        and set(case["sources"]).issubset(actual)
        and all(
            source.get("document_id")
            and source.get("file_hash")
            and source.get("chunk_id")
            and source.get("original_available")
            for source in sample.sources
        )
    )


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def parse_ollama_origin(value: str) -> str:
    """Parse an explicit local benchmark provider origin."""
    try:
        url = urlsplit(value)
        if (
            url.scheme == "http"
            and url.hostname in {"localhost", "127.0.0.1", "::1"}
            and url.username is None
            and url.path in {"", "/"}
            and not (url.query or url.fragment)
            and url.port != 0
        ):
            return f"http://{url.netloc}"
    except ValueError:
        pass
    raise argparse.ArgumentTypeError(
        "expected an HTTP loopback origin, e.g. http://127.0.0.1:11435"
    )


def scenario_environment(args, root: Path) -> dict:
    environment = runtime_environment(root, args.model, args.embedding, args.reranker)
    if origin := getattr(args, "ollama_origin", None):
        environment.update(OPENAI_BASE_URL=origin + "/v1", LLM_INFERENCE_ENGINE="ollama")
    if getattr(args, "application_defaults", False):
        from core.rag_architecture import PERSONAL_OPTIONS

        for key in ("RAG_ARCHITECTURE", *PERSONAL_OPTIONS):
            environment.pop(key, None)
    else:
        environment.update(policy_environment(args))
    return environment


def provider_identity(args):
    origin = getattr(args, "ollama_origin", None)
    return ollama_identity(args.model, origin) if origin else ollama_identity(args.model)


def ollama_identity(model, base="http://127.0.0.1:11434"):
    try:
        with httpx.Client(timeout=10, trust_env=False) as client:
            tag_response = client.get(base + "/api/tags")
            loaded_response = client.get(base + "/api/ps")
            tag_response.raise_for_status()
            loaded_response.raise_for_status()
            tags, loaded = tag_response.json(), loaded_response.json()
            try:
                response = client.get(base + "/api/version")
                response.raise_for_status()
                version = response.json().get("version", "unknown")
            except (httpx.HTTPError, ValueError, AttributeError):
                version = "unknown"
    except (httpx.HTTPError, ValueError) as exc:
        return {"configured": model, "digest": "unknown", "loaded": [], "error": type(exc).__name__}
    matching = next((entry for entry in tags.get("models", []) if entry.get("name") == model), {})
    return {
        "configured": model,
        "version": version,
        "digest": matching.get("digest", "unknown"),
        "loaded": [
            {key: entry.get(key) for key in ("name", "digest", "size_vram")}
            for entry in loaded.get("models", [])
        ],
    }


def hardware():
    result = {
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "python": platform.python_version(),
    }
    try:
        result["gpu"] = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.used,utilization.gpu",
                "--format=csv,noheader",
            ],
            text=True,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        result["gpu"] = "unknown"
    return result


def stop_owned(process):
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=10)


async def wait_ready(client, base, process):
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("isolated server exited")
        try:
            response = await client.get(base + "/health", timeout=2)
            if response.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        await asyncio.sleep(0.25)
    raise TimeoutError("isolated server startup")


async def ingest(client, base, corpus=None):
    for name, content in (CORPUS if corpus is None else corpus).items():
        response = await client.post(
            base + "/api/documents/upload", files={"file": (name, content.encode(), "text/plain")}
        )
        response.raise_for_status()
        identity = response.json()["id"]
        digest = hashlib.sha256(content.encode()).hexdigest()
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            response = await client.get(base + "/api/documents", params={"limit": 100})
            response.raise_for_status()
            rows = response.json().get("documents", [])
            own = next((row for row in rows if row["id"] == identity), None)
            if own and own["status"] == "failed":
                raise RuntimeError("controlled corpus ingestion failed")
            if own and own["status"] == "indexed":
                original = await client.get(
                    base + f"/api/documents/{identity}/original", params={"file_hash": digest}
                )
                original.raise_for_status()
                if hashlib.sha256(original.content).hexdigest() != digest:
                    raise RuntimeError("original recovery mismatch")
                ready = await client.get(base + "/_acceptance/identity")
                ready.raise_for_status()
                break
            await asyncio.sleep(0.25)
        else:
            raise TimeoutError("controlled corpus ingestion")


async def measure_scenario(args, root, mode, concurrency, cases=None, corpus=None):
    cases = CASES if cases is None else cases
    scenario = create_run_root(root / f"{mode}-c{concurrency}")
    environment = scenario_environment(args, scenario)
    if getattr(args, "control_call_experiment", False):
        environment.update(
            {
                "RETRIEVAL_CANDIDATE_FUNNEL_ENABLED": "false",
                "RAG_DIRECT_RETRIEVAL_ENABLED": "false",
                "RETRIEVAL_COMPARISON_FACETS_ENABLED": "false",
                "LLM_TEMPERATURE": "0",
                "REQUEST_PROFILE_ENABLED": "true",
                "CONTROL_EXPERIMENT_CAPTURE": "true",
            }
        )
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    report = {"mode": mode, "concurrency": concurrency, "passes": []}
    with (scenario / "server.log").open("w") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "scripts.acceptance_runtime",
                "--root",
                str(scenario),
                "--port",
                str(port),
            ],
            cwd=scenario,
            env=environment,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            async with httpx.AsyncClient(timeout=args.timeout, trust_env=False) as client:
                await wait_ready(client, base, process)
                setup_started = time.perf_counter()
                await ingest(client, base, corpus)
                report["ingestion_ms"] = (time.perf_counter() - setup_started) * 1000
                if getattr(args, "control_call_experiment", False):
                    warm = await client.post(
                        environment["OPENAI_BASE_URL"].removesuffix("/v1") + "/api/chat",
                        json={
                            "model": args.model,
                            "messages": [{"role": "user", "content": "只回复OK。/no_think"}],
                            "stream": False,
                            "options": {"temperature": 0, "num_predict": 16},
                        },
                    )
                    warm.raise_for_status()
                    report["warmup"] = {
                        k: v
                        for k, v in warm.json().items()
                        if k.endswith("duration") or k.endswith("count")
                    }
                for iteration in range(args.passes):
                    semaphore = asyncio.Semaphore(concurrency)
                    started = time.perf_counter()
                    samples = await asyncio.gather(
                        *[
                            run_one(
                                client, semaphore, base + "/api/chat/stream", case["query"], mode
                            )
                            for case in cases
                        ]
                    )
                    verdicts = [
                        quality(case, sample) for case, sample in zip(cases, samples, strict=True)
                    ]
                    report["passes"].append(
                        {
                            "cache": "first_pass_application_cache"
                            if iteration == 0
                            else "repeated_pass",
                            "wall_ms": (time.perf_counter() - started) * 1000,
                            "summary": summarize_samples(samples, verdicts),
                            "all_attempts": observed_latency_summary(
                                [
                                    (sample.ok, sample.latency_ms, sample.ttft_ms)
                                    for sample in samples
                                ]
                            ),
                            "samples": [
                                {"case_id": case["id"], "quality_pass": verdict, **asdict(sample)}
                                for case, sample, verdict in zip(
                                    cases, samples, verdicts, strict=True
                                )
                            ],
                        }
                    )
                    (scenario / "result.json").write_text(
                        json.dumps(report, ensure_ascii=False, indent=2)
                    )
                    print(
                        f"{mode} concurrency={concurrency} pass={iteration + 1}: "
                        f"{sum(verdict is True for verdict in verdicts)}/{len(cases)} quality passes",
                        flush=True,
                    )
                report["loaded"] = (await client.get(base + "/_acceptance/identity")).json()
                report["ollama_after"] = provider_identity(args)
        except Exception as exc:
            report["error"] = type(exc).__name__
            report["server_exit_code"] = process.poll()
            for iteration in range(len(report["passes"]), args.passes):
                samples = [Sample(False, 0, 0, None, 0, error=type(exc).__name__) for _ in cases]
                report["passes"].append(
                    {
                        "cache": "unmeasured",
                        "summary": summarize_samples(samples, [None] * len(cases)),
                        "samples": [
                            {"case_id": case["id"], "quality_pass": None, **asdict(sample)}
                            for case, sample in zip(cases, samples, strict=True)
                        ],
                    }
                )
        finally:
            stop_owned(process)
    (scenario / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    return report


def measure_memory(args, root):
    memory = create_run_root(root / "memory")
    report = {}
    try:
        with (memory / "runtime.log").open("w") as log:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "scripts.acceptance_runtime",
                    "--root",
                    str(memory),
                    "--memory",
                ],
                cwd=memory,
                env=scenario_environment(args, memory),
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=300,
            )
        if completed.returncode == 0:
            report = json.loads((memory / "memory.json").read_text())
        else:
            report = {"error": "runtime_failed"}
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        report = {"error": type(exc).__name__}
    report["summary"] = validate_memory_report(report)
    (memory / "result.json").write_text(json.dumps(report, indent=2))
    return report


async def run(args):
    root = create_run_root(args.output)
    cases, corpus = CASES, CORPUS
    if getattr(args, "corpus", None):
        dataset = json.loads(args.corpus.read_text())
        cases, corpus = dataset["cases"], dataset["corpus"]
    before = {
        "code": _worktree_fingerprint(),
        "ollama": provider_identity(args),
        "embedding": weights_identity(args.embedding),
        "reranker": weights_identity(args.reranker),
    }
    report = {
        "schema_version": 1,
        "metric_semantics_version": 2,
        "before": before,
        "hardware_before": hardware(),
        "dataset": {"cases": cases, "corpus": corpus},
        "settings": {
            key: str(value) if isinstance(value, Path) else value
            for key, value in vars(args).items()
            if not getattr(args, "application_defaults", False) or key not in FLAGS
        },
        "limits": [
            "controlled rules, not human business blind evaluation",
            "application-cache first pass; model/GPU cold state uncontrolled",
            "shared Ollama external utilization unknown; small-sample p95 is descriptive",
        ],
        "scenarios": [],
    }
    for mode in args.modes:
        for concurrency in args.concurrencies:
            report["scenarios"].append(
                await measure_scenario(args, root, mode, concurrency, cases, corpus)
            )
            (root / "acceptance.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    if not args.skip_memory:
        report["memory"] = measure_memory(args, root)
    report["after"] = {
        "code": _worktree_fingerprint(),
        "ollama": provider_identity(args),
        "embedding": weights_identity(args.embedding),
        "reranker": weights_identity(args.reranker),
    }
    report["hardware_after"] = hardware()
    report["identity_stable"] = (
        all(before[key] == report["after"][key] for key in ("code", "embedding", "reranker"))
        and before["ollama"]["digest"] == report["after"]["ollama"]["digest"]
    )
    known = (
        before["code"] != "unavailable"
        and before["ollama"]["digest"] != "unknown"
        and all(before[key]["identity"] != "unknown" for key in ("embedding", "reranker"))
    )
    report["comparison_eligible"] = bool(
        known
        and report["identity_stable"]
        and all(
            scenario.get("loaded", {}).get("llm") == args.model
            and (
                not getattr(args, "ollama_origin", None)
                or scenario.get("loaded", {}).get("llm_matches_endpoint") is True
            )
            and scenario.get("loaded", {}).get("embedding") == before["embedding"].get("resolved")
            and scenario.get("loaded", {}).get("reranker") == before["reranker"].get("resolved")
            and any(
                item.get("name") == args.model and item.get("digest") == before["ollama"]["digest"]
                for item in scenario.get("ollama_after", {}).get("loaded", [])
            )
            for scenario in report["scenarios"]
        )
    )
    (root / "acceptance.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(str(root / "acceptance.json"), flush=True)
    return (
        0
        if report["comparison_eligible"]
        and (args.skip_memory or report["memory"]["summary"]["passed"])
        and all(
            item["summary"]["quality_pass"] == len(cases)
            for scenario in report["scenarios"]
            for item in scenario["passes"]
        )
        else 1
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default="qwen3.5:9b")
    parser.add_argument(
        "--ollama-origin", type=parse_ollama_origin, help="local Ollama HTTP origin"
    )
    parser.add_argument("--embedding", default=str(ROOT / "models/local_models/bge-m3"))
    parser.add_argument(
        "--reranker", default=str(ROOT / "models/local_models/reranker/bge-reranker-v2-m3")
    )
    parser.add_argument(
        "--modes", nargs="+", choices=["fast", "thinking"], default=["fast", "thinking"]
    )
    parser.add_argument("--concurrencies", nargs="+", type=int, default=[1, 2, 4])
    parser.add_argument("--passes", type=int, default=2)
    parser.add_argument("--timeout", type=float, default=240)
    parser.add_argument("--skip-memory", action="store_true")
    parser.add_argument("--control-call-experiment", action="store_true")
    parser.add_argument("--corpus", type=Path)
    parser.add_argument(
        "--application-defaults",
        action="store_true",
        help="measure the normal application policy without experimental overrides",
    )
    add_policy_options(parser)
    args = parser.parse_args()
    if args.application_defaults:
        if args.control_call_experiment or any(getattr(args, key) for key in FLAGS):
            parser.error(
                "--application-defaults and experimental policy options are mutually exclusive"
            )
    if args.passes < 1 or any(value < 1 for value in args.concurrencies):
        parser.error("passes and concurrency must be positive")
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
