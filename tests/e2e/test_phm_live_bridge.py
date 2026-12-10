from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from scripts.phm_system_eval.corpus import create_case
from scripts.phm_system_eval.live_bridge import create_live_bridge
from scripts.phm_system_eval.live_contracts import rows_digest


def setup(tmp_path, monkeypatch, *, failure=False, view="raw"):
    case = tmp_path / "case"
    create_case(case, seed=1, history_tokens=8192, count_tokens=len, tokenizer={})
    scenario = json.loads((case / "scenario.json").read_text())
    scenario["tools"]["phm_algorithm"]["context"]["algorithm_version"] = "source-git:" + "a" * 40
    (case / "scenario.json").write_text(json.dumps(scenario))
    workspace = str(case / "workspace")
    binding = {
        "aircraft": scenario["aircraft_number"],
        "flight": scenario["flight_num"],
        "sortie_id": 7,
        "item_id": 9,
        "table": "csv_synthetic_1",
    }
    values = scenario["tools"]["phm_timeseries"]["response"]["data"]
    rows = [[t, float(v)] for t, v in zip(values["timestamps"], values["parameters"][0]["values"])]
    entry = {
        "case": str(case),
        "mode": "live",
        "task_id": 5,
        "binding": binding,
        "input_rows_sha256": rows_digest(rows),
        "ownership": str(tmp_path / "owner.json"),
    }
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({workspace: entry}))
    (tmp_path / "owner.json").write_text(json.dumps({"instance_id": scenario["instance_id"]}))
    calls = []
    result = [{"ids": list(range(256)), "outputs": [[0.5]] * 256, "loss": 0.25}]

    async def identity(client, owner):
        return {"source_sha": "a" * 40, "effective_files_sha256": {"base.py": "b" * 64}}

    monkeypatch.setattr("scripts.phm_system_eval.live_bridge.verify_owned_instance", identity)

    def upstream(request):
        calls.append(request)
        if request.url.path.endswith("/sorties/7"):
            return httpx.Response(
                200,
                json={
                    "sortieId": 7,
                    "aircraftNumber": binding["aircraft"],
                    "sortieNumber": binding["flight"],
                },
            )
        if request.url.path.endswith("/mappings"):
            return httpx.Response(
                200,
                json=[
                    {
                        "mappingId": 1,
                        "sortieId": 7,
                        "itemId": 9,
                        "aircraftNumber": binding["aircraft"],
                        "csvTableName": "synthetic_1",
                    }
                ],
            )
        if request.url.path.endswith("/query-timeseries"):
            return httpx.Response(200, json=scenario["tools"]["phm_timeseries"]["response"])
        if request.url.path.endswith("/infer"):
            payload = json.loads(request.content)
            assert payload["dataset"]["content"].splitlines()[1] == f"{rows[0][0]},{rows[0][1]}"
            return httpx.Response(500 if failure else 200, json=result)
        assert request.url.path.endswith("/state/1")
        return httpx.Response(200, json={"state": "LOADED", "result": result})

    output = tmp_path / "trace"
    client = TestClient(
        create_live_bridge(
            registry,
            output,
            "http://127.0.0.1:5173",
            transport=httpx.MockTransport(upstream),
            **({"view": view} if view != "raw" else {}),
        )
    )

    def call(name):
        return client.post(
            "/tool/" + name,
            json={"workspace": workspace, "arguments": scenario["tools"][name]["arguments"]},
        ).json()

    return client, call, calls, output, rows


def test_compact_bridge_keeps_full_private_data_and_fresh_execution(tmp_path, monkeypatch, client):
    import hashlib

    assert client.get("/live").status_code == 200
    bridge, call, calls, output, rows = setup(tmp_path, monkeypatch, view="compact")
    data = call("phm_timeseries")
    assert data["available"] is True and data["summary"]["row_count"] == 256
    assert data["summary"]["max"] == max(r[1] for r in rows)
    assert "raw_response" not in data and "rows" not in data["proof"]
    raw = output / (data["evidence_id"] + ".raw.json")
    assert hashlib.sha256(raw.read_bytes()).hexdigest() == data["raw_evidence_sha256"]
    private = json.loads(raw.read_text())["tool_record"]
    assert private["proof"]["rows"] == rows and "raw_response" in private
    algorithm = call("phm_algorithm")
    assert algorithm["available"] is True
    assert algorithm["summary"]["output_row_count"] == 256
    assert algorithm["summary"]["batches"][0]["loss"] == 0.25
    assert algorithm["proof"]["fresh_execution_verified"] is True


@pytest.mark.parametrize("view", ["raw", "compact"])
def test_model_visible_value_tamper_is_rejected_even_with_authentic_raw_hash(
    tmp_path, monkeypatch, view
):
    from scripts.phm_system_eval.live_gate import private_tool_record

    _, call, _, output, _ = setup(tmp_path, monkeypatch, view=view)
    data = call("phm_timeseries")
    assert private_tool_record(data, output)["available"] is True
    if view == "compact":
        data["summary"]["max"] += 100
    else:
        data["raw_response"]["data"]["parameters"][0]["values"][0] = 999
    (output / (data["evidence_id"] + ".json")).write_text(json.dumps(data))
    with pytest.raises(ValueError):
        private_tool_record(data, output)


def test_live_algorithm_requires_this_workspaces_validated_database_rows(tmp_path, monkeypatch):
    client, call, calls, output, rows = setup(tmp_path, monkeypatch)
    missing = call("phm_algorithm")
    assert missing["status"] == "invalid_arguments" and missing["score"] is None
    assert calls == []
    assert call("phm_timeseries")["available"] is True
    result = call("phm_algorithm")
    assert result["available"] is True
    assert result["proof"]["fresh_execution_verified"] is True
    assert result["proof"]["input_rows_sha256"] == rows_digest(rows)
    assert result["evidence_kind"] == "real_algorithm_execution"
    assert result["full_system_verified"] is False
    assert json.loads((output / (result["evidence_id"] + ".json")).read_text()) == result
    assert client.post("/api/csv/query-timeseries", json={}).status_code == 404


def test_failed_new_inference_quarantines_instance_and_stops_following_cases(tmp_path, monkeypatch):
    client, call, calls, output, rows = setup(tmp_path, monkeypatch, failure=True)
    call("phm_timeseries")
    result = call("phm_algorithm")
    assert result["available"] is False and result["score"] is None
    assert client.get("/health").json()["safe_to_continue"] is False
    count = len(calls)
    assert call("phm_algorithm")["available"] is False
    assert len(calls) == count
    assert json.loads((output / "guards.json").read_text())["syn-analysis-0001"]["quarantined"]
