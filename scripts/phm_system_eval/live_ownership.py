"""Verify the owned upstream process, effective files and live manager routing."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from scripts.phm_system_eval.live_contracts import read_live_json


def capture_process(pid):
    if type(pid) is not int or pid <= 0:
        raise ValueError("invalid process ID")
    proc = Path("/proc") / str(pid)
    stat = (proc / "stat").read_text().rsplit(")", 1)[1].split()
    if stat[0] == "Z":
        raise ValueError("owned process has exited")
    return {
        "pid": pid,
        "start_ticks": int(stat[19]),
        "cwd": str((proc / "cwd").resolve(strict=True)),
        "argv": (proc / "cmdline").read_bytes().decode().rstrip("\0").split("\0"),
    }


async def verify_owned_instance(client, owner):
    process = capture_process(owner["process"]["pid"])
    if process != owner["process"] or not re.fullmatch("[0-9a-f]{40}", owner["source_sha"]):
        raise ValueError("algorithm process identity changed")
    expected = owner["effective_files_sha256"]
    if set(expected) != {"base.py", "server.py"}:
        raise ValueError("effective algorithm identity incomplete")
    actual = {
        name: hashlib.sha256((Path(process["cwd"]) / name).read_bytes()).hexdigest()
        for name in expected
    }
    if actual != expected:
        raise ValueError("effective algorithm source changed")
    instance = owner["instance_id"]
    response = await client.get(f"/instance/instances/{instance}")
    raw = read_live_json(response, dict)
    if (
        raw.get("id") != instance
        or raw.get("status") != "RUNNING"
        or raw.get("template") != owner["template"]
        or owner["template"]["restart_always"] is not False
    ):
        raise ValueError("algorithm manager identity changed")
    connections = await client.get(f"/instance/instances/{instance}/connections")
    connection_data = read_live_json(connections, dict).get("connections")
    if not isinstance(connection_data, list) or any(
        not isinstance(row, dict)
        or not isinstance(row.get("conns"), list)
        or any(not isinstance(c, dict) for c in row["conns"])
        for row in connection_data
    ):
        raise ValueError("unknown live connection shape")
    found = any(
        row.get("pid") == process["pid"]
        and any(
            connection.get("status") == "LISTEN"
            and connection.get("laddr") == {"ip": "127.0.0.1", "port": owner["port"]}
            for connection in row.get("conns", [])
        )
        for row in connection_data
    )
    if not found:
        raise ValueError("owned process routing not verified")
    routes = []
    for suffix in ("/infer", "/state/1"):
        matched = await client.post("/api/smgr/rules/match", json={"path": f"/{instance}{suffix}"})
        match = read_live_json(matched, list)
        if len(match) != 3 or not isinstance(match[0], dict):
            raise ValueError("unknown gateway route shape")
        rule, destination, _ = match
        if (
            rule.get("name") != instance
            or rule.get("enable") is not True
            or rule.get("rewrite_host") != f"127.0.0.1:{owner['port']}"
            or rule.get("file_serve_root_path") is not None
            or destination != suffix
        ):
            raise ValueError("gateway destination does not match the owned instance")
        routes.append(
            {
                "path": f"/{instance}{suffix}",
                "raw_response": match,
                "response_sha256": hashlib.sha256(matched.content).hexdigest(),
            }
        )
    return {
        "process": process,
        "source_sha": owner["source_sha"],
        "effective_files_sha256": actual,
        "template": raw["template"],
        "manager_response_sha256": hashlib.sha256(response.content).hexdigest(),
        "connections_response_sha256": hashlib.sha256(connections.content).hexdigest(),
        "actual_gateway_routes": routes,
    }
