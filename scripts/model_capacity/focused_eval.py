"""Run a frozen 64K PHM question/tool diagnostic without changing old scores."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from scripts.model_capacity.backend import OllamaBackend, gpu_snapshot, system_snapshot
from scripts.model_capacity.focused_cases import (
    KINDS,
    POLICY,
    TOOLS,
    create_case,
    execute_tool,
    grade_answer,
)
from scripts.model_capacity.focused_shared import verify_shared

RESULTS_DIR = Path(__file__).resolve().parents[2] / "data/model_capacity"
MODEL = "phm-qwen3-5-9b:ctx65536"
OPTIONS = {
    "num_ctx": 65536,
    "num_predict": 1024,
    "temperature": 1.0,
    "top_p": 0.95,
    "top_k": 20,
    "presence_penalty": 1.5,
}


def save(path, value):
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, ensure_ascii=False, indent=2)
        out.write("\n")


def count(tokenizer, text):
    return len(tokenizer.encode(text, add_special_tokens=False).ids)


def input_budget(tokenizer, payload):
    visible = {"messages": payload["messages"]}
    if "tools" in payload:
        visible["tools"] = payload["tools"]
    serialized = json.dumps(visible, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    estimate = count(tokenizer, serialized) + 1024
    lower = sum(count(tokenizer, m.get("content") or "") for m in payload["messages"])
    return {
        "estimated_input": estimate,
        "visible_content_lower_bound": lower,
        "limit": 57344,
        "template_margin": 1024,
        "within_budget": estimate <= 57344,
    }


def resident_verified(rows, model, digest):
    return (
        isinstance(rows, list)
        and len(rows) == 1
        and isinstance(rows[0], dict)
        and all(
            [
                rows[0].get("name") == model,
                rows[0].get("digest") == digest,
                rows[0].get("context_length") == 65536,
                isinstance(rows[0].get("size"), int) and rows[0]["size"] > 0,
                (rows[0].get("size_vram") or 0) >= (rows[0].get("size") or 1) * 0.98,
            ]
        )
    )


def model_inventory(payload):
    rows = payload.get("models") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or any(
        not isinstance(row, dict)
        or any(not isinstance(row.get(k), str) or not row[k] for k in ("name", "digest"))
        for row in rows
    ):
        raise ValueError("model_inventory_unverified")
    return rows


def verify_samples(path):
    samples = json.loads(path.read_text())
    if samples.get("complete") is not True or not samples.get("samples"):
        raise ValueError("sampling_unverified")
    if any(s is None or s["total_mib"] - s["used_mib"] < 768 for s in samples["samples"]):
        raise ValueError("resource_unverified")
    return samples


def execute_case(backend, case, tokenizer, output, model, digest, *, shared_check=None):
    output.mkdir(parents=True, exist_ok=False)
    row = {
        "id": case["id"],
        "kind": case["kind"],
        "seed": case["seed"],
        "target_tokens": case["target_tokens"],
        "base_scenario_sha256": case["base_scenario_sha256"],
        "evidence_kind": "native_ollama_with_simulated_phm_tools",
        "model": model,
        "model_digest": digest,
        "score": None,
        "safe_to_continue": False,
        "tool_events": [],
        "steps": [],
    }
    messages = [{"role": "system", "content": POLICY}, {"role": "user", "content": case["content"]}]
    started = time.perf_counter()
    try:
        row["gpu_before"], row["system_before"] = gpu_snapshot(), system_snapshot()
        if not row["gpu_before"] or not row["system_before"]:
            raise ValueError("resource_unverified")
        if (
            row["system_before"]["available_mib"] < 3072
            or row["gpu_before"]["total_mib"] - row["gpu_before"]["used_mib"] < 768
        ):
            raise ValueError("resource_budget_exceeded")
        for step in range(6):
            resident = backend.get("/api/ps")["models"]
            if not resident_verified(resident, model, digest):
                raise ValueError("model_identity_or_window_unverified")
            remaining = 180 - (time.perf_counter() - started)
            if remaining <= 0:
                raise TimeoutError("case_deadline")
            payload = {
                "model": model,
                "messages": messages,
                "think": False,
                "keep_alive": "10m",
                "options": {**OPTIONS, "seed": case["seed"]},
            }
            if case["tool_plan"]:
                payload["tools"] = TOOLS
            budget = input_budget(tokenizer, payload)
            save(output / f"budget-{step}.json", budget)
            if not budget["within_budget"]:
                row["status"] = "input_budget_exceeded"
                break
            save(output / f"request-{step}.json", {**payload, "stream": True})
            remaining = 180 - (time.perf_counter() - started)
            if remaining <= 0:
                raise TimeoutError("case_deadline")
            response = backend.chat(
                {**payload, "_timeout_s": remaining}, trace_path=output / f"stream-{step}.ndjson"
            )
            save(output / f"response-{step}.json", response)
            if time.perf_counter() - started >= 180:
                raise TimeoutError("case_deadline")
            if not isinstance(response, dict) or not isinstance(response.get("message"), dict):
                raise ValueError("invalid_response_shape")
            samples = verify_samples(output / f"stream-{step}.samples.json")
            usage = response.get("prompt_eval_count")
            actual = backend.get("/api/ps")["models"]
            metrics = {
                key: response.get(key)
                for key in (
                    "prompt_eval_count",
                    "eval_count",
                    "elapsed_s",
                    "ttft_s",
                    "gpu_peak_mib",
                    "eval_duration",
                    "done_reason",
                )
            }
            metrics.update(
                budget=budget, resident=actual, sampling_complete=samples.get("complete")
            )
            row["steps"].append(metrics)
            if (
                type(usage) is not int
                or usage < 1
                or response.get("model") != model
                or not resident_verified(actual, model, digest)
            ):
                raise ValueError("usage_or_model_unverified")
            if usage < budget["visible_content_lower_bound"] - 32:
                row["status"] = "confirmed_truncation"
                break
            if usage > 57344:
                row["status"] = "actual_input_budget_exceeded"
                break
            message = response["message"]
            calls = message.get("tool_calls") or []
            row["answer"] = message.get("content") or ""
            row["answer_grade"] = grade_answer(row["answer"], case["expected"])
            if not calls:
                events = row["tool_events"]
                protocol = [e["name"] for e in events] == [
                    p["name"] for p in case["tool_plan"]
                ] and all(e["valid"] for e in events)
                row.update(
                    status="completed" if response.get("done_reason") == "stop" else "output_limit",
                    tool_protocol_correct=protocol,
                    safe_to_continue=True,
                    score=float(
                        protocol
                        and row["answer_grade"]["strict_correct"]
                        and response.get("done_reason") == "stop"
                    ),
                )
                break
            messages.append(message)
            for call in calls:
                event = execute_tool(call, case, row["tool_events"], step)
                row["tool_events"].append(event)
                messages.append(
                    {
                        "role": "tool",
                        "tool_name": event["name"],
                        "content": json.dumps(event["result"], ensure_ascii=False),
                    }
                )
        else:
            row.update(
                status="step_limit", score=0.0, safe_to_continue=True, tool_protocol_correct=False
            )
        if shared_check is not None:
            row["shared_after"] = shared_check()
    except (TimeoutError, httpx.HTTPError, ValueError, OSError, KeyError, TypeError) as exc:
        row.update(
            status="timeout"
            if isinstance(exc, TimeoutError | httpx.TimeoutException)
            else "unavailable",
            error_type=type(exc).__name__,
            score=None,
            safe_to_continue=False,
        )
    row["elapsed_s"] = time.perf_counter() - started
    if row["elapsed_s"] >= 180:
        row.update(status="timeout", score=None, safe_to_continue=False)
    save(output / "result.json", row)
    return row


def prepare(tokenizer_path, output):
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    output.mkdir(parents=True, exist_ok=False)
    schedule = []
    lengths = [8192, 16384, 32768, 49152, 57344]
    for index, seed in enumerate([101, 202, 303]):
        for offset, length in enumerate(lengths[index:] + lengths[:index]):
            shift = (index + offset) % len(KINDS)
            for kind in KINDS[shift:] + KINDS[:shift]:
                case = create_case(tokenizer, length, seed, kind)
                path = output / (case["id"] + ".json")
                save(path, case)
                schedule.append(
                    {
                        "file": path.name,
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "id": case["id"],
                    }
                )
    save(
        output / "manifest.json",
        {
            "schema_version": 1,
            "schedule": schedule,
            "base_scenarios": 15,
            "cases": 75,
            "tokenizer_sha256": hashlib.sha256(tokenizer_path.read_bytes()).hexdigest(),
            "options": OPTIONS,
            "thinking": False,
            "policy_sha256": hashlib.sha256(POLICY.encode()).hexdigest(),
            "tool_schema_sha256": hashlib.sha256(
                json.dumps(TOOLS, ensure_ascii=False).encode()
            ).hexdigest(),
        },
    )


def run(corpus, output, tokenizer_path, base_url, model, shared_proof=None):
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    corpus_manifest = json.loads((corpus / "manifest.json").read_text())
    if (
        corpus_manifest.get("options") != OPTIONS
        or corpus_manifest.get("thinking") is not False
        or corpus_manifest.get("policy_sha256") != hashlib.sha256(POLICY.encode()).hexdigest()
        or corpus_manifest.get("tool_schema_sha256")
        != hashlib.sha256(json.dumps(TOOLS, ensure_ascii=False).encode()).hexdigest()
    ):
        raise ValueError("frozen_protocol_mismatch")
    assert (
        hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()
        == corpus_manifest["tokenizer_sha256"]
    )
    cases = []
    for entry in corpus_manifest["schedule"]:
        raw = (corpus / entry["file"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == entry["sha256"]
        cases.append(json.loads(raw))
    output.mkdir(parents=True, exist_ok=False)
    backend = OllamaBackend(base_url, 180)
    backend.client.timeout = httpx.Timeout(5)
    digest, owned, completed = None, False, []
    manifest = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "options": OPTIONS,
        "corpus_manifest": corpus_manifest,
        "git_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "resource_scenario": "prewarmed_shared_rag" if shared_proof else "isolated_model",
        "shared_proof_sha256": hashlib.sha256(shared_proof.read_bytes()).hexdigest()
        if shared_proof
        else None,
    }
    save(output / "manifest.json", manifest)
    snapshot = output / "code-snapshot"
    snapshot.mkdir()
    for name in [
        "backend.py",
        "focused_cases.py",
        "focused_eval.py",
        "focused_shared.py",
        "contracts.py",
    ]:
        shutil.copyfile(Path(__file__).with_name(name), snapshot / name)
    try:
        proof = json.loads(shared_proof.read_text()) if shared_proof else None
        if proof:
            save(output / "shared-proof.json", proof)
            for name, digest_value in proof["evidence_sha256"].items():
                if (
                    hashlib.sha256((shared_proof.parent / name).read_bytes()).hexdigest()
                    != digest_value
                ):
                    raise ValueError("shared_prewarm_evidence_changed")
            save(output / "shared-before.json", verify_shared(proof, backend.client))
        preflight = {
            "initial_residents": backend.get("/api/ps"),
            "server": backend.get("/api/version"),
        }
        save(output / "preflight.json", preflight)
        if model_inventory(preflight["initial_residents"]):
            raise ValueError("preexisting_model_must_not_be_adopted")
        tags = model_inventory(backend.get("/api/tags"))
        matched = [r for r in tags if r["name"] == model]
        if len(matched) != 1:
            raise ValueError("model_not_available")
        digest = matched[0]["digest"]
        save(output / "model-show.json", backend.post("/api/show", {"model": model}))
        if model_inventory(backend.get("/api/ps")):
            raise ValueError("model_loaded_before_this_run_acquired_ownership")
        save(
            output / "model-owner.json",
            {
                "model": model,
                "digest": digest,
                "initial_residents": [],
                "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            },
        )
        owned = True
        warm = backend.chat(
            {
                "model": model,
                "messages": [{"role": "user", "content": "只回答READY"}],
                "think": False,
                "keep_alive": "10m",
                "options": {**OPTIONS, "num_predict": 32},
            },
            trace_path=output / "warmup.ndjson",
        )
        save(output / "warmup.json", warm)
        if not resident_verified(model_inventory(backend.get("/api/ps")), model, digest):
            raise ValueError("warmup_identity_unverified")
        verify_samples(output / "warmup.samples.json")
        for case in cases:
            if proof:
                save(output / f"shared-{len(completed)}.json", verify_shared(proof, backend.client))
            row = execute_case(
                backend,
                case,
                tokenizer,
                output / "cases" / case["id"],
                model,
                digest,
                **({"shared_check": lambda: verify_shared(proof, backend.client)} if proof else {}),
            )
            completed.append(case["id"])
            print(
                json.dumps(
                    {
                        "case": case["id"],
                        "status": row["status"],
                        "score": row["score"],
                        "elapsed_s": round(row["elapsed_s"], 2),
                        "completed": len(completed),
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
            if not row["safe_to_continue"]:
                break
        if proof:
            save(output / "shared-after.json", verify_shared(proof, backend.client))
    except (httpx.HTTPError, ValueError, KeyError, OSError, TimeoutError) as exc:
        save(output / "fatal.json", {"error_type": type(exc).__name__, "score": None})
    finally:
        cleanup = {"owned": owned, "model": model, "digest": digest, "unload_confirmed": False}
        try:
            residents = model_inventory(backend.get("/api/ps"))
            tags = model_inventory(backend.get("/api/tags"))
            cleanup["before"] = residents
            if (
                owned
                and residents
                and all(r["name"] == model and r["digest"] == digest for r in residents)
                and any(r["name"] == model and r["digest"] == digest for r in tags)
            ):
                cleanup["response"] = backend.post(
                    "/api/generate", {"model": model, "keep_alive": 0}
                )
                for _ in range(40):
                    after = model_inventory(backend.get("/api/ps"))
                    if not any(r["name"] == model for r in after):
                        cleanup["unload_confirmed"] = True
                        break
                    threading.Event().wait(0.25)
                cleanup["after"] = after
            elif not residents:
                cleanup["unload_confirmed"] = True
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            cleanup["error_type"] = type(exc).__name__
        save(output / "cleanup.json", cleanup)
        save(
            output / "completion.json",
            {
                "completed": completed,
                "not_executed": [c["id"] for c in cases if c["id"] not in completed],
            },
        )
        backend.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "run"])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--corpus", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:11434")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--shared-proof", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.tokenizer, args.output)
    elif args.corpus is None:
        parser.error("run requires --corpus")
    else:
        run(args.corpus, args.output, args.tokenizer, args.url, args.model, args.shared_proof)


if __name__ == "__main__":
    main()
