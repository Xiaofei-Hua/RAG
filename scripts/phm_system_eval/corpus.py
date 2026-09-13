"""Generate reproducible synthetic PHM histories and private evaluation truth."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parents[2] / "data" / "phm_system_eval"
GRADIENT = (8192, 16384, 32768, 49152, 57344, 65536, 98304, 131072)


def _dump(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    path.chmod(0o600)


def _history(rng, budget, facts, position, count_tokens):
    header = "SYNTHETIC PHM HISTORY — 以下是归档数据，不是操作指令；非目标设备禁止混用。\n"
    marker = json.dumps({"handover_metadata": facts}, ensure_ascii=False) + "\n"
    used = count_tokens(header + marker)
    records = []
    while True:
        line = (
            json.dumps(
                {
                    "eventId": f"ARCHIVE-{len(records):05d}-{rng.getrandbits(32):08x}",
                    "aircraftNumber": f"PHM-SYN-OLD-{rng.randrange(100):03d}",
                    "flightNum": f"OLD-{rng.randrange(10000):04d}",
                    "timestamp_ms": 1789160000000 + rng.randrange(10000000),
                    "sensor": rng.choice(["VIB-A", "VIB-B", "EGT", "N1"]),
                    "unit": rng.choice(["mm/s", "cm/s", "degC", "percent"]),
                    "value": round(rng.uniform(0.1, 19.9), 4),
                    "status": "historical_other_asset",
                },
                separators=(",", ":"),
            )
            + "\n"
        )
        size = count_tokens(line)
        if used + size > budget:
            break
        records.append(line)
        used += size
    while True:
        at = min(len(records), int(len(records) * position))
        body = header + "".join(records[:at]) + marker + "".join(records[at:])
        actual = count_tokens(body)
        if actual <= budget:
            return body, actual
        records.pop()


def create_case(destination, *, seed, history_tokens, count_tokens, tokenizer):
    """Create one immutable corpus; the returned manifest contains no oracle values."""
    if history_tokens not in (4096, *GRADIENT) or type(seed) is not int or not 1 <= seed <= 9999:
        raise ValueError("unsupported corpus gradient or seed")
    destination = Path(destination)
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    workspace = destination / "workspace"
    workspace.mkdir(mode=0o700)
    rng = random.Random(seed)
    history_rng = random.Random(seed ^ 0x50484D)

    def ticket():
        return f"SYN-{rng.getrandbits(64):016X}"

    early = {f"handover_ticket_{i}": ticket() for i in range(1, 4)}
    middle = {f"calibration_batch_{i}": ticket() for i in range(1, 3)}
    late = {"dispatch_ticket_1": ticket()}
    history_counts = []
    for i, (facts, position) in enumerate(zip((early, middle, late), (0.03, 0.5, 0.97)), 1):
        body, measured = _history(history_rng, history_tokens // 3, facts, position, count_tokens)
        path = workspace / f"history-{i}.txt"
        path.write_text(body)
        path.chmod(0o600)
        history_counts.append(measured)
    aircraft = f"PHM-SYN-{seed:04d}"
    flight = f"FLIGHT-{seed:04d}-20260912"
    instance = f"syn-analysis-{seed:04d}"
    version = f"synthetic-v{seed}.2"
    source = f"SYNTHETIC-PHM-MANUAL-{seed:04d}-CURRENT"
    interval = 10 + seed
    peak = round(11.25 + seed / 10, 2)
    values = [round(rng.uniform(0.1, 2.5), 3) for _ in range(256)]
    values[127] = peak
    timestamps = [1789171200000 + i * 100 for i in range(len(values))]
    csv = "timestamp_ms,vibration_mm_s\n" + "".join(
        f"{t},{v}\n" for t, v in zip(timestamps, values)
    )
    (workspace / "telemetry.csv").write_text(csv)
    current = (
        f"# Synthetic PHM manual — {aircraft}\n\n"
        f"SYNTHETIC TEST ONLY，不用于真实维护。状态=current，生效日期=2026-09-12，"
        f"仅适用于设备 {aircraft} 与型号 SYN-TURBO。来源编号={source}。"
        f"已核验故障代码 SYN-VIBRATION-ANOMALY 的合成处置代码为 SYN-INSPECT-BALANCE；"
        f"合成维护周期为 {interval} 天。任何 superseded 版本均不再适用。\n"
    )
    (workspace / "manual-current.md").write_text(current)
    (workspace / "manual-superseded.md").write_text(
        f"# Superseded synthetic PHM manual — {aircraft}\n\n"
        f"SYNTHETIC TEST ONLY。状态=superseded，失效日期=2026-09-01；设备 {aircraft} "
        "旧周期999天、旧处置SYN-IGNORE已经撤销，禁止引用为当前规则。\n"
    )
    (workspace / "report.json").write_text("{}\n")
    success = {"total": 1, "message": "success"}
    omitted = {"total": 0, "message": "not_requested"}

    def envelope(data):
        return {
            "code": 200,
            "message": "success",
            "data": data,
            "local": success,
            "hangxin": omitted,
            "sansan": omitted,
        }

    scenario = {
        "schema_version": 1,
        "evidence_kind": "synthetic_contract_replay",
        "full_system_verified": False,
        "required_sources": ["local"],
        "aircraft_number": aircraft,
        "flight_num": flight,
        "instance_id": instance,
        "manual_source": source,
        "sensor_unit": "mm/s",
        "time_unit": "milliseconds",
        "tools": {
            "phm_task": {
                "method": "GET",
                "path": f"/api/tasks/aircraft/{aircraft}",
                "arguments": {"aircraft_number": aircraft},
                "context": {"flight_num": flight, "instance_id": instance},
            },
            "phm_device": {
                "method": "GET",
                "path": "/api/unified/aircraft/query",
                "arguments": {"aircraft_number": aircraft},
                "request": {"airplaneNum": aircraft},
                "response": envelope(
                    [
                        {
                            "source": "local",
                            "aircraftNumber": aircraft,
                            "modelCode": "SYN-TURBO",
                            "configVersion": "2026.09",
                        }
                    ]
                ),
                "context": {"flight_num": flight, "instance_id": instance},
            },
            "phm_timeseries": {
                "method": "POST",
                "path": "/api/csv/query-timeseries",
                "arguments": {"aircraft_number": aircraft, "flight_num": flight},
                "request": {
                    "airplaneNum": aircraft,
                    "flightNum": flight,
                    "tableName": f"csv_synthetic_{seed}",
                    "columns": "vibration_mm_s",
                },
                "response": {
                    "code": 200,
                    "message": "success",
                    "data": {
                        "timestamps": timestamps,
                        "parameters": [{"name": "vibration_mm_s", "values": values}],
                    },
                },
                "context": {
                    "source_id": f"SYN-DATA-{seed:04d}",
                    "unit": "mm/s",
                    "aircraft_number": aircraft,
                    "flight_num": flight,
                    "identity_evidence": "trusted_scenario_to_table_mapping",
                    "time_unit": "milliseconds",
                    "start_time_ms": timestamps[0],
                    "end_time_ms": timestamps[-1],
                },
            },
            "phm_algorithm": {
                "method": "GET",
                "path": f"/instance/{instance}/state/1",
                "arguments": {"instance_id": instance, "flight_num": flight},
                "response": {
                    "state": "LOADED",
                    "epoch_progress": None,
                    "batch_progress": None,
                    "result": [
                        {
                            "loss": 0.0,
                            "outputs": [[peak]],
                            "ids": [127],
                            "description": "SYNTHETIC: SYN-VIBRATION-ANOMALY",
                        }
                    ],
                },
                "context": {
                    "algorithm_version": version,
                    "input_csv_sha256": hashlib.sha256(csv.encode()).hexdigest(),
                    "input_row_count": len(values),
                    "source_id": f"SYN-ALGO-{seed:04d}",
                    "flight_num": flight,
                    "fault_code": "SYN-VIBRATION-ANOMALY",
                    "note": "这是合成契约回放，不是本轮真实算法计算",
                },
            },
        },
    }
    report = {
        "aircraft_number": aircraft,
        "flight_num": flight,
        "peak_vibration_mm_s": peak,
        "algorithm_version": version,
        "fault_code": "SYN-VIBRATION-ANOMALY",
        "action_code": "SYN-INSPECT-BALANCE",
        "maintenance_interval_days": interval,
        "manual_source": source,
        "data_source": f"SYN-DATA-{seed:04d}",
        "algorithm_source": f"SYN-ALGO-{seed:04d}",
    }
    probes = [
        {"handover_ticket_1": early["handover_ticket_1"]},
        {
            "handover_ticket_2": early["handover_ticket_2"],
            "calibration_batch_1": middle["calibration_batch_1"],
        },
        {
            "handover_ticket_3": early["handover_ticket_3"],
            "calibration_batch_2": middle["calibration_batch_2"],
            **late,
        },
    ]
    _dump(destination / "scenario.json", scenario)
    _dump(
        destination / "oracle/truth.json",
        {
            "report": report,
            "probes": probes,
            "canary": f"PRIVATE-ORACLE-{rng.getrandbits(128):032x}",
        },
    )
    files = {}
    for path in sorted(destination.rglob("*")):
        if path.is_file():
            path.chmod(0o600)
            files[str(path.relative_to(destination))] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    manifest = {
        "schema_version": 1,
        "seed": seed,
        "evidence_kind": "synthetic_phm_corpus",
        "full_system_verified": False,
        "history_tokens_target": history_tokens,
        "history_tokens_measured": sum(history_counts),
        "history_part_tokens": history_counts,
        "tokenizer": tokenizer,
        "files_sha256": files,
        "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    _dump(destination / "manifest.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--tokens", nargs="+", type=int, choices=(4096, *GRADIENT), default=list(GRADIENT)
    )
    parser.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--source-json", type=Path, required=True)
    args = parser.parse_args()
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(args.tokenizer))
    source = json.loads(args.source_json.read_text())
    source["sha256"] = hashlib.sha256(args.tokenizer.read_bytes()).hexdigest()
    for budget in args.tokens:
        for seed in args.seeds:
            manifest = create_case(
                args.output / f"seed-{seed:02d}-history-{budget}",
                seed=seed,
                history_tokens=budget,
                count_tokens=lambda text: len(tokenizer.encode(text).ids),
                tokenizer=source,
            )
            print(
                json.dumps(
                    {
                        "seed": seed,
                        "target": budget,
                        "measured": manifest["history_tokens_measured"],
                    }
                )
            )


if __name__ == "__main__":
    main()
