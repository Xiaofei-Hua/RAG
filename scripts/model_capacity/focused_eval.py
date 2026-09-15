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
from scripts.model_capacity.focused_backend import LoadGate, requires_load_gate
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
PROFILES = (
    "legacy",
    "p0",
    "p1",
    "p2",
    "p3",
    "p4",
    "p5",
    "p6",
    "p7",
    "p8",
    "p9",
    "p10",
    "p11",
    "p12",
    "p13",
    "g0",
    "g1",
    "g2",
    "g3",
)


def profile_policy(name):
    if name not in PROFILES:
        raise ValueError("unknown evaluation profile")
    if name in ("g2", "g3", "p8", "p9", "p10", "p11", "p12"):
        policy = POLICY + (
            "引用约定：文档展示行前方括号内的DOC-编号是来源编号，方括号不属于编号；"
            "工具JSON返回的source或sources中的裸DOC-编号同样是合法来源。"
            "PHM档案序号、设备号、型号和版本号不能代替来源编号。"
            "用户要求source时使用单个字符串，仅当题目明确允许时使用null；"
            "要求sources时才使用字符串数组，覆盖要求的证据角色并遵守指定顺序。"
            "保留题目要求的字段名和类型。"
            "核对目标实体、事实值和引用后即结束推理，输出最终JSON，不重复自我检查。"
        )
        if name in ("p10", "p11", "p12"):
            policy += (
                "工具阶段约定：需要实际查询的任务，在拿到所需工具回包前，应发起工具调用并等待结果。"
                "最终JSON字段要求仅约束证据齐全后的最终回答，不约束工具调用本身；"
                "不得用历史档案或假设值代替当前工具结果。证据足够后直接输出最终JSON。"
            )
        return policy
    if name not in ("p5", "p6", "p7", "p13"):
        return POLICY
    return POLICY + (
        "引用约定：文档行前方括号内的DOC-编号才是来源编号，方括号不属于编号。"
        "PHM档案序号、设备号、型号和版本号不能代替来源编号。"
        "sources须覆盖问题列出的每个证据角色，并按指定顺序排列。"
        "核对目标实体、事实值和引用后即结束推理，输出最终JSON，不重复自我检查。"
    )


def profile_options(name):
    if name not in PROFILES:
        raise ValueError("unknown evaluation profile")
    options = dict(OPTIONS)
    if name != "legacy":
        options["num_predict"] = 4096
    if name in ("p1", "p5", "p7", "p8", "p9", "p10", "p11", "p12", "p13"):
        options.update(temperature=0.7, top_p=0.8)
    if name == "p3":
        options.update(temperature=0.6, presence_penalty=0.0)
    if name in ("p4", "p12", "p13"):
        options["num_predict"] = 8192
    if name in ("g0", "g1", "g2", "g3"):
        options.update(top_k=64, presence_penalty=0.0)
    return {
        "options": options,
        "thinking": name in ("p2", "p3", "p4", "p6", "p7", "p9", "p11", "p12", "p13", "g1", "g3"),
    }


def selection_evidence(phase, profile, seeds, selection):
    if phase not in ("exploration", "holdout", "protocol"):
        raise ValueError("unknown evaluation phase")
    if phase != "holdout":
        if selection is not None:
            raise ValueError("selection is only valid for holdout")
        return None
    if selection is None:
        raise ValueError("holdout requires a frozen selection record")
    raw = selection.read_bytes()
    record = json.loads(raw)
    exposed = record.get("exposed_seeds")
    if (
        record.get("phase") != "selection"
        or record.get("profile") != profile
        or not isinstance(exposed, list)
        or any(type(seed) is not int for seed in exposed)
        or set(seeds) & set(exposed)
    ):
        raise ValueError("holdout selection mismatch or exposed seed")
    return {
        "path": str(selection.resolve()),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "manifest": record,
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


def execute_case(
    backend,
    case,
    tokenizer,
    output,
    model,
    digest,
    *,
    shared_check=None,
    profile="legacy",
    load_check=None,
):
    config = profile_options(profile)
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
        "profile": profile,
        "score": None,
        "safe_to_continue": False,
        "tool_events": [],
        "steps": [],
    }
    messages = [
        {"role": "system", "content": profile_policy(profile)},
        {"role": "user", "content": case["content"]},
    ]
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
            if load_check is not None:
                save(output / f"load-before-{step}.json", load_check())
            resident = backend.get("/api/ps")["models"]
            if not resident_verified(resident, model, digest):
                raise ValueError("model_identity_or_window_unverified")
            remaining = 180 - (time.perf_counter() - started)
            if remaining <= 0:
                raise TimeoutError("case_deadline")
            payload = {
                "model": model,
                "messages": messages,
                "think": config["thinking"],
                "keep_alive": "10m",
                "options": {**config["options"], "seed": case["seed"]},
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
            if load_check is not None:
                save(output / f"load-after-{step}.json", load_check())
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


def prepare(
    tokenizer_path,
    output,
    *,
    profile="legacy",
    lengths=None,
    seeds=None,
    phase="exploration",
    selection=None,
):
    from tokenizers import Tokenizer

    config = profile_options(profile)
    lengths = [8192, 16384, 32768, 49152, 57344] if lengths is None else lengths
    seeds = [101, 202, 303] if seeds is None else seeds
    if (
        not lengths
        or not seeds
        or any(type(n) is not int or n < 4096 or n > 57344 for n in lengths)
        or any(type(n) is not int or n < 1 for n in seeds)
        or len(set(lengths)) != len(lengths)
        or len(set(seeds)) != len(seeds)
    ):
        raise ValueError("invalid length or seed schedule")
    selected = selection_evidence(phase, profile, seeds, selection)
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    output.mkdir(parents=True, exist_ok=False)
    schedule = []
    for index, seed in enumerate(seeds):
        rotation = index % len(lengths)
        for offset, length in enumerate(lengths[rotation:] + lengths[:rotation]):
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
            "base_scenarios": len(seeds) * len(KINDS),
            "cases": len(schedule),
            "profile": profile,
            "phase": phase,
            "seeds": seeds,
            "lengths": lengths,
            "selection": selected,
            "tokenizer_sha256": hashlib.sha256(tokenizer_path.read_bytes()).hexdigest(),
            **config,
            "policy_sha256": hashlib.sha256(profile_policy(profile).encode()).hexdigest(),
            "effective_policy": profile_policy(profile),
            "tool_schema_sha256": hashlib.sha256(
                json.dumps(TOOLS, ensure_ascii=False).encode()
            ).hexdigest(),
        },
    )


def run(corpus, output, tokenizer_path, base_url, model, shared_proof=None, backend_proof=None):
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    corpus_manifest = json.loads((corpus / "manifest.json").read_text())
    profile = corpus_manifest.get("profile", "legacy")
    config = profile_options(profile)
    if (
        corpus_manifest.get("options") != config["options"]
        or corpus_manifest.get("thinking") is not config["thinking"]
        or corpus_manifest.get("policy_sha256")
        != hashlib.sha256(profile_policy(profile).encode()).hexdigest()
        or corpus_manifest.get("effective_policy", profile_policy(profile))
        != profile_policy(profile)
        or corpus_manifest.get("tool_schema_sha256")
        != hashlib.sha256(json.dumps(TOOLS, ensure_ascii=False).encode()).hexdigest()
    ):
        raise ValueError("frozen_protocol_mismatch")
    selected = corpus_manifest.get("selection")
    if (
        selection_evidence(
            corpus_manifest.get("phase", "exploration"),
            profile,
            corpus_manifest.get("seeds", []),
            Path(selected["path"]) if selected else None,
        )
        != selected
    ):
        raise ValueError("frozen_selection_changed")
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
    digest, owned, completed, load_gate = None, False, [], None
    manifest = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "profile": profile,
        **config,
        "corpus_manifest": corpus_manifest,
        "git_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "resource_scenario": "prewarmed_shared_rag" if shared_proof else "isolated_model",
        "shared_proof_sha256": hashlib.sha256(shared_proof.read_bytes()).hexdigest()
        if shared_proof
        else None,
        "backend_proof_sha256": hashlib.sha256(backend_proof.read_bytes()).hexdigest()
        if backend_proof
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
        "focused_backend.py",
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
        version = preflight["server"].get("version", "")
        if requires_load_gate(version) and backend_proof is None:
            raise ValueError("backend_load_proof_required")
        load_gate = LoadGate(backend_proof, base_url, version) if backend_proof else None
        if load_gate:
            save(output / "backend-proof.json", json.loads(backend_proof.read_text()))
            save(output / "backend-owner.json", load_gate.owner)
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
                "options": {**config["options"], "num_predict": 32},
            },
            trace_path=output / "warmup.ndjson",
        )
        save(output / "warmup.json", warm)
        if not resident_verified(model_inventory(backend.get("/api/ps")), model, digest):
            raise ValueError("warmup_identity_unverified")
        verify_samples(output / "warmup.samples.json")
        if load_gate:
            save(output / "warmup-load.json", load_gate.check())
            shutil.copyfile(load_gate.log, output / "warmup-server.log")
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
                **({"profile": profile} if profile != "legacy" else {}),
                **({"shared_check": lambda: verify_shared(proof, backend.client)} if proof else {}),
                **({"load_check": load_gate.check} if load_gate else {}),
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
            if load_gate:
                load_gate.verify_owner()
            residents = model_inventory(backend.get("/api/ps"))
            tags = model_inventory(backend.get("/api/tags"))
            cleanup["before"] = residents
            if (
                owned
                and residents
                and all(r["name"] == model and r["digest"] == digest for r in residents)
                and any(r["name"] == model and r["digest"] == digest for r in tags)
            ):
                if load_gate:
                    cleanup["load_before"] = load_gate.check()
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
        except (httpx.HTTPError, ValueError, KeyError, OSError) as exc:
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
    parser.add_argument("--backend-proof", type=Path)
    parser.add_argument("--profile", choices=PROFILES)
    parser.add_argument("--lengths", type=int, nargs="+")
    parser.add_argument("--seeds", type=int, nargs="+")
    parser.add_argument("--phase", choices=["exploration", "holdout", "protocol"])
    parser.add_argument("--selection", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(
            args.tokenizer,
            args.output,
            profile=args.profile or "legacy",
            lengths=args.lengths,
            seeds=args.seeds,
            phase=args.phase or "exploration",
            selection=args.selection,
        )
    elif args.corpus is None:
        parser.error("run requires --corpus")
    elif any(
        value is not None
        for value in (
            args.profile,
            args.phase,
            args.lengths,
            args.seeds,
            args.selection,
        )
    ):
        parser.error(
            "profile/phase/lengths/seeds/selection are prepare-only; run uses the frozen corpus"
        )
    else:
        run(
            args.corpus,
            args.output,
            args.tokenizer,
            args.url,
            args.model,
            args.shared_proof,
            args.backend_proof,
        )


if __name__ == "__main__":
    main()
