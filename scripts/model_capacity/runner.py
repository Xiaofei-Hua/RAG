"""Run bounded allocation, filled-context and simulated-tool experiments."""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from scripts.model_capacity.backend import gpu_snapshot, system_snapshot
from scripts.model_capacity.cases import STRICT_POLICY, TOOLS, long_case, task_cases, tool_result
from scripts.model_capacity.contracts import (
    allocation_evidence,
    context_evidence,
    evaluate_answer,
    fact_hits,
    resource_conflict,
)

RESULTS_DIR = Path(__file__).resolve().parents[2] / "data" / "model_capacity"
ACCEPTANCE = {
    "schema_version": 1,
    "min_tool_seeds": 5,
    "min_long_seeds": 3,
    "tool_success_rate": 0.9,
    "long_fact_success_rate": 1.0,
    "warm_ttft_s": 30,
    "filled_64k_ttft_s": 120,
    "decode_tps": 15,
    "task_timeout_s": 180,
    "request_timeout_s": 300,
    "gpu_reserve_mib": 768,
    "ram_reserve_mib": 3072,
}


def _failure(exc: Exception) -> str:
    if isinstance(exc, TimeoutError | httpx.TimeoutException):
        return "timeout"
    if isinstance(exc, httpx.HTTPStatusError):
        if exc.response.status_code == 404:
            return "not_available"
        if any(
            s in exc.response.text.lower() for s in ("out of memory", "not enough", "requires more")
        ):
            return "resource_exhausted"
        return "http_error"
    return "inference_error"


def _metrics(response: dict) -> dict:
    values = {
        key: response.get(key)
        for key in (
            "elapsed_s",
            "ttft_s",
            "gpu_peak_mib",
            "load_duration",
            "prompt_eval_count",
            "prompt_eval_duration",
            "eval_count",
            "eval_duration",
            "done_reason",
        )
    }
    for name, count, duration in [
        ("prefill_tps", "prompt_eval_count", "prompt_eval_duration"),
        ("decode_tps", "eval_count", "eval_duration"),
    ]:
        values[name] = (
            response[count] * 1e9 / response[duration]
            if response.get(duration) and response.get(count)
            else None
        )
    return values


def _execute(
    backend,
    model: str,
    window: int,
    case: dict,
    seed: int,
    thinking: bool,
    temperature: float,
    *,
    policy: str = "baseline",
) -> dict:
    messages = [{"role": "user", "content": case["content"]}]
    if policy == "strict":
        messages.insert(0, {"role": "system", "content": STRICT_POLICY})
    tool_events, responses = [], []
    started = time.perf_counter()
    budget = ACCEPTANCE["task_timeout_s"] if "task" in case else ACCEPTANCE["request_timeout_s"]
    for step_index in range(6):
        if time.perf_counter() - started > budget:
            raise TimeoutError("task_budget")
        payload = {
            "model": model,
            "messages": messages,
            "think": thinking,
            "keep_alive": "10m",
            "_timeout_s": budget - (time.perf_counter() - started),
            "options": {
                "num_ctx": window,
                "num_predict": 2048 if thinking else 1024,
                "temperature": temperature,
                "seed": seed,
            },
        }
        if case.get("required"):
            payload["tools"] = TOOLS
        try:
            response = backend.chat(payload)
        except TimeoutError as exc:
            if hasattr(exc, "metrics"):
                exc.metrics["elapsed_s"] = time.perf_counter() - started
                if responses:
                    exc.metrics["ttft_s"] = responses[0].get("ttft_s")
                peaks = [r.get("gpu_peak_mib") for r in [*responses, exc.metrics]]
                exc.metrics["gpu_peak_mib"] = max((p for p in peaks if p is not None), default=None)
            raise
        responses.append(response)
        message = response["message"]
        calls = message.get("tool_calls") or []
        if not calls:
            break
        messages.append(message)
        for call in calls:
            result, valid = tool_result(call, case)
            name = call.get("function", {}).get("name", "unknown")
            tool_events.append(
                {
                    "name": name,
                    "step": step_index,
                    "arguments": call.get("function", {}).get("arguments"),
                    "valid": valid,
                    "result": result,
                }
            )
            messages.append({"role": "tool", "tool_name": name, "content": result})
    answer = responses[-1]["message"].get("content", "")
    score = evaluate_answer(answer, case["expected"]) if "expected" in case else None
    if case.get("required") and (
        [event["name"] for event in tool_events] != case["required"]
        or not all(event["valid"] for event in tool_events)
    ):
        score = 0.0
    if case.get("task") == "dependent_tools" and len(tool_events) == 2:
        if tool_events[0]["step"] == tool_events[1]["step"]:
            score = 0.0
    metrics = _metrics(responses[0])
    peaks = [r["gpu_peak_mib"] for r in responses if r.get("gpu_peak_mib") is not None]
    return {
        **metrics,
        "elapsed_s": time.perf_counter() - started,
        "gpu_peak_mib": max(peaks) if peaks else None,
        "score": score,
        "answer": answer,
        "tool_events": tool_events,
        "steps": [_metrics(r) for r in responses],
        "generation_complete": not bool(responses[-1]["message"].get("tool_calls")),
        "prompt_sha256": hashlib.sha256(case["content"].encode()).hexdigest(),
    }


def run_matrix(
    backend,
    models: list[str],
    contexts: list[int],
    output: Path,
    *,
    phases: list[str],
    seeds: list[int],
    tokenizer=None,
    tokenizer_sha256: str | None = None,
    thinking: bool = False,
    temperature: float = 0.0,
    policy: str = "baseline",
    scenario: str = "isolated",
) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    owned = {}
    manifest = {
        "acceptance": ACCEPTANCE,
        "models": models,
        "contexts": contexts,
        "phases": phases,
        "seeds": seeds,
        "thinking": thinking,
        "temperature": temperature,
        "policy": policy,
        "scenario": scenario,
        "system_prompt_sha256": hashlib.sha256(STRICT_POLICY.encode()).hexdigest()
        if policy == "strict"
        else None,
        "tokenizer_sha256": tokenizer_sha256,
        "mode": "existing-daemon",
        "gpu_before": gpu_snapshot(),
        "server": backend.get("/api/version"),
    }
    try:
        manifest["git_sha"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip()
    except (OSError, subprocess.SubprocessError):
        manifest["git_sha"] = None
    manifest["code_sha256"] = hashlib.sha256(
        b"".join(p.read_bytes() for p in sorted(Path(__file__).parent.glob("*.py")))
    ).hexdigest()
    manifest_text = json.dumps(manifest, ensure_ascii=False, indent=2)
    manifest_hash = hashlib.sha256(manifest_text.encode()).hexdigest()
    with output.open("x", encoding="utf-8") as destination:
        output.with_suffix(".manifest.json").write_text(manifest_text, encoding="utf-8")
        try:
            for model in models:
                for window in contexts:
                    for phase in phases:
                        for seed in seeds[:1] if phase == "allocation" else seeds:
                            reserve = min(8192, window // 4)
                            if phase == "long" and tokenizer is not None:
                                cases = [long_case(tokenizer, window - reserve - 512, seed)]
                            elif phase == "tools":
                                cases = task_cases(seed)
                            else:
                                cases = [{"content": "只回答 READY。"}]
                            for case in cases:
                                row = {
                                    "schema_version": 1,
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                    "manifest_sha256": manifest_hash,
                                    "model": model,
                                    "context_requested": window,
                                    "phase": phase,
                                    "task": case.get("task", phase),
                                    "seed": seed,
                                    "evidence_kind": "simulated_tools"
                                    if phase == "tools"
                                    else "ollama_direct",
                                    "score": None,
                                    "policy": policy,
                                    "scenario": scenario,
                                    "gpu_peak_mib": None,
                                    "output_reserve": reserve,
                                }
                                try:
                                    residents = backend.get("/api/ps").get("models", [])
                                    row["residents_before"] = residents
                                    row["gpu_before"] = gpu_snapshot()
                                    row["system_before"] = system_snapshot()
                                    if resource_conflict(residents, owned):
                                        row["status"] = "resource_busy"
                                    elif row["system_before"] is None:
                                        row["status"] = "resource_unverified"
                                    elif (
                                        row["system_before"]["available_mib"]
                                        < ACCEPTANCE["ram_reserve_mib"]
                                    ):
                                        row["status"] = "ram_reserve_insufficient"
                                    elif phase == "long" and tokenizer is None:
                                        row["status"] = "tokenizer_unavailable"
                                    else:
                                        for resident in residents:
                                            previous = resident.get("name")
                                            if previous != model and owned.get(
                                                previous
                                            ) == resident.get("digest"):
                                                backend.post(
                                                    "/api/generate",
                                                    {"model": previous, "keep_alive": 0},
                                                )
                                                owned.pop(previous, None)
                                        for tag in backend.get("/api/tags").get("models", []):
                                            if tag.get("name") == model:
                                                owned.setdefault(model, tag["digest"])
                                        row["model_digest"] = owned.get(model)
                                        details = backend.post("/api/show", {"model": model})
                                        row["model_details"] = details.get("details")
                                        row["model_info"] = details.get("model_info")
                                        row.update(
                                            _execute(
                                                backend,
                                                model,
                                                window,
                                                case,
                                                seed,
                                                thinking,
                                                temperature,
                                                policy=policy,
                                            )
                                        )
                                        residents_after = backend.get("/api/ps").get("models", [])
                                        row["residents_after"] = residents_after
                                        for resident in residents_after:
                                            if resident.get("name") == model and resident.get(
                                                "digest"
                                            ) == owned.get(model):
                                                row.update(allocation_evidence(resident, window))
                                        row["status"] = "task_failed" if row["score"] == 0 else "ok"
                                        if (
                                            phase == "allocation"
                                            and row.get("window_applied") is not True
                                        ):
                                            row["status"] = "allocation_unverified"
                                        if resource_conflict(residents_after, owned):
                                            row.update(status="contaminated", score=None)
                                        if phase == "long":
                                            row["fact_hits"] = fact_hits(
                                                row.get("answer", ""), case["expected"]
                                            )
                                            row["format_score"] = row["score"]
                                            row["expected_content_tokens"] = case["expected_tokens"]
                                            row["context_evidence"] = context_evidence(
                                                window,
                                                reserve,
                                                expected=case["expected_tokens"],
                                                actual=row.get("prompt_eval_count"),
                                            )
                                            if not row["context_evidence"]["fully_exercised"]:
                                                row.update(status="context_unverified", score=None)
                                except Exception as exc:
                                    row.update(
                                        status=_failure(exc),
                                        score=None,
                                        exception_type=type(exc).__name__,
                                    )
                                    if hasattr(exc, "metrics"):
                                        row.update(exc.metrics)
                                destination.write(json.dumps(row, ensure_ascii=False) + "\n")
                                destination.flush()
                                print(
                                    json.dumps(
                                        {
                                            key: row.get(key)
                                            for key in (
                                                "model",
                                                "context_requested",
                                                "task",
                                                "seed",
                                                "status",
                                                "score",
                                                "elapsed_s",
                                                "gpu_peak_mib",
                                            )
                                        }
                                    ),
                                    flush=True,
                                )
        finally:
            try:
                for resident in backend.get("/api/ps").get("models", []):
                    name = resident.get("name")
                    if name in owned and owned[name] == resident.get("digest"):
                        backend.post("/api/generate", {"model": name, "keep_alive": 0})
            except (httpx.HTTPError, TimeoutError, ValueError, OSError):
                pass
