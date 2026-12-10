from __future__ import annotations

import copy
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from scripts.phm_system_eval.bridge import create_bridge
from scripts.phm_system_eval.corpus import create_case


@pytest.fixture
def bridge_case(tmp_path):
    case = tmp_path / "case"
    create_case(case, seed=1, history_tokens=8192, count_tokens=len, tokenizer={})
    scenario = json.loads((case / "scenario.json").read_text())
    workspace = str(case / "workspace")

    def call(name, raw, *, mode="replay", headers=None, task_id=7):
        registry = tmp_path / "registry.json"
        entry = {"case": str(case), "mode": mode}
        if task_id is not None:
            entry["task_id"] = task_id
        registry.write_text(json.dumps({workspace: entry}))
        app = create_bridge(
            registry,
            tmp_path / "trace",
            "http://127.0.0.1:5173",
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json=raw, headers=headers or {})
            ),
        )
        with TestClient(app, raise_server_exceptions=False) as client:
            return client.post(
                f"/tool/{name}",
                json={"workspace": workspace, "arguments": scenario["tools"][name]["arguments"]},
            )

    return scenario, call


def _unavailable(response):
    assert response.status_code == 200
    row = response.json()
    assert row["available"] is False
    assert row["score"] is None
    assert row["full_system_verified"] is False


@pytest.mark.parametrize(
    ("name", "raw"),
    [
        ("phm_device", {"code": 200, "local": "unavailable", "data": []}),
        ("phm_timeseries", {"code": 200, "data": ["unknown_shape"]}),
    ],
)
def test_unknown_nested_shapes_degrade_without_http_500(bridge_case, name, raw):
    _, call = bridge_case
    _unavailable(call(name, raw, headers={"x-phm-evidence-kind": "synthetic_contract_replay"}))


@pytest.mark.parametrize("outputs", [[None], [[None]]])
def test_algorithm_result_requires_numeric_nested_outputs(bridge_case, outputs):
    scenario, call = bridge_case
    raw = copy.deepcopy(scenario["tools"]["phm_algorithm"]["response"])
    raw["result"][0]["outputs"] = outputs
    _unavailable(
        call("phm_algorithm", raw, headers={"x-phm-evidence-kind": "synthetic_contract_replay"})
    )


def test_unregistered_entity_task_id_is_not_a_matching_none(bridge_case):
    scenario, call = bridge_case
    raw = {
        "initialization_required": False,
        "tasks": [
            {"aircraft_id": scenario["aircraft_number"], "instance_id": scenario["instance_id"]}
        ],
    }
    _unavailable(call("phm_task", raw, task_id=None))


def test_entity_boolean_id_cannot_match_an_integer_task(bridge_case):
    scenario, call = bridge_case
    raw = _entity_task_response(scenario)
    raw["tasks"][0]["task_id"] = True
    _unavailable(call("phm_task", raw, task_id=1))


@pytest.mark.parametrize("name", ["phm_device", "phm_task"])
def test_replay_marked_http_is_not_accepted_as_live_evidence(bridge_case, name):
    scenario, call = bridge_case
    if name == "phm_task":
        raw = _entity_task_response(scenario)
    else:
        raw = scenario["tools"][name]["response"]
    _unavailable(
        call(name, raw, mode="live", headers={"x-phm-evidence-kind": "synthetic_contract_replay"})
    )


def test_replay_requires_explicit_upstream_provenance(bridge_case):
    scenario, call = bridge_case
    _unavailable(call("phm_device", scenario["tools"]["phm_device"]["response"]))


def _entity_task_response(scenario):
    # PHM_entity/app/schemas.py:63–77、114–130 的真实 aircraft task 响应。
    return {
        "initialization_required": False,
        "tasks": [
            {
                "task_id": 7,
                "name": "Synthetic PHM task",
                "description": "Synthetic read-only fixture",
                "session_id": "fixture-session",
                "aircraft_id": scenario["aircraft_number"],
                "instance_id": scenario["instance_id"],
                "work_dir": "fixture-workspace",
                "is_global": False,
                "default": False,
                "algo_cols": ["vibration_mm_s"],
            }
        ],
    }


def test_real_entity_schema_remains_available_in_a_replay_scenario(bridge_case):
    scenario, call = bridge_case
    result = call("phm_task", _entity_task_response(scenario)).json()
    assert result["available"] is True
    assert result["evidence_kind"] == "real_entity_http"
    assert result["full_system_verified"] is False


def test_csv_seconds_cannot_be_reported_with_millisecond_scenario_identity(bridge_case):
    scenario, call = bridge_case
    raw = copy.deepcopy(scenario["tools"]["phm_timeseries"]["response"])
    raw["data"]["timestamps"] = [value // 1000 for value in raw["data"]["timestamps"]]
    _unavailable(
        call("phm_timeseries", raw, headers={"x-phm-evidence-kind": "synthetic_contract_replay"})
    )


def test_algorithm_row_outside_the_bound_csv_is_unavailable(bridge_case):
    scenario, call = bridge_case
    raw = copy.deepcopy(scenario["tools"]["phm_algorithm"]["response"])
    rows = scenario["tools"]["phm_timeseries"]["response"]["data"]["timestamps"]
    raw["result"][0]["ids"] = [len(rows)]
    _unavailable(
        call("phm_algorithm", raw, headers={"x-phm-evidence-kind": "synthetic_contract_replay"})
    )


def test_valid_algorithm_result_remains_available(bridge_case):
    scenario, call = bridge_case
    response = call(
        "phm_algorithm",
        scenario["tools"]["phm_algorithm"]["response"],
        headers={"x-phm-evidence-kind": "synthetic_contract_replay"},
    )
    assert response.status_code == 200
    assert response.json()["available"] is True
    assert response.json()["full_system_verified"] is False


@pytest.mark.parametrize("name", ["phm_algorithm", "phm_timeseries"])
def test_out_of_range_json_number_degrades_without_http_500(bridge_case, name):
    scenario, call = bridge_case
    raw = copy.deepcopy(scenario["tools"][name]["response"])
    if name == "phm_algorithm":
        raw["result"][0]["outputs"][0][0] = 10**400
    else:
        raw["data"]["parameters"][0]["values"][0] = 10**400
    _unavailable(call(name, raw, headers={"x-phm-evidence-kind": "synthetic_contract_replay"}))
