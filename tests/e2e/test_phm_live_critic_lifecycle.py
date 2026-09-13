from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from scripts.phm_system_eval.corpus import create_case
from scripts.phm_system_eval.live_bridge import create_live_bridge
from scripts.phm_system_eval.live_contracts import rows_digest


def _fixture(tmp_path, monkeypatch):
    case = tmp_path / "case"
    create_case(case, seed=1, history_tokens=8192, count_tokens=len, tokenizer={})
    scenario = json.loads((case / "scenario.json").read_text())
    data = scenario["tools"]["phm_timeseries"]["response"]["data"]
    rows = [[t, float(v)] for t, v in zip(data["timestamps"], data["parameters"][0]["values"])]
    binding = {
        "aircraft": scenario["aircraft_number"],
        "flight": scenario["flight_num"],
        "sortie_id": 7,
        "item_id": 9,
        "table": scenario["tools"]["phm_timeseries"]["request"]["tableName"],
    }
    owner = tmp_path / "owner.json"
    owner.write_text(json.dumps({"instance_id": scenario["instance_id"], "source_sha": "a" * 40}))
    scenario["tools"]["phm_algorithm"]["context"]["algorithm_version"] = "source-git:" + "a" * 40
    (case / "scenario.json").write_text(json.dumps(scenario))
    entry = {
        "case": str(case),
        "mode": "live",
        "task_id": 5,
        "binding": binding,
        "input_rows_sha256": rows_digest(rows),
        "ownership": str(owner),
    }
    workspaces = [str(tmp_path / name) for name in ("workspace-a", "workspace-b")]
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({path: dict(entry) for path in workspaces}))
    calls = []
    flags = {"database_fails": False, "pause_infer": False}
    infer_started, infer_release = asyncio.Event(), asyncio.Event()
    result = [{"ids": list(range(256)), "outputs": [[0.5]] * 256, "loss": 0.25}]

    async def identity(client, value):
        return {"source_sha": value["source_sha"]}

    monkeypatch.setattr("scripts.phm_system_eval.live_bridge.verify_owned_instance", identity)

    async def upstream(request):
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
                        "csvTableName": binding["table"].removeprefix("csv_"),
                    }
                ],
            )
        if request.url.path.endswith("/query-timeseries"):
            if flags["database_fails"]:
                return httpx.Response(503, json={"detail": "controlled database failure"})
            return httpx.Response(200, json=scenario["tools"]["phm_timeseries"]["response"])
        if request.url.path.endswith("/infer"):
            infer_started.set()
            if flags["pause_infer"]:
                await infer_release.wait()
            return httpx.Response(200, json=result)
        assert request.url.path.endswith("/state/1")
        return httpx.Response(200, json={"state": "LOADED", "result": result})

    def new_app(name):
        return create_live_bridge(
            registry,
            tmp_path / name,
            "http://127.0.0.1:5173",
            transport=httpx.MockTransport(upstream),
        )

    async def call(client, name, workspace):
        response = await client.post(
            "/tool/" + name,
            json={"workspace": workspace, "arguments": scenario["tools"][name]["arguments"]},
        )
        assert response.status_code == 200
        return response.json()

    return new_app, call, workspaces, flags, calls, infer_started, registry


def test_validated_rows_cannot_be_borrowed_by_another_workspace(tmp_path, monkeypatch):
    new_app, call, workspaces, _, calls, _, _ = _fixture(tmp_path, monkeypatch)

    async def run():
        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.ASGITransport(app=new_app("trace"))
        ) as client:
            assert (await call(client, "phm_timeseries", workspaces[0]))["available"] is True
            row = await call(client, "phm_algorithm", workspaces[1])
            assert row["available"] is False and row["score"] is None
            assert not any(request.url.path.endswith("/infer") for request in calls)

    asyncio.run(run())


def test_failed_refresh_removes_previous_rows_before_algorithm_call(tmp_path, monkeypatch):
    new_app, call, workspaces, flags, calls, _, _ = _fixture(tmp_path, monkeypatch)

    async def run():
        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.ASGITransport(app=new_app("trace"))
        ) as client:
            assert (await call(client, "phm_timeseries", workspaces[0]))["available"] is True
            flags["database_fails"] = True
            assert (await call(client, "phm_timeseries", workspaces[0]))["available"] is False
            row = await call(client, "phm_algorithm", workspaces[0])
            assert row["available"] is False and row["score"] is None
            assert not any(request.url.path.endswith("/infer") for request in calls)

    asyncio.run(run())


def test_cancelled_inference_stays_quarantined_after_bridge_restart(tmp_path, monkeypatch):
    fixture = _fixture(tmp_path, monkeypatch)
    new_app, call, workspaces, flags, calls, infer_started, registry = fixture

    async def run():
        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.ASGITransport(app=new_app("first"))
        ) as client:
            assert (await call(client, "phm_timeseries", workspaces[0]))["available"] is True
            flags["pause_infer"] = True
            task = asyncio.create_task(call(client, "phm_algorithm", workspaces[0]))
            try:
                await asyncio.wait_for(infer_started.wait(), 5)
                guard = json.loads(registry.with_name("live-guards.json").read_text())
                assert all(value["quarantined"] is True for value in guard.values())
            finally:
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await asyncio.wait_for(task, 5)
            assert (await client.get("/health")).json()["safe_to_continue"] is False
        count = len(calls)
        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.ASGITransport(app=new_app("restarted"))
        ) as client:
            assert (await client.get("/health")).json()["safe_to_continue"] is False
            row = await call(client, "phm_timeseries", workspaces[1])
            assert row["available"] is False and row["score"] is None
            assert len(calls) == count

    asyncio.run(run())
