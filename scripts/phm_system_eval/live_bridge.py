"""Expose PHM tools backed by real Java bindings and fresh original algorithms."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import time
import uuid
from pathlib import Path

import httpx
from fastapi import FastAPI, Request

from scripts.phm_system_eval.bridge import FIELDS, _save, loopback_origin, validate_business
from scripts.phm_system_eval.live_contracts import fetch_bound_series, fresh_inference
from scripts.phm_system_eval.live_ownership import verify_owned_instance
from scripts.phm_system_eval.live_view import public_evidence

RESULTS_DIR = Path(__file__).resolve().parents[2] / "data/phm_system_eval/live-bridge"


def create_live_bridge(registry, output, web_origin, *, transport=None, view="raw"):
    if view not in ("raw", "compact"):
        raise ValueError("unknown tool view")
    web_origin = loopback_origin(web_origin)
    registry, output = Path(registry), Path(output)
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    guard_path = registry.with_name("live-guards.json")
    series = {}
    guards = json.loads(guard_path.read_text()) if guard_path.exists() else {}
    lock = asyncio.Lock()

    @app.get("/health")
    async def health():
        return {
            "status": "alive",
            "kind": "phm_live_evaluation_bridge",
            "safe_to_continue": not any(g.get("quarantined") for g in guards.values()),
        }

    @app.post("/tool/{name}")
    async def tool_call(name: str, request: Request):
        started = time.perf_counter()
        http_evidence = []
        entry = {}

        async def record_response(response):
            await response.aread()
            try:
                raw = response.json()
            except ValueError:
                raw = response.text
            http_evidence.append(
                {
                    "method": response.request.method,
                    "url": str(response.request.url),
                    "http_status": response.status_code,
                    "raw_response": raw,
                    "response_sha256": hashlib.sha256(response.content).hexdigest(),
                    "upstream_evidence_kind": response.headers.get("x-phm-evidence-kind"),
                }
            )

        row = {
            "tool": name,
            "available": False,
            "score": None,
            "full_system_verified": False,
            "evidence_id": uuid.uuid4().hex,
            "web_origin": web_origin,
            "status": "unavailable",
        }
        try:
            body = await request.body()
            if len(body) > 16384 or name not in FIELDS:
                raise ValueError("invalid tool request")
            payload = json.loads(body)
            workspace = payload["workspace"]
            entry = json.loads(registry.read_text())[workspace]
            if entry["mode"] != "live":
                raise ValueError("live bridge requires a live registration")
            scenario = json.loads((Path(entry["case"]) / "scenario.json").read_text())
            spec = scenario["tools"][name]
            row.update(
                workspace=workspace, arguments=payload["arguments"], context=spec.get("context", {})
            )
            if payload["arguments"] != spec["arguments"]:
                row["status"] = "invalid_arguments"
                return row
            async with (
                lock,
                httpx.AsyncClient(
                    base_url=web_origin,
                    timeout=25,
                    trust_env=False,
                    follow_redirects=False,
                    transport=transport,
                    event_hooks={"response": [record_response]},
                ) as client,
            ):
                if any(g.get("quarantined") for g in guards.values()):
                    raise ValueError("live matrix quarantined")
                if name == "phm_timeseries":
                    series.pop(workspace, None)
                    context = spec["context"]
                    if (
                        entry["binding"]["aircraft"] != scenario["aircraft_number"]
                        or entry["binding"]["flight"] != scenario["flight_num"]
                        or entry["binding"]["table"] != spec["request"]["tableName"]
                    ):
                        raise ValueError("database binding does not match this scenario")
                    proof = await fetch_bound_series(
                        client,
                        entry["binding"],
                        start=context["start_time_ms"],
                        end=context["end_time_ms"],
                        count=256,
                        expected_sha256=entry["input_rows_sha256"],
                    )
                    series[workspace] = proof["rows"]
                    row.update(
                        available=True,
                        evidence_kind="real_java_dm_readback",
                        proof=proof,
                        raw_response=proof["http_evidence"][-1]["raw_response"],
                    )
                elif name == "phm_algorithm":
                    if workspace not in series:
                        row["status"] = "invalid_arguments"
                        return row
                    instance = scenario["instance_id"]
                    owner = json.loads(Path(entry["ownership"]).read_text())
                    if owner["instance_id"] != instance:
                        raise ValueError("algorithm instance identity mismatch")
                    guard = guards.setdefault(instance, {"quarantined": False})
                    # 持久隔离标记先于请求；进程崩溃也不能使旧实例被自动重用。
                    guard["quarantined"] = True
                    _save(guard_path, guards)
                    try:
                        before = await verify_owned_instance(client, owner)
                        if (
                            spec["context"]["algorithm_version"]
                            != "source-git:" + before["source_sha"]
                        ):
                            raise ValueError("algorithm source differs from the frozen scenario")
                        guard["quarantined"] = False
                        proof = await fresh_inference(client, instance, series[workspace], guard)
                        after = await verify_owned_instance(client, owner)
                    except BaseException:
                        guard["quarantined"] = True
                        raise
                    finally:
                        _save(guard_path, guards)
                        _save(output / "guards.json", guards)
                    row.update(
                        available=True,
                        evidence_kind="real_algorithm_execution",
                        proof=proof,
                        identity_before=before,
                        identity_after=after,
                        raw_response={"state": "LOADED", "result": proof["result"]},
                    )
                else:
                    response = await client.request(
                        spec["method"], spec["path"], params=spec.get("request", {})
                    )
                    response.raise_for_status()
                    if response.headers.get("x-phm-evidence-kind") == "synthetic_contract_replay":
                        raise ValueError("live evidence cannot use replay")
                    raw = response.json()
                    row.update(
                        raw_response=raw,
                        http_status=response.status_code,
                        response_sha256=hashlib.sha256(response.content).hexdigest(),
                        available=validate_business(name, raw, scenario, entry),
                        evidence_kind="real_entity_http"
                        if name == "phm_task"
                        else "real_java_dm_device",
                    )
                row["status"] = "evidence_returned" if row["available"] else "unavailable"
        except (httpx.HTTPError, ValueError, TypeError, KeyError, OSError):
            row.update(status="unavailable", available=False)
        finally:
            row["elapsed_s"] = time.perf_counter() - started
            raw_path = output / (row["evidence_id"] + ".raw.json")
            binding = {"task_id": entry.get("task_id")} if isinstance(entry, dict) else {}
            _save(
                raw_path,
                {"tool_record": row, "http_evidence": http_evidence, "projection_binding": binding},
            )
            digest = hashlib.sha256(raw_path.read_bytes()).hexdigest()
            try:
                public = public_evidence(row, binding, view, digest)
            except (ValueError, TypeError, KeyError, IndexError, OverflowError):
                row.update(status="unavailable", available=False, score=None)
                public = public_evidence(row, binding, view, digest)
            row.clear()
            row.update(public)
            _save(output / (row["evidence_id"] + ".json"), row)
        return row

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--web-origin", default="http://127.0.0.1:5173")
    parser.add_argument("--port", type=int, default=11437)
    parser.add_argument("--view", choices=["raw", "compact"], default="raw")
    args = parser.parse_args()
    import uvicorn

    uvicorn.run(
        create_live_bridge(args.registry, args.output, args.web_origin, view=args.view),
        host="127.0.0.1",
        port=args.port,
    )


if __name__ == "__main__":
    main()
