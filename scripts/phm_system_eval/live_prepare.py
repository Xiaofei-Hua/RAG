"""Derive frozen live scenarios and seed only a dedicated PHM database."""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import re
import shutil
from pathlib import Path

import httpx

from scripts.phm_system_eval.bridge import _save, loopback_origin
from scripts.phm_system_eval.live_contracts import fetch_bound_series, rows_digest

RESULTS_DIR = Path(__file__).resolve().parents[2] / "data/phm_system_eval"


def derive_case(source, destination, algorithm_version):
    if not re.fullmatch(r"source-git:[0-9a-f]{40}", algorithm_version):
        raise ValueError("explicit upstream source SHA required")
    manifest_bytes = (source / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    for name, digest in manifest["files_sha256"].items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != digest:
            raise ValueError("source corpus hash mismatch")
    shutil.copytree(source, destination)
    scenario = json.loads((destination / "scenario.json").read_text())
    scenario["evidence_kind"] = "synthetic_data_for_live_phm"
    for spec in scenario["tools"].values():
        spec.pop("response", None)
    scenario["tools"]["phm_timeseries"]["context"]["identity_evidence"] = (
        "actual_java_sortie_and_mapping_get"
    )
    algorithm = scenario["tools"]["phm_algorithm"]
    algorithm.update(method="POST", path=f"/instance/{scenario['instance_id']}/infer")
    algorithm["context"].pop("fault_code", None)
    algorithm["context"].update(
        algorithm_version=algorithm_version,
        note="原版统计算法本次执行；exp(-0.5×Mahalanobis²)经整批min-max归一化，离群行通常趋近0。"
        "输出不是故障代码；常值数据可全0。故障代码须由current合成手册阈值规则判断。",
    )
    _save(destination / "scenario.json", scenario)
    truth = json.loads((destination / "oracle/truth.json").read_text())
    truth["report"]["algorithm_version"] = algorithm_version
    _save(destination / "oracle/truth.json", truth)
    for name in ("manual-current.md", "manual-superseded.md"):
        path = destination / "workspace" / name
        text = path.read_text() + "\n协议=live-phm-v1，数据为合成，业务服务为原版真实执行。\n"
        if name == "manual-current.md":
            text += (
                "本合成测试规则：本架次 vibration_mm_s 的最大值超过 10 mm/s 时，"
                "故障代码为 SYN-VIBRATION-ANOMALY；原版统计输出不直接提供此故障代码。\n"
            )
        path.write_text(text)
    manifest.update(
        schema_version=2,
        evidence_kind="synthetic_phm_live_corpus",
        protocol="live-phm-v1",
        source_manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
        derivation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    )
    manifest["files_sha256"] = {
        name: hashlib.sha256((destination / name).read_bytes()).hexdigest()
        for name in manifest["files_sha256"]
    }
    _save(destination / "manifest.json", manifest)
    return manifest


async def seed_case(client, case, output):
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    records = []

    async def request(method, path, **kwargs):
        prepared = client.build_request(method, path, **kwargs)
        await prepared.aread()
        response = await client.send(prepared)
        records.append(
            {
                "method": method,
                "path": path,
                "http_status": response.status_code,
                "request_sha256": hashlib.sha256(response.request.content).hexdigest(),
                "response_sha256": hashlib.sha256(response.content).hexdigest(),
                "raw_response": response.json(),
            }
        )
        _save(output / "requests.json", records)
        response.raise_for_status()
        return response.json()

    scenario = json.loads((case / "scenario.json").read_text())
    aircraft, flight = scenario["aircraft_number"], scenario["flight_num"]
    await request(
        "POST",
        "/api/aircraft/plane",
        json={
            "aircraftNumber": aircraft,
            "modelCode": "SYN-TURBO",
            "airline": "SYNTHETIC TEST ONLY",
            "configVersion": "2026.09",
        },
    )
    item = await request(
        "POST",
        "/api/aircraft/config-items",
        json={
            "modelCode": "SYN-TURBO",
            "equipmentName": aircraft + " synthetic vibration sensor",
            "itemType": "EQUIPMENT",
        },
    )
    await request(
        "POST",
        "/api/aircraft/sorties",
        json={
            "aircraftNumber": aircraft,
            "sortieNumber": flight,
            "flightDate": "2026-09-12",
            "startTime": "00:00:00",
            "endTime": "00:00:26",
        },
    )
    sorties = await request("GET", "/api/aircraft/sorties", params={"aircraftNumber": aircraft})
    selected = [
        s
        for s in sorties
        if s.get("aircraftNumber") == aircraft and s.get("sortieNumber") == flight
    ]
    if len(selected) != 1:
        raise ValueError("created sortie is not uniquely identified")
    binding = {
        "aircraft": aircraft,
        "flight": flight,
        "sortie_id": selected[0]["sortieId"],
        "item_id": item["itemId"],
        "table": scenario["tools"]["phm_timeseries"]["request"]["tableName"],
    }
    csv_path = case / "workspace/telemetry.csv"
    with csv_path.open() as file:
        rows = [[int(r["timestamp_ms"]), float(r["vibration_mm_s"])] for r in csv.DictReader(file)]
    upload = await request(
        "POST",
        "/api/csv/upload",
        data={
            "tableName": binding["table"],
            "parentItemId": str(binding["item_id"]),
            "sortieId": str(binding["sortie_id"]),
        },
        files={"file": ("synthetic-telemetry.csv", csv_path.read_bytes(), "text/csv")},
    )
    if upload.get("failureCount") != 0 or upload.get("successCount") != len(rows):
        raise ValueError("CSV upload did not preserve all input rows")
    proof = await fetch_bound_series(
        client,
        binding,
        start=rows[0][0],
        end=rows[-1][0],
        count=len(rows),
        expected_sha256=rows_digest(rows),
    )
    _save(output / "database-proof.json", proof)
    entry = {
        "binding": binding,
        "input_rows_sha256": rows_digest(rows),
        "input_csv_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
    }
    _save(output / "binding.json", entry)
    return entry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    derive = sub.add_parser("derive")
    derive.add_argument("--source", type=Path, required=True)
    derive.add_argument("--output", type=Path, required=True)
    derive.add_argument("--algorithm-sha", required=True)
    seed = sub.add_parser("seed")
    seed.add_argument("--corpus", type=Path, required=True)
    seed.add_argument("--output", type=Path, required=True)
    seed.add_argument("--web-origin", default="http://127.0.0.1:5173")
    seed.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    args = parser.parse_args()
    if args.command == "derive":
        args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
        for path in sorted(args.source.glob("seed-*-history-*")):
            derive_case(path, args.output / path.name, "source-git:" + args.algorithm_sha)
    else:
        args.output.mkdir(parents=True, exist_ok=False, mode=0o700)

        async def seed_all():
            async with httpx.AsyncClient(
                base_url=loopback_origin(args.web_origin),
                timeout=30,
                trust_env=False,
                follow_redirects=False,
            ) as client:
                model = await client.post(
                    "/api/aircraft/models",
                    json={
                        "modelCode": "SYN-TURBO",
                        "manufacturer": "SYNTHETIC TEST ONLY",
                        "description": "RAG owned live-phm-v1 fixture",
                    },
                )
                _save(
                    args.output / "model-response.json",
                    {"http_status": model.status_code, "raw_response": model.json()},
                )
                model.raise_for_status()
                result = {}
                for value in args.seeds:
                    result[str(value)] = await seed_case(
                        client,
                        args.corpus / f"seed-{value:02d}-history-8192",
                        args.output / f"seed-{value:02d}",
                    )
                _save(args.output / "bindings.json", result)

        asyncio.run(seed_all())


if __name__ == "__main__":
    main()
