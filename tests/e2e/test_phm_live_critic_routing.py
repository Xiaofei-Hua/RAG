from __future__ import annotations

import asyncio
import hashlib
import json

import httpx
import pytest

from scripts.phm_system_eval.live_ownership import verify_owned_instance


def _fixture(tmp_path, monkeypatch, failure=None):
    for name in ("base.py", "server.py"):
        (tmp_path / name).write_text("# owned synthetic test file\n")
    process = {
        "pid": 4321,
        "start_ticks": 100,
        "cwd": str(tmp_path),
        "argv": ["python", "-m", "uvicorn", "server:create_app"],
    }
    instance = "syn-owned-1"
    rule = {
        "name": instance,
        "enable": True,
        "rule_type": "PREFIX",
        "pattern": "/" + instance,
        "dest_index": [1],
        "dest_format": "/%s",
        "rewrite_host": "127.0.0.1:18090",
        "file_serve_root_path": None,
    }
    template = {
        "id": "owned-template",
        "restart_always": False,
        "algorithm": {"id": "analysis_stat_afd", "base_on": "framework"},
        "rules": [rule],
    }
    owner = {
        "process": process,
        "source_sha": "a" * 40,
        "effective_files_sha256": {
            name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
            for name in ("base.py", "server.py")
        },
        "instance_id": instance,
        "port": 18090,
        "template": template,
    }
    monkeypatch.setattr(
        "scripts.phm_system_eval.live_ownership.capture_process", lambda pid: process
    )
    queries = []

    def upstream(request):
        if request.url.path.endswith("/rules/match"):
            assert request.method == "POST"
            path = json.loads(request.content)["path"]
            queries.append(path)
            suffix = path.removeprefix("/" + instance)
            actual = dict(rule)
            destination = suffix
            if failure == "wrong_port":
                actual["rewrite_host"] = "127.0.0.1:18091"
            if failure == "wrong_path":
                destination = "/highlevel/stale/infer"
            return httpx.Response(200, json=[actual, destination, [suffix.lstrip("/")]])
        if request.url.path.endswith("/connections"):
            return httpx.Response(
                200,
                json={
                    "connections": [
                        {
                            "pid": process["pid"],
                            "conns": [
                                {
                                    "status": "LISTEN",
                                    "laddr": {"ip": "127.0.0.1", "port": owner["port"]},
                                }
                            ],
                        }
                    ]
                },
            )
        assert request.url.path == f"/instance/instances/{instance}"
        return httpx.Response(200, json={"id": instance, "status": "RUNNING", "template": template})

    async def verify():
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:5173", transport=httpx.MockTransport(upstream)
        ) as client:
            return await verify_owned_instance(client, owner)

    return verify, queries, owner


@pytest.mark.parametrize("failure", ["wrong_port", "wrong_path"])
def test_owned_listener_cannot_certify_a_different_gateway_destination(
    tmp_path, monkeypatch, failure
):
    verify, queries, _ = _fixture(tmp_path, monkeypatch, failure)
    with pytest.raises(ValueError):
        asyncio.run(verify())
    assert queries


def test_verified_identity_checks_actual_infer_and_state_routes(tmp_path, monkeypatch):
    verify, queries, owner = _fixture(tmp_path, monkeypatch)
    result = asyncio.run(verify())
    assert result["process"] == owner["process"]
    assert set(queries) == {
        f"/{owner['instance_id']}/infer",
        f"/{owner['instance_id']}/state/1",
    }
