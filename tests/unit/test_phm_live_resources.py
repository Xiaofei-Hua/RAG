from __future__ import annotations

import copy

import pytest

from scripts.phm_system_eval.live_resources import validate_container


def fixture(role="dm"):
    owner = {
        "container_id": "a" * 64,
        "image_id": "sha256:" + "b" * 64,
        "owner_label": "live-v1",
        "network_mode": "rag-phm-live-v1",
        "networks": {},
    }
    meta = {
        "Id": owner["container_id"],
        "Image": owner["image_id"],
        "Config": {"Labels": {"rag.phm.owner": "live-v1"}},
        "State": {"Running": True, "OOMKilled": False},
        "NetworkSettings": {"Ports": {}, "Networks": {}},
        "HostConfig": {
            "Privileged": False,
            "Memory": 2 * 1024**3,
            "MemorySwap": 2 * 1024**3,
            "NanoCpus": 2_000_000_000,
            "NetworkMode": owner["network_mode"],
            "PortBindings": {},
        },
    }
    return meta, owner


def test_database_budget_and_ownership_are_verified_from_actual_inspect():
    meta, owner = fixture()
    assert validate_container(meta, owner, "dm")
    for section, key, value in [
        ("State", "Running", False),
        ("State", "OOMKilled", True),
        ("HostConfig", "Privileged", True),
        ("HostConfig", "Memory", 0),
        ("HostConfig", "MemorySwap", -1),
        ("HostConfig", "NanoCpus", 0),
        ("HostConfig", "NetworkMode", "host"),
        ("HostConfig", "PortBindings", {"5236/tcp": [{"HostIp": "0.0.0.0", "HostPort": "5236"}]}),
    ]:
        bad = copy.deepcopy(meta)
        bad[section][key] = value
        assert not validate_container(bad, owner, "dm")
    assert not validate_container(meta, {**owner, "container_id": "c" * 64}, "dm")


@pytest.mark.parametrize("ip", ["0.0.0.0", "", "::"])
def test_shared_namespace_owner_cannot_publish_java_on_nonloopback(ip):
    meta, owner = fixture()
    meta["HostConfig"]["PortBindings"] = {"18001/tcp": [{"HostIp": ip, "HostPort": "18001"}]}
    assert not validate_container(meta, owner, "iotdb")
    meta["HostConfig"]["PortBindings"]["18001/tcp"][0]["HostIp"] = "127.0.0.1"
    meta["NetworkSettings"]["Ports"] = meta["HostConfig"]["PortBindings"]
    assert validate_container(meta, owner, "iotdb")
