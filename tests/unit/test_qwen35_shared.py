from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from scripts.model_capacity import focused_shared


@pytest.mark.parametrize("changed", ["process", "device", "readiness"])
def test_shared_proof_requires_same_process_and_loaded_cpu_reranker(tmp_path, monkeypatch, changed):
    proc = tmp_path / "123"
    proc.mkdir()
    (proc / "environ").write_bytes(b"BGE_M3_DEVICE=cuda\0RERANKER_DEVICE=cpu\0")
    boot = tmp_path / "boot_id"
    boot.write_text("boot")
    monkeypatch.setattr(focused_shared, "PROC_DIR", tmp_path)
    monkeypatch.setattr(focused_shared, "BOOT_ID", boot)
    identity = {"pid": 123, "start_ticks": 7}
    monkeypatch.setattr(focused_shared, "capture_process", lambda pid: identity)
    health = {
        "services": {
            "reranker": {"details": {"loaded": True, "device": "cpu", "degraded": False}},
            "milvus": {"details": {"connected": True, "embedding_compatible": True}},
        }
    }
    proof = {
        "process": dict(identity),
        "boot_id": "boot",
        "config": {"BGE_M3_DEVICE": "cuda", "RERANKER_DEVICE": "cpu"},
    }
    if changed == "process":
        proof["process"]["start_ticks"] = 9
    elif changed == "device":
        (proc / "environ").write_bytes(b"BGE_M3_DEVICE=cuda\0RERANKER_DEVICE=cuda\0")
    else:
        health["services"]["reranker"]["details"]["loaded"] = False
    response = SimpleNamespace(raise_for_status=lambda: None, json=lambda: health)
    client = SimpleNamespace(get=lambda url: response)
    with pytest.raises(ValueError):
        focused_shared.verify_shared(proof, client)
    assert "cuda" in json.dumps(proof)
