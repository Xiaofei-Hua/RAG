from __future__ import annotations

import csv
import hashlib
import json

import pytest

from scripts.phm_system_eval.corpus import create_case


@pytest.fixture
def corpus_case(tmp_path):
    path = tmp_path / "case"
    create_case(
        path,
        seed=3,
        history_tokens=8192,
        count_tokens=len,
        tokenizer={"repo": "fixture", "revision": "fixture", "sha256": "0" * 64},
    )
    return path, json.loads((path / "scenario.json").read_text())


def test_csv_raw_response_matches_direct_java_endpoint(corpus_case):
    _, scenario = corpus_case
    tool = scenario["tools"]["phm_timeseries"]
    assert tool["method"] == "POST"
    assert tool["path"] == "/api/csv/query-timeseries"
    # CsvController:595–597 仅构造 ApiResult.success；ApiResult:21–31 省略空 source。
    assert set(tool["response"]) == {"code", "message", "data"}
    assert tool["response"]["code"] == 200
    assert tool["response"]["message"] == "success"


def test_device_aggregate_keeps_required_local_source(corpus_case):
    _, scenario = corpus_case
    tool = scenario["tools"]["phm_device"]
    response = tool["response"]
    # UnifiedAircraftService:61–67 与本地 CSV 接口不同，保留三个来源的状态。
    assert set(response) == {"code", "message", "data", "local", "hangxin", "sansan"}
    assert response["local"] == {"total": 1, "message": "success"}
    assert scenario["required_sources"] == ["local"]
    assert tool["request"]["airplaneNum"] == scenario["aircraft_number"]
    assert response["data"][0]["aircraftNumber"] == scenario["aircraft_number"]
    assert response["data"][0]["source"] == "local"


def test_algorithm_state_and_csv_identity_are_consistent(corpus_case):
    path, scenario = corpus_case
    telemetry = (path / "workspace/telemetry.csv").read_bytes()
    rows = list(csv.DictReader(telemetry.decode().splitlines()))
    series = scenario["tools"]["phm_timeseries"]
    algorithm = scenario["tools"]["phm_algorithm"]
    state = algorithm["response"]
    # framework/server.py:258–262、313–320 与 base.py:73–77 的原始响应结构。
    assert set(state) == {"state", "epoch_progress", "batch_progress", "result"}
    assert state["state"] == "LOADED"
    assert state["epoch_progress"] is None
    assert state["batch_progress"] is None
    result = state["result"][0]
    assert set(result) == {"loss", "outputs", "ids", "description"}
    assert len(result["outputs"]) == len(result["ids"]) == 1
    row_index = result["ids"][0]
    assert type(row_index) is int and 0 <= row_index < len(rows)
    assert result["outputs"][0][0] == float(rows[row_index]["vibration_mm_s"])
    assert algorithm["context"]["input_csv_sha256"] == hashlib.sha256(telemetry).hexdigest()
    assert series["response"]["data"]["timestamps"] == [int(row["timestamp_ms"]) for row in rows]
    assert series["response"]["data"]["parameters"][0]["values"] == [
        float(row["vibration_mm_s"]) for row in rows
    ]
    assert scenario["time_unit"] == "milliseconds"
    assert series["context"]["unit"] == "mm/s"
    assert series["context"]["aircraft_number"] == scenario["aircraft_number"]
    assert series["context"]["flight_num"] == scenario["flight_num"]
    assert algorithm["arguments"]["instance_id"] == scenario["instance_id"]
    assert algorithm["context"]["flight_num"] == scenario["flight_num"]
