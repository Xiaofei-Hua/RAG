from __future__ import annotations

import csv
import hashlib
import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from scripts.phm_system_eval.corpus import create_case
from scripts.phm_system_eval.live_bridge import create_live_bridge
from scripts.phm_system_eval.live_contracts import rows_digest
from scripts.phm_system_eval.live_prepare import derive_case


@pytest.fixture
def live_environment(tmp_path, monkeypatch):
    source, case = tmp_path / "source", tmp_path / "case"
    create_case(source, seed=1, history_tokens=8192, count_tokens=len, tokenizer={})
    derive_case(source, case, "source-git:" + "a" * 40)
    scenario = json.loads((case / "scenario.json").read_text())
    workspace = str(case / "workspace")
    binding = {
        "aircraft": scenario["aircraft_number"],
        "flight": scenario["flight_num"],
        "sortie_id": 7,
        "item_id": 9,
        "table": scenario["tools"]["phm_timeseries"]["request"]["tableName"],
    }
    with (case / "workspace/telemetry.csv").open() as file:
        rows = [
            [int(row["timestamp_ms"]), float(row["vibration_mm_s"])] for row in csv.DictReader(file)
        ]
    instance_dir = tmp_path / "instance"
    instance_dir.mkdir()
    effective = {}
    for filename in ("base.py", "server.py"):
        path = instance_dir / filename
        path.write_text("# 合成归属测试文件\n")
        effective[filename] = hashlib.sha256(path.read_bytes()).hexdigest()
    process = {
        "pid": 4242,
        "start_ticks": 12345,
        "cwd": str(instance_dir),
        "argv": ["uvicorn", "server:create_app", "--factory", "--port", "11999"],
    }
    owner = {
        "instance_id": scenario["instance_id"],
        "source_sha": "a" * 40,
        "effective_files_sha256": effective,
        "process": process,
        "port": 11999,
        "template": {
            "id": "owned-template",
            "restart_always": False,
            "algorithm": {"id": "analysis_stat_afd", "version": ""},
        },
    }
    owner_path = tmp_path / "owner.json"
    owner_path.write_text(json.dumps(owner))
    monkeypatch.setattr(
        "scripts.phm_system_eval.live_ownership.capture_process", lambda _: process.copy()
    )
    entry = {
        "case": str(case),
        "mode": "live",
        "binding": binding,
        "input_rows_sha256": rows_digest(rows),
        "ownership": str(owner_path),
    }
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({workspace: entry}))
    result = [{"ids": list(range(256)), "outputs": [[0.5]] * 256, "loss": 0.25}]
    control = {"replay_at": None, "malformed_at": None, "failure_at": None, "states": 0}
    calls = []

    def upstream(request):
        calls.append(request)
        path = request.url.path
        if path.endswith("/sorties/7"):
            kind = "sortie"
            raw = {
                "sortieId": binding["sortie_id"],
                "aircraftNumber": binding["aircraft"],
                "sortieNumber": binding["flight"],
            }
        elif path.endswith("/mappings"):
            kind = "mapping"
            raw = [
                {
                    "mappingId": 1,
                    "sortieId": binding["sortie_id"],
                    "itemId": binding["item_id"],
                    "aircraftNumber": binding["aircraft"],
                    "csvTableName": binding["table"].removeprefix("csv_"),
                }
            ]
        elif path.endswith("/query-timeseries"):
            kind = "series"
            raw = {
                "code": 200,
                "data": {
                    "timestamps": [row[0] for row in rows],
                    "parameters": [{"name": "VIBRATION_MM_S", "values": [r[1] for r in rows]}],
                },
            }
        elif path.endswith("/connections"):
            kind = "connections"
            raw = {
                "connections": [
                    {
                        "pid": process["pid"],
                        "conns": [
                            {"status": "LISTEN", "laddr": {"ip": "127.0.0.1", "port": 11999}}
                        ],
                    }
                ]
            }
            if control["malformed_at"] == "connection_rows":
                raw["connections"] = ["unknown"]
            elif control["malformed_at"] == "connection_entries":
                raw["connections"][0]["conns"] = ["unknown"]
        elif path.endswith("/infer"):
            kind, raw = "infer", result
        elif path.endswith("/state/1"):
            control["states"] += 1
            kind = "before" if control["states"] % 2 else "after"
            raw = {"state": "LOADED", "result": result}
        elif path == "/api/smgr/rules/match":
            assert request.method == "POST"
            route = json.loads(request.content)["path"]
            suffix = route.removeprefix("/" + owner["instance_id"])
            assert suffix in ("/infer", "/state/1")
            kind = "gateway"
            raw = [
                {
                    "name": owner["instance_id"],
                    "enable": True,
                    "rule_type": "PREFIX",
                    "pattern": "/" + owner["instance_id"],
                    "dest_index": [1],
                    "dest_format": "/%s",
                    "rewrite_host": "127.0.0.1:11999",
                    "file_serve_root_path": None,
                },
                suffix,
                [suffix.lstrip("/")],
            ]
        else:
            assert path == "/instance/instances/" + owner["instance_id"]
            kind = "manager"
            raw = {"id": owner["instance_id"], "status": "RUNNING", "template": owner["template"]}
        if control["malformed_at"] == kind:
            raw = []
        headers = (
            {"x-phm-evidence-kind": "synthetic_contract_replay"}
            if control["replay_at"] == kind
            else {}
        )
        status = 200
        if control["failure_at"] == kind:
            status = 500
            raw = {"detail": "DEFENDER-SYNTHETIC-HTTP-FAILURE-63A9"}
        return httpx.Response(status, json=raw, headers=headers)

    output = tmp_path / "trace"
    app = create_live_bridge(
        registry, output, "http://127.0.0.1:5173", transport=httpx.MockTransport(upstream)
    )
    with TestClient(app, raise_server_exceptions=False) as client:

        def call(name):
            return client.post(
                "/tool/" + name,
                json={"workspace": workspace, "arguments": scenario["tools"][name]["arguments"]},
            )

        yield SimpleNamespace(
            call=call,
            control=control,
            calls=calls,
            registry=registry,
            entry=entry,
            binding=binding,
            workspace=workspace,
            owner=owner,
            owner_path=owner_path,
            output=output,
            client=client,
        )


def unavailable(response):
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["score"] is None
    assert body["full_system_verified"] is False
    return body


def test_real_ownership_and_direct_http_positive_remain_available(live_environment):
    env = live_environment
    assert env.call("phm_timeseries").json()["available"] is True
    body = env.call("phm_algorithm").json()
    assert body["available"] is True
    assert body["identity_before"]["source_sha"] == "a" * 40
    assert set(body["identity_before"]["effective_files_sha256"]) == {"base.py", "server.py"}
    assert body["context"]["algorithm_version"] == "source-git:" + "a" * 40


@pytest.mark.parametrize("part", ["manager", "connections", "before", "infer", "after"])
def test_replay_response_cannot_support_real_algorithm_execution(live_environment, part):
    env = live_environment
    assert env.call("phm_timeseries").json()["available"] is True
    env.control["replay_at"] = part
    unavailable(env.call("phm_algorithm"))


@pytest.mark.parametrize(
    "part", ["manager", "connections", "connection_rows", "connection_entries", "before", "after"]
)
def test_unknown_algorithm_response_shape_degrades_without_http_500(live_environment, part):
    env = live_environment
    assert env.call("phm_timeseries").json()["available"] is True
    env.control["malformed_at"] = part
    unavailable(env.call("phm_algorithm"))
    assert env.client.get("/health").json()["safe_to_continue"] is False


def test_context_source_version_must_match_the_verified_running_owner(live_environment):
    env = live_environment
    assert env.call("phm_timeseries").json()["available"] is True
    env.owner["source_sha"] = "b" * 40
    env.owner_path.write_text(json.dumps(env.owner))
    unavailable(env.call("phm_algorithm"))


@pytest.mark.parametrize(
    ("field", "wrong"),
    [("aircraft", "OTHER-AIRCRAFT"), ("flight", "OTHER-FLIGHT"), ("table", "csv_other")],
)
def test_different_valid_binding_cannot_answer_this_scenarios_fixed_arguments(
    live_environment, field, wrong
):
    env = live_environment
    env.binding[field] = wrong
    env.registry.write_text(json.dumps({env.workspace: env.entry}))
    unavailable(env.call("phm_timeseries"))
    assert not any(request.url.path.endswith("/infer") for request in env.calls)


@pytest.mark.parametrize(
    ("tool", "failure"), [("phm_timeseries", "mapping"), ("phm_algorithm", "infer")]
)
def test_failed_upstream_response_is_preserved_in_owned_evidence(live_environment, tool, failure):
    env = live_environment
    if tool == "phm_algorithm":
        assert env.call("phm_timeseries").json()["available"] is True
    env.control["failure_at"] = failure
    unavailable(env.call(tool))
    records = [json.loads(path.read_text()) for path in env.output.rglob("*.json")]
    assert "DEFENDER-SYNTHETIC-HTTP-FAILURE-63A9" in json.dumps(records)

    def http_failure(value):
        if isinstance(value, dict):
            return value.get("http_status") == 500 or any(http_failure(v) for v in value.values())
        if isinstance(value, list):
            return any(http_failure(v) for v in value)
        return False

    assert http_failure(records)
