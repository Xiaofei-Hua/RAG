"""Temporary single-temperature replay of frozen real model requests."""

import argparse
import asyncio
import codecs
import copy
import datetime
import json
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from qa_transport_probe import install_response_capture


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def payload_for(case, arm):
    payload = copy.deepcopy(case["actual_payload"])
    if arm == "S":
        payload["temperature"] = case["candidate_temperature"]
    elif arm in {"N", "G"}:
        payload.update(case["candidate_overrides"])
    return payload


async def measure(client, endpoint, payload, deadline):
    start = time.monotonic()
    result = {
        "answer": "",
        "reasoning_chars": 0,
        "first_body_ms": None,
        "first_reasoning_ms": None,
        "usage": None,
        "finishes": [],
        "done": False,
        "error": None,
        "status_code": None,
    }
    decoder = codecs.getincrementaldecoder("utf-8")()
    pending = ""

    def line(value):
        if not value.startswith("data:"):
            return
        data = value[5:].strip()
        if data == "[DONE]":
            result["done"] = True
            return
        parsed = json.loads(data)
        if parsed.get("usage") is not None:
            result["usage"] = parsed["usage"]
        for choice in parsed.get("choices", []):
            delta = choice.get("delta", {})
            body = delta.get("content") or ""
            reasoning = delta.get("reasoning") or delta.get("reasoning_content") or ""
            now = (time.monotonic() - start) * 1000
            if body.strip() and result["first_body_ms"] is None:
                result["first_body_ms"] = now
            if reasoning and result["first_reasoning_ms"] is None:
                result["first_reasoning_ms"] = now
            result["answer"] += body
            result["reasoning_chars"] += len(reasoning)
            if choice.get("finish_reason") is not None:
                result["finishes"].append(choice["finish_reason"])

    async def request():
        nonlocal pending
        async with client.stream("POST", endpoint, json=payload) as response:
            result["status_code"] = response.status_code
            if response.is_error:
                await response.aread()
            response.raise_for_status()
            async for part in response.aiter_bytes():
                pending += decoder.decode(part)
                while "\n" in pending:
                    value, pending = pending.split("\n", 1)
                    line(value.rstrip("\r"))
            pending += decoder.decode(b"", final=True)
            if pending.strip():
                line(pending.rstrip("\r"))

    try:
        await asyncio.wait_for(request(), timeout=deadline)
    except Exception as exc:
        result["error"] = type(exc).__name__
    result["elapsed_ms"] = (time.monotonic() - start) * 1000
    result["complete"] = bool(
        result["error"] is None
        and result["status_code"] == 200
        and result["done"]
        and result["finishes"] == ["stop"]
        and result["answer"].strip()
    )
    return result


async def worker(protocol, entry, output, client):
    output.mkdir(parents=True, exist_ok=False)
    install_response_capture(output / "model-http-responses.jsonl")
    install_response_capture(output / "native-warmups.jsonl", native_warmup=True)
    warmup = protocol["warmup"]
    warmup_error = None
    try:
        response = await asyncio.wait_for(
            client.post(warmup["endpoint"], json=warmup["body"]), timeout=60
        )
        response.raise_for_status()
    except Exception as exc:
        warmup_error = type(exc).__name__
    save(output / "warmup-result.json", {"error": warmup_error})
    cases = {case["id"]: case for case in protocol["cases"]}
    results = []
    for case_id in entry["cases"]:
        case = cases[case_id]
        row = {
            "case_id": case_id,
            "mode": case["mode"],
            "arm": entry["arm"],
            "round": entry["round"],
            "status": "started",
            "elapsed_ms": None,
            "first_body_ms": None,
            "answer": None,
            "complete": None,
            "manual_quality": None,
        }
        results.append(row)
        if warmup_error:
            row.update(status="unexecuted_preparation_failure", error=warmup_error)
        else:
            save(output / "result.json", results)
            row.update(
                await measure(
                    client,
                    protocol["endpoint"],
                    payload_for(case, entry["arm"]),
                    protocol["wall_deadline_seconds"],
                )
            )
            row["status"] = "complete_response" if row["complete"] else "incomplete_response"
        save(output / "result.json", results)
        print(entry["round"], entry["arm"], case_id, row["status"], flush=True)


async def run_worker(protocol, entry, output):
    async with httpx.AsyncClient(timeout=60, trust_env=False) as client:
        await worker(protocol, entry, output, client)


def controller(args, protocol):
    args.output.mkdir(parents=True, exist_ok=False)
    save(
        args.output / "run-metadata.json",
        {
            "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            "protocol": str(args.protocol.resolve()),
            "planned_generations": protocol["planned_generations"],
            "planned_warmups": protocol["planned_warmups"],
        },
    )
    execution = []
    for index, entry in enumerate(protocol["schedule"]):
        scene = args.output / f"r{entry['round']}-{entry['arm']}"
        command = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--protocol",
            str(args.protocol),
            "--output",
            str(scene),
            "--scenario",
            str(index),
        ]
        with (args.output / (scene.name + ".log")).open("w") as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
        execution.append({**entry, "worker_exit": result.returncode, "output": str(scene)})
        save(args.output / "execution.json", execution)
        print(f"scene {index + 1}/6 {scene.name} exit={result.returncode}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scenario", type=int)
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text())
    if args.scenario is None:
        controller(args, protocol)
    else:
        asyncio.run(run_worker(protocol, protocol["schedule"][args.scenario], args.output))
