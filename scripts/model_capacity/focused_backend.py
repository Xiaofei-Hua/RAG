"""Verify an owned llama-server load without relying on estimated ps memory."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
from pathlib import Path

from scripts.phm_system_eval.live_ownership import capture_process


def requires_load_gate(version):
    match = (
        re.match(r"^(\d+)\.(\d+)\.(\d+)(?:$|[-+])", version) if isinstance(version, str) else None
    )
    if match is None:
        raise ValueError("backend_version_unverified")
    return tuple(map(int, match.groups())) >= (0, 34, 0)


def boot_id():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def child_pids(pid):
    children = set()
    for task in (Path("/proc") / str(pid) / "task").iterdir():
        try:
            children.update(map(int, (task / "children").read_text().split()))
        except FileNotFoundError:
            continue
    return sorted(children)


def file_sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_load(text):
    layers = re.findall(r"offloaded (\d+)/(\d+) layers to GPU", text)
    if len(layers) != 1 or int(layers[0][0]) < 1 or layers[0][0] != layers[0][1]:
        raise ValueError("complete_layer_offload_unverified")
    for field, expected in (("n_seq_max", "1"), ("n_ctx", "65536"), ("n_ctx_seq", "65536")):
        if re.findall(rf"llama_context:\s+{field}\s*=\s*(\d+)\s*$", text, re.M) != [expected]:
            raise ValueError("actual_context_unverified")
    if re.findall(r"llama_context:\s+flash_attn\s*=\s*(\w+)", text) != ["enabled"]:
        raise ValueError("flash_attention_unverified")
    buffers = [
        {"device": device, "kind": kind, "mib": float(size)}
        for device, kind, size in re.findall(
            r":\s+(\w+)\s+(model|KV|compute|RS|output) buffer size\s*=\s*([\d.]+) MiB",
            text,
        )
    ]
    for kind in ("model", "KV", "compute"):
        if not any(b["kind"] == kind and b["device"] == "CUDA0" and b["mib"] > 0 for b in buffers):
            raise ValueError("gpu_buffer_evidence_missing")
    if not all(
        any(
            b["kind"] == kind and (b["device"].startswith("CPU") or b["device"] == "CUDA_Host")
            for b in buffers
        )
        for kind in ("model",)
    ):
        raise ValueError("cpu_model_buffer_evidence_missing")
    if not any(b["kind"] == "compute" and b["device"] == "CUDA_Host" for b in buffers):
        raise ValueError("host_compute_buffer_evidence_missing")
    if any(b["kind"] == "KV" and b["device"] != "CUDA0" and b["mib"] > 0 for b in buffers):
        raise ValueError("non_gpu_kv_buffer")
    kv_types = re.findall(r"K \((\w+)\):.*?V \((\w+)\):", text)
    if not kv_types or any(pair != ("f16", "f16") for pair in kv_types):
        raise ValueError("actual_kv_type_unverified")
    return {
        "offloaded_layers": int(layers[0][0]),
        "total_layers": int(layers[0][1]),
        "all_layers_offloaded": True,
        "physical_gpu_fraction": None,
        "buffers": buffers,
        "context_length": 65536,
        "parallel_sequences": 1,
        "kv_types": kv_types,
    }


class LoadGate:
    """Bind evidence to a fresh load and reject reloads throughout one run."""

    def __init__(self, config_path, base_url, version):
        config = json.loads(config_path.read_text())
        self.owner = json.loads(Path(config["owner"]).read_text())
        if (
            version != "0.34.0"
            or self.owner["version"]["version"] != version
            or base_url.rstrip("/") != "http://" + self.owner["configuration"]["OLLAMA_HOST"]
        ):
            raise ValueError("backend_owner_endpoint_mismatch")
        self.verify_owner()
        if file_sha(Path(self.owner["process"]["argv"][0])) != self.owner["binary_sha256"]:
            raise ValueError("backend_binary_changed")
        self.weight = Path(config["weight"]).resolve(strict=True)
        if file_sha(self.weight) != config["weight_sha256"]:
            raise ValueError("weight_sha_mismatch")
        self.weight_stat = self.weight.stat()
        self.weight_sha = config["weight_sha256"]
        self.log = Path(config["log"])
        stat = self.log.stat()
        self.log_identity = stat.st_dev, stat.st_ino
        self.offset = stat.st_size
        self.prefix_sha = file_sha(self.log)
        self.process = None
        self.load_sha = None
        if self._children():
            raise ValueError("preexisting_llama_server_must_not_be_adopted")

    def verify_owner(self):
        if (
            boot_id() != self.owner["boot_id"]
            or capture_process(self.owner["process"]["pid"]) != self.owner["process"]
        ):
            raise ValueError("backend_owner_changed")

    def _children(self):
        return [
            p
            for pid in child_pids(self.owner["process"]["pid"])
            if (p := capture_process(pid))["argv"] and Path(p["argv"][0]).name == "llama-server"
        ]

    def check(self):
        self.verify_owner()
        processes = self._children()
        if len(processes) != 1 or (self.process is not None and processes[0] != self.process):
            raise ValueError("current_llama_server_identity_unverified")
        process = processes[0]
        stat = self.log.stat()
        if (stat.st_dev, stat.st_ino) != self.log_identity or stat.st_size <= self.offset:
            raise ValueError("load_log_rotated_or_missing")
        raw = self.log.read_bytes()
        if hashlib.sha256(raw[: self.offset]).hexdigest() != self.prefix_sha:
            raise ValueError("previous_log_changed")
        text = raw[self.offset :].decode()
        starts = list(re.finditer(r'msg="starting llama-server" cmd=("(?:\\.|[^"\\])*")', text))
        if len(starts) != 1:
            raise ValueError("fresh_single_load_unverified")
        argv = shlex.split(json.loads(starts[0].group(1)))
        if argv != process["argv"]:
            raise ValueError("load_process_command_mismatch")
        for key, value in (
            ("--model", str(self.weight)),
            ("-c", "65536"),
            ("-np", "1"),
            ("--cache-type-k", "f16"),
            ("--cache-type-v", "f16"),
        ):
            if argv.count(key) != 1 or argv[argv.index(key) + 1 : argv.index(key) + 2] != [value]:
                raise ValueError("load_command_configuration_mismatch")
        weight_stat = self.weight.stat()
        if (weight_stat.st_ino, weight_stat.st_size, weight_stat.st_mtime_ns) != (
            self.weight_stat.st_ino,
            self.weight_stat.st_size,
            self.weight_stat.st_mtime_ns,
        ):
            raise ValueError("loaded_weight_changed")
        proof = parse_load(text[starts[0].end() :])
        # 固定加载指标，后续请求日志增长不改变首次加载证明。
        load_sha = hashlib.sha256(json.dumps(proof, sort_keys=True).encode()).hexdigest()
        if self.load_sha is not None and load_sha != self.load_sha:
            raise ValueError("load_metrics_changed")
        self.process, self.load_sha = process, load_sha
        return {
            **proof,
            "process": process,
            "boot_id": self.owner["boot_id"],
            "weight_sha256": self.weight_sha,
            "log_offset": self.offset,
            "log_end": len(raw),
            "log_tail_sha256": hashlib.sha256(raw[self.offset :]).hexdigest(),
        }
