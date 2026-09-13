"""Check actual owned container budgets without recording environment secrets."""

from __future__ import annotations

import json
import subprocess

BUDGET_GIB = {"dm": 2, "iotdb": 2, "java": 1}


def validate_container(meta, owner, role):
    host, state = meta.get("HostConfig", {}), meta.get("State", {})
    ports = host.get("PortBindings") or {}
    network = meta.get("NetworkSettings", {})
    actual_ports = {k: v for k, v in (network.get("Ports") or {}).items() if v}
    actual_networks = {k: v.get("NetworkID") for k, v in (network.get("Networks") or {}).items()}
    expected_ports = (
        {"18001/tcp": [{"HostIp": "127.0.0.1", "HostPort": "18001"}]} if role == "iotdb" else {}
    )
    return (
        meta.get("Id") == owner["container_id"]
        and meta.get("Image") == owner["image_id"]
        and meta.get("Config", {}).get("Labels", {}).get("rag.phm.owner") == owner["owner_label"]
        and state.get("Running") is True
        and state.get("OOMKilled") is False
        and host.get("Privileged") is False
        and host.get("Memory") == host.get("MemorySwap") == BUDGET_GIB[role] * 1024**3
        and host.get("NanoCpus") == 2_000_000_000
        and host.get("NetworkMode") == owner["network_mode"]
        and ports == expected_ports
        and actual_ports == expected_ports
        and actual_networks == owner.get("networks")
    )


def inspect_live_resources(path):
    result = {"verified": False, "containers": {}}
    try:
        owners = json.loads(path.read_text())
        if set(owners) != set(BUDGET_GIB):
            raise ValueError("complete PHM runtime ownership required")
        if owners["java"]["network_mode"] != "container:" + owners["iotdb"]["container_id"]:
            raise ValueError("Java must share the owned IoTDB namespace")
        valid = True
        for role, owner in owners.items():
            response = subprocess.run(
                ["docker", "inspect", owner["container_id"]],
                check=True,
                capture_output=True,
                text=True,
                timeout=5,
            )
            meta = json.loads(response.stdout)[0]
            ok = validate_container(meta, owner, role)
            valid &= ok
            result["containers"][role] = {
                "verified": ok,
                "container_id": meta["Id"],
                "image_id": meta["Image"],
                "started_at": meta["State"]["StartedAt"],
                "restart_count": meta["RestartCount"],
                "memory_limit_bytes": meta["HostConfig"]["Memory"],
            }
        result["verified"] = valid
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        result["verified"] = False
    return result
