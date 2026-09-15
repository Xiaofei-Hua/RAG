from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.model_capacity import focused_backend

LOAD = """load_tensors: offloaded 33/33 layers to GPU
load_tensors: CPU_Mapped model buffer size = 100.00 MiB
load_tensors: CUDA0 model buffer size = 6200.00 MiB
llama_context: n_seq_max = 1
llama_context: n_ctx = 65536
llama_context: n_ctx_seq = 65536
llama_context: flash_attn = enabled
llama_kv_cache: CUDA0 KV buffer size = 1024.00 MiB
llama_kv_cache: size = 1024.00 MiB ( 65536 cells, 8 layers, 1/1 seqs), K (f16): 512.00 MiB, V (f16): 512.00 MiB
llama_memory_recurrent: CUDA0 RS buffer size = 2.00 MiB
llama_memory_recurrent: S (f32): 1.00 MiB
sched_reserve: CUDA0 compute buffer size = 374.04 MiB
sched_reserve: CUDA_Host compute buffer size = 162.04 MiB
"""


@pytest.fixture
def gate_rig(tmp_path, monkeypatch):
    binary = tmp_path / "ollama"
    binary.write_bytes(b"owned-backend")
    weight = tmp_path / "sha256-model"
    weight.write_bytes(b"owned-weight")
    log = tmp_path / "server.log"
    log.write_text("old irrelevant log\n")
    server = {"pid": 100, "start_ticks": 11, "cwd": str(tmp_path), "argv": [str(binary), "serve"]}
    argv = [
        str(tmp_path / "llama-server"),
        "--model",
        str(weight),
        "--port",
        "34567",
        "-c",
        "65536",
        "-np",
        "1",
        "--cache-type-k",
        "f16",
        "--cache-type-v",
        "f16",
    ]
    child = {"pid": 101, "start_ticks": 12, "cwd": str(tmp_path), "argv": argv}
    state = {"children": [], "processes": {100: server, 101: child}, "boot": "current-boot"}
    monkeypatch.setattr(focused_backend, "boot_id", lambda: state["boot"])
    monkeypatch.setattr(focused_backend, "child_pids", lambda pid: state["children"])
    monkeypatch.setattr(focused_backend, "capture_process", lambda pid: state["processes"][pid])
    owner = tmp_path / "owner.json"
    owner.write_text(
        json.dumps(
            {
                "process": server,
                "boot_id": "current-boot",
                "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                "version": {"version": "0.34.0"},
                "configuration": {"OLLAMA_HOST": "127.0.0.1:11435"},
            }
        )
    )
    config = tmp_path / "proof.json"
    config.write_text(
        json.dumps(
            {
                "owner": str(owner),
                "log": str(log),
                "weight": str(weight),
                "weight_sha256": hashlib.sha256(weight.read_bytes()).hexdigest(),
            }
        )
    )
    gate = focused_backend.LoadGate(config, "http://127.0.0.1:11435", "0.34.0")
    start = (
        'time=now level=INFO msg="starting llama-server" cmd=' + json.dumps(" ".join(argv)) + "\n"
    )
    log.write_text(log.read_text() + start + LOAD)
    state["children"] = [101]
    return gate, state, log, start


def test_complete_current_load_keeps_cpu_buffers_honest(gate_rig):
    gate, _, _, _ = gate_rig
    proof = gate.check()
    assert proof["offloaded_layers"] == proof["total_layers"] == 33
    assert proof["all_layers_offloaded"] is True
    assert proof["physical_gpu_fraction"] is None
    assert any(b["device"] == "CPU_Mapped" for b in proof["buffers"])
    assert gate.check()["process"] == proof["process"]


@pytest.mark.parametrize("keep_host_model", [True, False])
def test_real_cuda_host_model_is_host_memory(gate_rig, keep_host_model):
    gate, _, log, start = gate_rig
    fixture = Path(__file__).parents[1] / "fixtures/model_capacity/qwen35-v034-load.log"
    text = fixture.read_text()
    if not keep_host_model:
        text = "".join(
            line for line in text.splitlines(keepends=True) if "CUDA_Host model buffer" not in line
        )
    log.write_text("old irrelevant log\n" + start + text)
    if not keep_host_model:
        with pytest.raises(ValueError, match="cpu_model_buffer_evidence_missing"):
            gate.check()
        return
    proof = gate.check()
    assert proof["offloaded_layers"] == proof["total_layers"] == 34
    assert proof["physical_gpu_fraction"] is None
    assert {"device": "CUDA_Host", "kind": "model", "mib": 545.62} in proof["buffers"]


@pytest.mark.parametrize(
    "old,new",
    [
        ("33/33", "32/33"),
        ("n_ctx = 65536", "n_ctx = 32768"),
        ("n_ctx_seq = 65536", "n_ctx_seq = 32768"),
        ("n_seq_max = 1", "n_seq_max = 2"),
        ("K (f16)", "K (q8_0)"),
        ("V (f16)", "V (q8_0)"),
        ("CUDA0 KV buffer", "CPU KV buffer"),
        ("CUDA0 model buffer", "CPU model buffer"),
        ("CUDA0 compute buffer", "CPU compute buffer"),
        ("flash_attn = enabled", "flash_attn = disabled"),
    ],
)
def test_rejects_partial_offload_and_wrong_runtime(gate_rig, old, new):
    gate, _, log, _ = gate_rig
    log.write_text(log.read_text().replace(old, new))
    with pytest.raises(ValueError):
        gate.check()


def test_ps_estimate_cannot_replace_buffer_evidence(gate_rig):
    gate, _, log, start = gate_rig
    log.write_text("old irrelevant log\n" + start + "load_tensors: offloaded 33/33 layers to GPU\n")
    with pytest.raises(ValueError):
        gate.check()


@pytest.mark.parametrize("change", ["boot", "server", "child", "reload", "rotate", "truncate"])
def test_stale_identity_or_load_is_rejected(gate_rig, change):
    gate, state, log, start = gate_rig
    gate.check()
    if change == "boot":
        state["boot"] = "other-boot"
    elif change in {"server", "child"}:
        pid = 100 if change == "server" else 101
        state["processes"][pid] = {**state["processes"][pid], "start_ticks": 99}
    elif change == "reload":
        log.write_text(log.read_text() + start + LOAD)
    elif change == "rotate":
        log.rename(log.with_suffix(".old"))
        log.write_text("old irrelevant log\n" + start + LOAD)
    else:
        log.write_text(LOAD)
    with pytest.raises(ValueError):
        gate.check()


def test_changed_logged_command_is_rejected(gate_rig):
    gate, _, log, _ = gate_rig
    log.write_text(log.read_text().replace("--port 34567", "--port 99999"))
    with pytest.raises(ValueError):
        gate.check()


@pytest.mark.parametrize("version", ["", "controlled", None, "0.34", "v0.34.0"])
def test_unknown_backend_version_cannot_select_legacy_path(version):
    with pytest.raises(ValueError):
        focused_backend.requires_load_gate(version)
