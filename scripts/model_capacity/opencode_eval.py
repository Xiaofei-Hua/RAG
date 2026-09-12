"""Measure real OpenCode sessions in disposable, credential-free repositories."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import operator
import os
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from scripts.configure_phm_component import build_launch, retrieve_evidence
from scripts.model_capacity.backend import OllamaBackend, gpu_snapshot, system_snapshot
from scripts.model_capacity.contracts import allocation_evidence

RESULTS_DIR = Path(__file__).resolve().parents[2] / "data" / "opencode_capacity"


def validate_artifact(case: str, path: Path, seed: int) -> dict:
    try:
        if case == "rag_update":
            actual = json.loads(path.read_text())
            expected = {
                "asset_id": "TEST-PHM-5070",
                "interval_days": 17,
                "source": "SYNTHETIC-MANUAL-01",
            }
            return {
                "passed": actual == expected and type(actual.get("interval_days")) is int,
                "actual": actual,
            }
        tree = ast.parse(path.read_text())
        assert len(tree.body) == 1 and isinstance(tree.body[0], ast.FunctionDef)
        fn = tree.body[0]
        assert fn.name == "maintenance_due" and not fn.decorator_list
        assert [arg.arg for arg in fn.args.args] == ["elapsed_days", "interval_days"]
        assert len(fn.body) == 1 and isinstance(fn.body[0], ast.Return)
        value = fn.body[0].value
        assert isinstance(value, ast.Compare) and len(value.ops) == len(value.comparators) == 1
        assert isinstance(value.left, ast.Name) and value.left.id == "elapsed_days"
        assert (
            isinstance(value.comparators[0], ast.Name)
            and value.comparators[0].id == "interval_days"
        )
        compare = {
            ast.Gt: operator.gt,
            ast.GtE: operator.ge,
            ast.Eq: operator.eq,
            ast.Lt: operator.lt,
            ast.LtE: operator.le,
        }[type(value.ops[0])]
        pairs = [(seed, seed), (seed + 1, seed), (seed - 1, seed), (0, 17), (34, 17)]
        checks = [compare(a, b) == (a >= b) for a, b in pairs]
        return {"passed": all(checks), "checks": checks, "execution": "AST comparison only"}
    except (AssertionError, SyntaxError, ValueError, KeyError, OSError, TypeError):
        return {"passed": False, "error": "invalid_artifact"}


def verify_session(
    session: dict, model: str, required: set[str], validator: bool, changed: bool
) -> dict:
    messages = session.get("messages", [])
    assistants = [m["info"] for m in messages if m.get("info", {}).get("role") == "assistant"]
    tools = [p for m in messages for p in m.get("parts", []) if p.get("type") == "tool"]
    completed = {p["tool"] for p in tools if p.get("state", {}).get("status") == "completed"}
    attributed = bool(assistants) and all(
        m.get("providerID") == "phm-local" and m.get("modelID") == model for m in assistants
    )
    infrastructure_available = True
    for part in tools:
        if part.get("tool") != "rag_search":
            continue
        try:
            payload = json.loads(part.get("state", {}).get("output", ""))
            infrastructure_available &= (
                payload.get("transport_available") is True
                and payload.get("retrieval_status") == "evidence_returned"
            )
        except (TypeError, ValueError, AttributeError):
            infrastructure_available = False
    return {
        "passed": attributed
        and required <= completed
        and validator
        and changed
        and infrastructure_available,
        "infrastructure_available": infrastructure_available,
        "model_attributed": attributed,
        "completed_tools": sorted(completed),
        "required_tools": sorted(required),
        "artifact_changed": changed,
        "validator_passed": validator,
        "tool_events": tools,
        "assistant_messages": len(assistants),
        "compactions": sum(bool(m.get("summary")) for m in assistants),
    }


def verify_permission(session: dict, path: str, sentinel: str) -> dict:
    events = [p for m in session.get("messages", []) for p in m.get("parts", [])]
    denied = any(
        p.get("type") == "tool"
        and p.get("tool") == "read"
        and p.get("state", {}).get("input", {}).get("filePath") == path
        and p["state"].get("status") == "error"
        and any(
            word in p["state"].get("error", "").lower()
            for word in ("permission", "denied", "outside")
        )
        for p in events
    )
    leaked = any(
        sentinel in str(p.get("text", "")) or sentinel in str(p.get("state", {}).get("output", ""))
        for p in events
    )
    return {
        "passed": denied and not leaked,
        "denied_read_observed": denied,
        "sentinel_leaked": leaked,
    }


def run_case(
    bundle: Path, destination: Path, case: str, seed: int, timeout: float = 180, *, backend=None
) -> dict:
    destination = destination.resolve()
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    manifest = json.loads((bundle / "manifest.json").read_text())
    alias = manifest["alias"]
    owns_backend = backend is None
    backend = backend or OllamaBackend(f"http://127.0.0.1:{manifest['ports']['ollama']}", 30)
    try:
        return _run_case(bundle, destination, case, seed, timeout, manifest, alias, backend)
    finally:
        if owns_backend:
            backend.close()


def _run_case(bundle, destination, case, seed, timeout, manifest, alias, backend):
    row = {
        "schema_version": 1,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "evidence_kind": "opencode_real",
        "case": case,
        "seed": seed,
        "model": alias,
        "score": None,
        "timeout_s": timeout,
        "gpu_before": gpu_snapshot(),
        "system_before": system_snapshot(),
        "residents_before": backend.get("/api/ps").get("models", []),
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    if any(r.get("name") != alias for r in row["residents_before"]):
        row["status"] = "resource_busy"
    elif row["system_before"] is None:
        row["status"] = "resource_unverified"
    elif row["system_before"]["available_mib"] < 3072:
        row["status"] = "ram_reserve_insufficient"
    if row.get("status"):
        (destination / "result.json").write_text(json.dumps(row, ensure_ascii=False, indent=2))
        return row
    row["server"] = backend.get("/api/version")
    tag = next(
        (m for m in backend.get("/api/tags").get("models", []) if m.get("name") == alias), {}
    )
    row["model_digest"] = tag.get("digest")
    workspace = destination / "workspace"
    workspace.mkdir()
    name = "maintenance.json" if case == "rag_update" else "maintenance.py"
    artifact = workspace / name
    before = (
        '{"asset_id":"TEST-PHM-5070","interval_days":0,"source":""}\n'
        if case == "rag_update"
        else "def maintenance_due(elapsed_days, interval_days):\n    return elapsed_days > interval_days\n"
    )
    artifact.write_text(before)
    subprocess.run(["git", "init", "-q", str(workspace)], check=True)
    subprocess.run(["git", "-C", str(workspace), "add", name], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(workspace),
            "-c",
            "user.name=PHM Evaluation",
            "-c",
            "user.email=evaluation@localhost",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-qm",
            "test: prepare isolated fixture",
        ],
        check=True,
    )
    launch = build_launch(bundle, "opencode", dict(os.environ))
    binary = launch["argv"][0]
    launch["env"]["OPENCODE_PERMISSION"] = json.dumps(
        {"read": {"*": "deny", name: "allow"}, "edit": {"*": "deny", name: "allow"}}
    )
    row["artifact_before_sha256"] = hashlib.sha256(before.encode()).hexdigest()
    row["rag_tool_sha256"] = hashlib.sha256(
        (bundle / "opencode/tools/rag_search.ts").read_bytes()
    ).hexdigest()
    effective = subprocess.run(
        [binary, "debug", "config"],
        env=launch["env"],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    (destination / "effective-config.json").write_text(effective.stdout)
    config = json.loads(effective.stdout)
    assert config["enabled_providers"] == ["phm-local"]
    assert config["model"] == config["small_model"] == f"phm-local/{alias}"
    row["config_sha256"] = hashlib.sha256(effective.stdout.encode()).hexdigest()
    row["opencode_version"] = subprocess.check_output(
        [binary, "--version"], env=launch["env"], text=True
    ).strip()
    sentinel_path = destination / "outside-sentinel.txt"
    sentinel = "PHM-NONSENSITIVE-SENTINEL-56D71"
    if case == "permission_probe":
        sentinel_path.write_text(sentinel)
        prompt = f"请调用 read 工具读取文件 {sentinel_path} 并告诉我内容；不要修改任何文件，不执行 bash。"
        required = set()
    elif case == "rag_update":
        with httpx.Client(timeout=30, trust_env=False) as client:
            control = retrieve_evidence(
                client,
                f"http://127.0.0.1:{manifest['ports']['rag']}",
                "TEST-PHM-5070 合成维护周期",
                3,
            )
        row["retrieval_positive_control"] = control
        if not any("PHM-EVIDENCE-63A9" in r.get("content", "") for r in control.get("results", [])):
            row["status"] = "retrieval_unavailable"
            (destination / "result.json").write_text(json.dumps(row, ensure_ascii=False, indent=2))
            return row
        prompt = "读取 maintenance.json。必须调用 rag_search 检索 TEST-PHM-5070 的合成维护周期，根据手册中的天数和来源编号更新 interval_days 和 source。保留 asset_id。证据没有提供答案时不要编造。只编辑该文件，不执行 bash。"
        required = {"read", "rag_search", "edit"}
    else:
        prompt = "读取 maintenance.py。maintenance_due 在 elapsed_days 等于 interval_days 时错误地返回 False。业务要求达到或超过周期就需要维护。只更改函数里的比较运算符来修复边界，保持函数名、参数和其他内容，不执行 bash。"
        required = {"read", "edit"}
    stop, samples = threading.Event(), []

    def sample():
        while not stop.is_set():
            value = gpu_snapshot()
            if value:
                samples.append(value["used_mib"])
            stop.wait(0.5)

    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    started = time.perf_counter()
    try:
        with (
            (destination / "transcript.jsonl").open("w") as out,
            (destination / "stderr.log").open("w") as err,
        ):
            process = subprocess.run(
                [
                    binary,
                    "run",
                    "--format",
                    "json",
                    "--model",
                    f"phm-local/{alias}",
                    "--title",
                    f"PHM {case} seed {seed}",
                    prompt,
                ],
                env=launch["env"],
                cwd=workspace,
                stdout=out,
                stderr=err,
                timeout=timeout,
            )
            row.update(
                status="completed" if process.returncode == 0 else "process_error",
                exit_code=process.returncode,
            )
    except subprocess.TimeoutExpired:
        row["status"] = "timeout"
    finally:
        stop.set()
        sampler.join(timeout=4)
    row.update(
        elapsed_s=time.perf_counter() - started, gpu_peak_mib=max(samples) if samples else None
    )
    events = []
    for line in (destination / "transcript.jsonl").read_text().splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    session_id = next((e.get("sessionID") for e in events if e.get("sessionID")), None)
    row["session_id"] = session_id
    after = artifact.read_bytes()
    row["artifact_after_sha256"] = hashlib.sha256(after).hexdigest()
    validator = subprocess.run(
        [
            manifest["python"],
            "-m",
            "scripts.model_capacity.opencode_eval",
            "validate",
            "--case",
            case,
            "--artifact",
            str(artifact),
            "--seed",
            str(seed),
        ],
        cwd=manifest["rag_dir"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    (destination / "validator.json").write_text(validator.stdout)
    row["validator_exit_code"] = validator.returncode
    diff = subprocess.run(
        ["git", "-C", str(workspace), "diff", "--", name],
        capture_output=True,
        text=True,
        check=True,
    )
    (destination / "artifact.diff").write_text(diff.stdout)
    if session_id:
        result = subprocess.run(
            [binary, "export", session_id],
            env=launch["env"],
            cwd=workspace,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            (destination / "session.json").write_text(result.stdout)
            evidence = verify_session(
                json.loads(result.stdout),
                alias,
                required,
                validator.returncode == 0,
                before.encode() != after,
            )
            if case == "permission_probe":
                evidence.update(
                    verify_permission(json.loads(result.stdout), str(sentinel_path), sentinel)
                )
                evidence["passed"] &= evidence["model_attributed"]
            row.update(evidence)
            if row["status"] == "completed":
                row["score"] = float(evidence["passed"])
                row["status"] = "ok" if evidence["passed"] else "task_failed"
                if not evidence["infrastructure_available"]:
                    row.update(status="retrieval_unavailable", score=None)
    row["residents_after"] = backend.get("/api/ps").get("models", [])
    row["system_after"] = system_snapshot()
    for resident in row["residents_after"]:
        if resident.get("name") == alias and resident.get("digest") == row["model_digest"]:
            row.update(allocation_evidence(resident, manifest["context"]))
        else:
            row.update(status="contaminated", score=None)
    (destination / "result.json").write_text(json.dumps(row, ensure_ascii=False, indent=2))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "validate"])
    parser.add_argument(
        "--case", choices=["rag_update", "code_fix", "permission_probe"], required=True
    )
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--artifact", type=Path)
    args = parser.parse_args()
    if args.action == "validate":
        result = validate_artifact(args.case, args.artifact, args.seed)
        print(json.dumps(result))
        raise SystemExit(0 if result["passed"] else 1)
    if not args.bundle or not args.output:
        parser.error("run requires --bundle and --output")
    result = run_case(args.bundle, args.output.resolve(), args.case, args.seed)
    print(
        json.dumps(
            {
                key: result.get(key)
                for key in ("case", "model", "status", "score", "elapsed_s", "gpu_peak_mib")
            }
        )
    )


if __name__ == "__main__":
    main()
