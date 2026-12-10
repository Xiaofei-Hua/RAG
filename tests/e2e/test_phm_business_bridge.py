from __future__ import annotations

import copy
import json

import httpx
from fastapi.testclient import TestClient

from scripts.phm_system_eval.bridge import create_bridge
from scripts.phm_system_eval.corpus import create_case


def setup_case(tmp_path, upstream):
    case = tmp_path / "case"
    create_case(case, seed=1, history_tokens=8192, count_tokens=len, tokenizer={})
    registry = tmp_path / "registry.json"
    workspace = str(case / "workspace")
    registry.write_text(json.dumps({workspace: {"case": str(case), "mode": "replay"}}))
    app = create_bridge(
        registry,
        tmp_path / "trace",
        "http://127.0.0.1:5173",
        transport=httpx.MockTransport(upstream),
    )
    return TestClient(app), json.loads((case / "scenario.json").read_text()), workspace


def test_bridge_rejects_wrong_identity_before_http_and_never_marks_replay_live(tmp_path):
    calls = []
    response_body = {}

    def upstream(request):
        calls.append(request)
        return httpx.Response(
            200, json=response_body, headers={"x-phm-evidence-kind": "synthetic_contract_replay"}
        )

    client, scenario, workspace = setup_case(tmp_path, upstream)
    response_body.update(scenario["tools"]["phm_device"]["response"])
    response = client.post(
        "/tool/phm_device", json={"workspace": workspace, "arguments": {"aircraft_number": "WRONG"}}
    )
    assert response.json()["status"] == "invalid_arguments"
    assert calls == []
    result = client.post(
        "/tool/phm_device",
        json={"workspace": workspace, "arguments": scenario["tools"]["phm_device"]["arguments"]},
    ).json()
    assert result["available"] is True and result["full_system_verified"] is False
    assert result["evidence_kind"] == "synthetic_contract_replay"
    assert calls[0].url.path == "/api/unified/aircraft/query"
    assert calls[0].url.params["airplaneNum"] == scenario["aircraft_number"]


def test_bridge_http_200_with_failed_source_is_unknown_not_zero(tmp_path):
    response_body = {}
    client, scenario, workspace = setup_case(
        tmp_path,
        lambda request: httpx.Response(
            200, json=response_body, headers={"x-phm-evidence-kind": "synthetic_contract_replay"}
        ),
    )
    response_body.update(copy.deepcopy(scenario["tools"]["phm_device"]["response"]))
    response_body["local"] = {"total": 0, "message": "database unavailable"}
    result = client.post(
        "/tool/phm_device",
        json={"workspace": workspace, "arguments": scenario["tools"]["phm_device"]["arguments"]},
    ).json()
    assert result["available"] is False and result["score"] is None
    assert result["status"] == "unavailable"


def test_bridge_csv_does_not_require_fictional_source_fields(tmp_path):
    response_body = {}
    client, scenario, workspace = setup_case(
        tmp_path,
        lambda request: httpx.Response(
            200, json=response_body, headers={"x-phm-evidence-kind": "synthetic_contract_replay"}
        ),
    )
    response_body.update(scenario["tools"]["phm_timeseries"]["response"])
    result = client.post(
        "/tool/phm_timeseries",
        json={
            "workspace": workspace,
            "arguments": scenario["tools"]["phm_timeseries"]["arguments"],
        },
    ).json()
    assert result["available"] is True
    assert result["context"]["identity_evidence"] == "trusted_scenario_to_table_mapping"
    response_body["data"]["parameters"][0]["values"] = []
    result = client.post(
        "/tool/phm_timeseries",
        json={
            "workspace": workspace,
            "arguments": scenario["tools"]["phm_timeseries"]["arguments"],
        },
    ).json()
    assert result["available"] is False and result["score"] is None
