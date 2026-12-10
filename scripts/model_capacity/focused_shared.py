"""Verify an explicitly prewarmed, owned RAG process during shared GPU evaluation."""

from pathlib import Path

from scripts.phm_system_eval.live_ownership import capture_process

PROC_DIR = Path("/proc")
BOOT_ID = PROC_DIR / "sys/kernel/random/boot_id"


def verify_shared(proof, client):
    process = capture_process(proof["process"]["pid"])
    if process != proof["process"] or BOOT_ID.read_text().strip() != proof["boot_id"]:
        raise ValueError("shared_process_identity_changed")
    raw = (PROC_DIR / str(process["pid"]) / "environ").read_bytes()
    env = dict(item.decode().split("=", 1) for item in raw.split(b"\0") if b"=" in item)
    config = {key: env.get(key) for key in ("BGE_M3_DEVICE", "RERANKER_DEVICE")}
    if config != proof["config"] or config != {"BGE_M3_DEVICE": "cuda", "RERANKER_DEVICE": "cpu"}:
        raise ValueError("shared_device_config_changed")
    response = client.get("http://127.0.0.1:8000/api/admin/health")
    response.raise_for_status()
    health = response.json()
    reranker, milvus = (health["services"][name]["details"] for name in ("reranker", "milvus"))
    if (
        reranker.get("loaded") is not True
        or reranker.get("device") != "cpu"
        or reranker.get("degraded") is not False
        or milvus.get("connected") is not True
        or milvus.get("embedding_compatible") is not True
    ):
        raise ValueError("shared_rag_not_ready")
    return {"process": process, "config": config, "health": health}
