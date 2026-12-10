"""Isolated real-model HTTP and memory runtime for the acceptance runner."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import time
from functools import wraps
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parents[1]

ENV_PATHS = {
    "MILVUS_DB_URI": "milvus.db",
    "EMBEDDING_REGISTRY_DB": "embedding_registry.db",
    "DOCUMENT_REGISTRY_DB": "documents.db",
    "DOCUMENT_ASSET_DIR": "originals",
    "RAPTOR_DB_PATH": "raptor.db",
    "VISUAL_INDEX_PATH": "visual_index.db",
    "PDF_ASSET_DIR": "pdf_assets",
    "SESSIONS_DB": "sessions.db",
}
MODULE_PATHS = {
    "agent.eval.inference_store:DEFAULT_DB_PATH": "inferences.db",
    "agent.eval.history:RUNS_DIR": "eval/runs",
    "agent.eval.history:HISTORY_PATH": "eval/runs/history.jsonl",
    "agent.eval.candidates:CANDIDATES_DIR": "eval/candidates",
    "agent.eval.flywheel:RETRIEVAL_MISSES_DB": "retrieval_misses.db",
    "agent.eval.judge:DEFAULT_JUDGE_CACHE_PATH": "eval/judge_cache.db",
    "agent.memory.store:DEFAULT_DB_PATH": "agent_memory.db",
    "agent.feedback.collector:DEFAULT_DB_PATH": "agent_memory.db",
    "agent.feedback.corrections:DEFAULT_DB_PATH": "agent_memory.db",
    "agent.feedback.escalation:DEFAULT_DB_PATH": "agent_memory.db",
    "documents.parent_store:DEFAULT_DB_PATH": "parent_store.db",
    "documents.graph_store:DEFAULT_DB_PATH": "graph_store.db",
    "documents.graph_store:DEFAULT_V1_BACKUP_PATH": "graph_store_v1_backup.db",
    "documents.document_registry:DEFAULT_DB_PATH": "documents.db",
    "documents.embedding_registry:DEFAULT_DB_PATH": "embedding_registry.db",
    "agent.harness.orchestrator:DEFAULT_CHECKPOINT_PATH": "checkpoints.db",
    "api.routers.documents:UPLOAD_TMP_DIR": "uploads",
    "api.routers.documents:LEGACY_MD_DIR": "legacy_md",
    "documents.originals:DOCUMENT_ASSET_DIR": "originals",
    "core.memory.redis_memory:DEFAULT_SESSION_DB_PATH": "sessions.db",
}


def runtime_environment(root: Path, model: str, embedding: str, reranker: str) -> dict:
    # 仅保留解释器与本地模型缓存所需宿主环境，杜绝继承业务凭据/测试开关。
    environment = {
        key: os.environ[key]
        for key in (
            "PATH",
            "HOME",
            "LANG",
            "LD_LIBRARY_PATH",
            "CUDA_VISIBLE_DEVICES",
        )
        if key in os.environ
    }
    environment.update(
        {
            "PYTHONPATH": str(ROOT),
            "PYTHON_DOTENV_DISABLED": "1",
            "PYTHONUNBUFFERED": "1",
            "RAG_E2E_FAKES": "0",
            "DEPLOYMENT_ENV": "development",
            "RAG_ARCHITECTURE": "configured",
            "DOMAIN_PROFILE": "general",
            "ALLOWED_ORIGINS": "http://127.0.0.1",
            "ADMIN_API_KEY": "",
            "OPENAI_BASE_URL": "http://127.0.0.1:11434/v1",
            "OPENAI_API_KEY": "ollama",
            "LLM_MODEL": model,
            "EMBEDDING_PROVIDER": "local",
            "EMBEDDING_MODEL": "BAAI/bge-m3",
            "EMBEDDING_MODEL_PATH": str(Path(embedding).resolve()),
            "RERANKER_MODEL_PATH": str(Path(reranker).resolve()),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "COLLECTION_NAME": "acceptance",
            "RETRIEVAL_CACHE_NAMESPACE": root.name,
            "RAPTOR_ENABLED": "false",
            "COLPALI_ENABLED": "false",
            "GRAPH_RAG_ENABLED": "false",
            "GRAPH_PPR_ENABLED": "false",
            "COLBERT_RERANK_ENABLED": "false",
            "QUERY_TRANSFORM_ENABLED": "false",
            "RETRIEVAL_WORKFLOW_ENABLED": "true",
            "RETRIEVAL_CANDIDATE_FUNNEL_ENABLED": "true",
            "EXTERNAL_API_TOOLS_ENABLED": "false",
            "OTEL_ENABLED": "false",
        }
    )
    environment.update({key: str(root / relative) for key, relative in ENV_PATHS.items()})
    return environment


def configure(root: Path, *, local_required: bool = True) -> dict:
    from models.inference_engine import local_inference_engine
    from scripts.acceptance_support import validate_paths

    if os.environ.get("PYTHON_DOTENV_DISABLED") != "1":
        raise ValueError("acceptance runtime requires isolated environment before imports")
    endpoint = os.environ.get("OPENAI_BASE_URL")
    configured_engine = os.environ.get("LLM_INFERENCE_ENGINE", "")
    if local_required and (
        os.environ.get("EMBEDDING_PROVIDER") != "local"
        or (
            endpoint != "http://127.0.0.1:11434/v1"
            and local_inference_engine(endpoint) != configured_engine
        )
    ):
        raise ValueError("acceptance runtime requires local model endpoint")
    if not root.is_dir() or any(name in sys.modules for name in ("api.main", "utils.env_utils")):
        raise ValueError("acceptance runtime must configure a fresh process")
    paths = {key: os.environ[key] for key in ENV_PATHS}
    validate_paths(root, paths)
    os.chdir(root)
    for identity, relative in MODULE_PATHS.items():
        module_name, attr = identity.split(":")
        module = importlib.import_module(module_name)
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        value = target if isinstance(getattr(module, attr), Path) else str(target)
        setattr(module, attr, value)
        paths[identity] = getattr(module, attr)
    from utils import env_utils

    paths["effective_milvus"] = env_utils.MILVUS_URI
    validate_paths(root, paths)
    if (
        local_required
        and env_utils.resolve_embedding_settings().model_source
        != os.environ["EMBEDDING_MODEL_PATH"]
    ):
        raise ValueError("local embedding assets unavailable")
    from core.memory import redis_memory

    redis_memory._memory_instance = redis_memory.RedisSessionMemory(
        redis_client=redis_memory._SQLiteStore(str(root / "sessions.db"))
    )
    public = {key: str(value) for key, value in paths.items()}
    (root / "effective_paths.json").write_text(json.dumps(public, indent=2))
    return public


def loaded_identity() -> dict:
    from core.rag_architecture import PERSONAL_OPTIONS, enabled
    from core.retrieval import reranker
    from models import embedding_models, llm_models

    embedding = embedding_models._instance
    ranker = reranker._reranker
    llm = llm_models._llm_instance
    endpoint = getattr(llm, "openai_api_base", None)
    return {
        "embedding": getattr(embedding, "model_path", getattr(embedding, "model_name", None)),
        "embedding_class": type(embedding).__name__ if embedding is not None else None,
        "reranker": ranker.config.model_source
        if ranker is not None and ranker._model is not None
        else None,
        "llm": getattr(llm, "model_name", None),
        "llm_matches_endpoint": bool(endpoint)
        and str(endpoint).rstrip("/") == os.environ.get("OPENAI_BASE_URL", "").rstrip("/"),
        "session_backend": "isolated_sqlite",
        "architecture": {
            "selector": os.getenv("RAG_ARCHITECTURE") or "auto",
            "explicit_options": sorted(key for key in PERSONAL_OPTIONS if key in os.environ),
            "effective_options": {key: enabled(key) for key in PERSONAL_OPTIONS},
        },
    }


def serialize_ingestion(process, lock):
    """Keep fixture publication and cleanup within one setup operation."""

    @wraps(process)
    def serialized(*args, **kwargs):
        with lock:
            return process(*args, **kwargs)

    return serialized


def install_identity_probe(app, *, preparation_lock=None) -> None:
    from fastapi.routing import APIRoute

    def ready_identity():
        if preparation_lock is None:
            return loaded_identity()
        with preparation_lock:
            return loaded_identity()

    app.router.routes.insert(
        0,
        APIRoute("/_acceptance/identity", ready_identity, methods=["GET"], include_in_schema=False),
    )


def memory_measurement(root: Path) -> None:
    from agent.memory.store import MemoryStore
    from agent.memory.types import MemoryEntry, MemoryQuery
    from models import embedding_models

    real = embedding_models.get_local_embeddings()

    class Counted:
        model_path = real.model_path
        documents = 0
        queries = 0

        def embed_documents(self, texts):
            self.documents += len(texts)
            return real.embed_documents(texts)

        def embed_query(self, text):
            self.queries += 1
            return real.embed_query(text)

    counted = Counted()
    original_getter = embedding_models.get_local_embeddings
    embedding_models.get_local_embeddings = lambda: counted
    rows = []
    try:
        for count in (0, 50, 500):
            store = MemoryStore(str(root / f"memory-{count}.db"))
            try:
                for i in range(count):
                    store.store(
                        MemoryEntry(id=str(i), content=f"设备编号{i}，维护周期为{i + 10}天。")
                    )
                for temperature in ("document_vectors_cold", "document_vectors_warm"):
                    before = (counted.documents, counted.queries)
                    started = time.perf_counter()
                    found = store.retrieve_semantic(
                        MemoryQuery(query="设备编号10维护周期", limit=5)
                    )
                    rows.append(
                        {
                            "count": count,
                            "cache": temperature,
                            "latency_ms": (time.perf_counter() - started) * 1000,
                            "returned": len(found) if found is not None else None,
                            "documents_encoded": counted.documents - before[0],
                            "queries_encoded": counted.queries - before[1],
                        }
                    )
            finally:
                store.close()
    finally:
        embedding_models.get_local_embeddings = original_getter
    (root / "memory.json").write_text(
        json.dumps({"samples": rows, "loaded": loaded_identity()}, indent=2)
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--memory", action="store_true")
    parser.add_argument("--benchmark", action="store_true")
    args, remaining = parser.parse_known_args()
    root = args.root.resolve()
    configure(root, local_required=not args.benchmark)
    if args.benchmark:
        from scripts.acceptance_support import weights_identity
        from scripts.run_benchmark import main as benchmark
        from scripts.run_paired_benchmark import _worktree_fingerprint
        from utils.env_utils import (
            RERANKER_ENABLED,
            RERANKER_MODEL_PATH,
            resolve_embedding_settings,
        )

        def identity():
            return {
                "code": _worktree_fingerprint(),
                "embedding": weights_identity(resolve_embedding_settings().model_source),
                "reranker": weights_identity(RERANKER_MODEL_PATH)
                if RERANKER_ENABLED
                else {"identity": "disabled"},
            }

        before = identity()
        result = benchmark(remaining)
        after, loaded = identity(), loaded_identity()
        known = (
            before["code"] != "unavailable"
            and before["embedding"]["identity"] != "unknown"
            and before["reranker"]["identity"] != "unknown"
        )
        comparable = bool(
            known
            and before == after
            and loaded["embedding"] == before["embedding"].get("resolved")
            and (not RERANKER_ENABLED or loaded["reranker"] == before["reranker"].get("resolved"))
        )
        (root / "model_identity.json").write_text(
            json.dumps(
                {
                    "before": before,
                    "after": after,
                    "loaded": loaded,
                    "comparison_eligible": comparable,
                },
                indent=2,
            )
        )
        raise SystemExit(result)
    elif remaining:
        parser.error("unexpected arguments")
    elif args.memory:
        memory_measurement(root)
    else:
        if os.environ.get("CONTROL_EXPERIMENT_CAPTURE") == "true":
            from scripts.model_profile import install_public_input_capture

            install_public_input_capture(root / "model-inputs.jsonl")
        import uvicorn

        from api.main import app
        from api.routers import documents

        preparation_lock = Lock()
        documents._process_document = serialize_ingestion(
            documents._process_document, preparation_lock
        )
        install_identity_probe(app, preparation_lock=preparation_lock)
        uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
