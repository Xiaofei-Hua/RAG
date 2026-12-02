"""Select and lazily load local or API embeddings according to EMBEDDING_PROVIDER."""

from __future__ import annotations

import os
import threading
from typing import Any

from utils.env_utils import (
    EMBEDDING_BATCH_SIZE,
    EMBEDDING_DEVICE,
    EMBEDDING_NORMALIZE,
    is_model_cache,
    resolve_embedding_settings,
)
from utils.log_utils import log

# Unified singleton (local or api instance). Typed as Any to avoid importing
# HuggingFaceEmbeddings at module load (it pulls torch).
_instance: Any = None
_instance_lock = threading.RLock()


def is_embedding_model_cached() -> bool:
    """Return whether the configured local path contains a saved model."""
    settings = resolve_embedding_settings()
    return settings.provider == "local" and is_model_cache(settings.model_path)


def get_embedding_model_source() -> str:
    """Return the local model path when available, otherwise the model ID."""
    return resolve_embedding_settings().model_source


def _resolve_provider() -> str:
    """Read and validate the current provider, detecting the installed stack for auto."""
    raw = os.getenv("EMBEDDING_PROVIDER", "auto").strip().lower()
    if raw == "auto":
        return "local" if _torch_available() else "api"
    if raw not in {"local", "api"}:
        raise ValueError(f"EMBEDDING_PROVIDER must be one of auto|local|api, got {raw!r}")
    return raw


def _torch_available() -> bool:
    """Check whether both torch and its LangChain adapter can be imported."""
    try:
        import langchain_huggingface  # noqa: F401
        import torch  # noqa: F401
    except ImportError:
        return False
    return True


def get_embeddings() -> Any:
    """Return the shared LangChain embedding provider selected by the current configuration."""
    global _instance
    with _instance_lock:
        if _instance is None:
            provider = _resolve_provider()
            if provider == "local":
                _instance = _get_local_embeddings()
            else:
                _instance = _get_api_embeddings()
        return _instance


def _get_local_embeddings() -> Any:
    """Use the configured BGE-M3 adapter for hybrid heads, or HuggingFaceEmbeddings for dense models."""
    try:
        import langchain_huggingface  # noqa: F401
    except ImportError as exc:
        raise ImportError(
            "Local embedding inference requires the 'local-models' extra "
            "(torch + sentence-transformers). Either run "
            "`uv sync --extra local-models`, or set EMBEDDING_PROVIDER=api "
            "to use the DashScope embedding API instead."
        ) from exc

    settings = resolve_embedding_settings("local")
    model_source = settings.model_source

    if settings.is_bge_m3:
        # BGE-M3: use the dedicated adapter (FlagModel + AutoModel, dense+sparse).
        from models.bge_m3_embeddings import get_bge_m3_embeddings

        log.info(f"Creating BGE-M3 embedding model: source={model_source}")
        return get_bge_m3_embeddings(model_path=model_source)

    from langchain_huggingface import HuggingFaceEmbeddings

    log.info(f"Creating local embedding model: source={model_source}, device={EMBEDDING_DEVICE}")
    return HuggingFaceEmbeddings(
        model_name=model_source,
        model_kwargs={"device": EMBEDDING_DEVICE},
        encode_kwargs={
            "normalize_embeddings": EMBEDDING_NORMALIZE,
            "batch_size": EMBEDDING_BATCH_SIZE,
        },
    )


def _get_api_embeddings() -> Any:
    """Construct a DashScope client from live settings and require its API key before first use."""
    api_key = os.getenv("DASHSCOPE_API_KEY", "")
    if not api_key:
        raise RuntimeError(
            "EMBEDDING_PROVIDER resolved to 'api' but DASHSCOPE_API_KEY is empty. "
            "Either set DASHSCOPE_API_KEY (runtime secret), or — for local "
            "inference — run `uv sync --extra local-models` and set "
            "EMBEDDING_PROVIDER=local."
        )
    from models.dashscope_embeddings import DashScopeEmbeddings

    base_url = os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com").rstrip("/")
    settings = resolve_embedding_settings("api")

    return DashScopeEmbeddings(
        api_key=api_key,
        base_url=base_url,
        model=settings.model,
        dimension=settings.dimension,
    )


def get_local_embeddings() -> Any:
    """Legacy alias for get_embeddings, including API deployments."""
    return get_embeddings()


def reset_embeddings(*, reset_bge: bool = True) -> None:
    """Reset the singleton so changed configuration can be applied in tests."""
    global _instance
    with _instance_lock:
        _instance = None
        if reset_bge:
            from models.bge_m3_embeddings import reset_bge_m3_embeddings

            reset_bge_m3_embeddings(reset_outer=False)


if __name__ == "__main__":
    text = "这是一个本地部署的测试文本"
    vector = get_embeddings().embed_query(text)
    print(f"provider={_resolve_provider()}, source={get_embedding_model_source()}")
    print(f"向量维度: {len(vector)}")
