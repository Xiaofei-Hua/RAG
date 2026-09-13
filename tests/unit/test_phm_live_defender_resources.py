from __future__ import annotations

import copy

import pytest

from scripts.phm_system_eval.live_resources import validate_container


def owned_iotdb():
    owner = {
        "container_id": "a" * 64,
        "image_id": "sha256:" + "b" * 64,
        "owner_label": "synthetic-live-owner",
        "network_mode": "synthetic-internal",
        "networks": {"synthetic-internal": "c" * 64, "synthetic-frontend": "d" * 64},
    }
    ports = {"18001/tcp": [{"HostIp": "127.0.0.1", "HostPort": "18001"}]}
    meta = {
        "Id": owner["container_id"],
        "Image": owner["image_id"],
        "Config": {"Labels": {"rag.phm.owner": owner["owner_label"]}},
        "State": {"Running": True, "OOMKilled": False},
        "HostConfig": {
            "Privileged": False,
            "Memory": 2 * 1024**3,
            "MemorySwap": 2 * 1024**3,
            "NanoCpus": 2_000_000_000,
            "NetworkMode": owner["network_mode"],
            "PortBindings": ports,
        },
        "NetworkSettings": {
            "Ports": {**copy.deepcopy(ports), "6667/tcp": None},
            "Networks": {
                name: {"NetworkID": network_id} for name, network_id in owner["networks"].items()
            },
        },
    }
    return meta, owner


def test_actual_loopback_publication_and_owned_networks_are_available():
    meta, owner = owned_iotdb()
    assert validate_container(meta, owner, "iotdb") is True


@pytest.mark.parametrize("failure", ["null", "empty", "public", "database"])
def test_configured_publication_does_not_replace_actual_socket_publication(failure):
    meta, owner = owned_iotdb()
    actual = meta["NetworkSettings"]["Ports"]
    if failure == "null":
        meta["NetworkSettings"]["Ports"] = None
    elif failure == "empty":
        meta["NetworkSettings"]["Ports"] = {}
    elif failure == "public":
        actual["18001/tcp"][0]["HostIp"] = "0.0.0.0"
    else:
        actual["6667/tcp"] = [{"HostIp": "127.0.0.1", "HostPort": "6667"}]
    assert validate_container(meta, owner, "iotdb") is False


@pytest.mark.parametrize("failure", ["missing_frontend", "replaced_id", "foreign_network"])
def test_network_mode_does_not_replace_actual_attached_network_ownership(failure):
    meta, owner = owned_iotdb()
    actual = meta["NetworkSettings"]["Networks"]
    if failure == "missing_frontend":
        actual.pop("synthetic-frontend")
    elif failure == "replaced_id":
        actual["synthetic-frontend"]["NetworkID"] = "e" * 64
    else:
        actual["foreign-network"] = {"NetworkID": "f" * 64}
    assert validate_container(meta, owner, "iotdb") is False
