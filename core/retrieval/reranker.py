"""Cross-encoder reranking with lazy loading and runtime status."""

from __future__ import annotations

import asyncio
import copy
import hashlib
import inspect
import json
import math
import os
import threading
from dataclasses import dataclass, field
from numbers import Real
from pathlib import Path
from uuid import uuid4

from langchain_core.documents import Document

from core.retrieval.cache import LRUCache
from utils.env_utils import (
    RERANKER_BATCH_SIZE,
    RERANKER_DEVICE,
    RERANKER_MODEL,
    RERANKER_MODEL_PATH,
    RERANKER_TOP_K,
)
from utils.log_utils import log

__all__ = [
    "Reranker",
    "RerankerConfig",
    "get_reranker",
    "get_reranker_model_source",
    "is_reranker_model_cached",
]


def get_reranker_model_source() -> str:
    """Prefer an explicitly configured local directory over a Hub model ID."""
    if RERANKER_MODEL_PATH and Path(RERANKER_MODEL_PATH).is_dir():
        return RERANKER_MODEL_PATH
    return RERANKER_MODEL


_cache_status: dict[str, bool] = {}
_cache_status_lock = threading.Lock()


def is_reranker_model_cached(
    model_name: str = RERANKER_MODEL,
    model_path: str = RERANKER_MODEL_PATH,
    *,
    refresh: bool = False,
) -> bool:
    """Return whether the configured reranker is available without a download."""
    if model_path and Path(model_path).is_dir():
        return True
    with _cache_status_lock:
        if not refresh and model_name in _cache_status:
            return _cache_status[model_name]

    try:
        from huggingface_hub import scan_cache_dir

        cached = any(repo.repo_id == model_name for repo in scan_cache_dir().repos)
    except Exception:
        cached = False

    with _cache_status_lock:
        _cache_status[model_name] = cached
    return cached


def _mark_reranker_model_cached(model_name: str) -> None:
    with _cache_status_lock:
        _cache_status[model_name] = True


def _score_cache_capacity(value: object) -> int:
    try:
        return max(0, min(16384, int(value))) if not isinstance(value, bool) else 0
    except (TypeError, ValueError, OverflowError):
        return 0


def _valid_score(value: object) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)


@dataclass
class RerankerConfig:
    model_name: str = RERANKER_MODEL
    model_path: str = RERANKER_MODEL_PATH
    device: str = RERANKER_DEVICE
    top_k: int = RERANKER_TOP_K
    batch_size: int = RERANKER_BATCH_SIZE
    score_cache_size: int = field(
        default_factory=lambda: _score_cache_capacity(os.getenv("RERANKER_SCORE_CACHE_SIZE", "0"))
    )

    def __post_init__(self) -> None:
        self.score_cache_size = _score_cache_capacity(self.score_cache_size)
        if self.model_name != RERANKER_MODEL and self.model_path == RERANKER_MODEL_PATH:
            self.model_path = ""

    @property
    def model_source(self) -> str:
        if self.model_path and Path(self.model_path).is_dir():
            return self.model_path
        return self.model_name


class Reranker:
    """Lazy-loaded cross-encoder with graceful retrieval-order fallback."""

    def __init__(self, config: RerankerConfig | None = None):
        self.config = config or RerankerConfig()
        self._model = None
        self._load_attempted = False
        self._load_error: str | None = None
        self._load_lock = threading.Lock()
        self._score_cache = LRUCache(maxsize=self.config.score_cache_size)
        self._score_lock = threading.Lock()
        self._score_owner = None
        self._score_owner_seen = False
        self._score_epoch = 0
        self._instance_id = uuid4().hex
        log.debug(f"Reranker initialized: model={self.config.model_source}")

    def load(self) -> bool:
        """Load the model once. Hub model IDs download into Hugging Face cache."""
        if self._model is not None:
            return True
        with self._load_lock:
            if self._model is not None:
                return True
            if self._load_attempted:
                return False
            self._load_attempted = True
            try:
                from sentence_transformers import CrossEncoder
                from torch.nn import Identity

                parameters = inspect.signature(CrossEncoder).parameters
                if "activation_fn" in parameters:
                    activation_key = "activation_fn"
                elif "default_activation_function" in parameters:
                    activation_key = "default_activation_function"
                else:
                    raise ValueError("CrossEncoder activation contract unavailable")
                self._model = CrossEncoder(
                    self.config.model_source,
                    device=self.config.device,
                    **{activation_key: Identity()},
                )
                _mark_reranker_model_cached(self.config.model_name)
                self._load_error = None
                log.info(f"Reranker model loaded: {self.config.model_source}")
                return True
            except Exception as exc:
                self._load_error = type(exc).__name__
                log.warning(f"Failed to load reranker model: {self._load_error}")
                return False

    def _clear_scores(self) -> None:
        try:
            self._score_cache.clear()
        except Exception as exc:
            log.debug(f"Reranker cache clear bypassed: {type(exc).__name__}")

    def _score_context(self) -> tuple[object, str]:
        with self._score_lock:
            model = self._model
            if model is not self._score_owner:
                if self._score_owner_seen:
                    self._score_epoch += 1
                    self._clear_scores()
                self._score_owner = model
                self._score_owner_seen = True
            return model, f"raw-logit-v1:{self._instance_id}:{self._score_epoch}"

    @property
    def cache_identity(self) -> str:
        """Identify the scoring generation without triggering model loading."""
        return self._score_context()[1]

    def clear_score_cache(self) -> None:
        """Invalidate scores after in-place model changes, including outer caches."""
        with self._score_lock:
            self._score_epoch += 1
            self._clear_scores()

    def _predict_scores(self, model, pairs: list[tuple[str, str]]) -> list[float]:
        scores = list(
            model.predict(
                pairs,
                batch_size=self.config.batch_size,
                show_progress_bar=False,
            )
        )
        if len(scores) != len(pairs) or any(not _valid_score(score) for score in scores):
            raise ValueError("Invalid reranker score batch")
        return [float(score) for score in scores]

    def _scores(self, pairs: list[tuple[str, str]]) -> list[float]:
        model, identity = self._score_context()
        if not self.config.score_cache_size:
            return self._predict_scores(model, pairs)
        keys = [
            hashlib.sha256(
                json.dumps(
                    [identity, query, text],
                    ensure_ascii=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            for query, text in pairs
        ]
        values: dict[str, float] = {}
        missing: dict[str, tuple[str, str]] = {}
        for key, pair in zip(keys, pairs):
            if key in values or key in missing:
                continue
            try:
                cached = self._score_cache.get(key)
                if _valid_score(cached):
                    values[key] = float(cached)
                    continue
            except Exception as exc:
                log.debug(f"Reranker cache read bypassed: {type(exc).__name__}")
            missing[key] = pair
        if missing:
            fresh = dict(zip(missing, self._predict_scores(model, list(missing.values()))))
            values.update(fresh)
            with self._score_lock:
                current_identity = f"raw-logit-v1:{self._instance_id}:{self._score_epoch}"
                if model is self._model and identity == current_identity:
                    for key, score in fresh.items():
                        try:
                            self._score_cache.put(key, score)
                        except Exception as exc:
                            log.debug(f"Reranker cache write bypassed: {type(exc).__name__}")
                            break
        return [values[key] for key in keys]

    async def aload(self) -> bool:
        """Load without blocking the event loop."""
        return await asyncio.to_thread(self.load)

    def status(self) -> dict:
        """Return runtime state without triggering a model download."""
        loaded = self._model is not None
        # "degraded" = load was attempted but failed and is now sticky for the
        # process lifetime (see _load_attempted). Every retrieval then falls back
        # to RRF order — retrieval still works, but precision reranking is off.
        # Surfaced so /api/admin/health can alert on it rather than silently
        # serving lower-quality results (critic F-RS-002).
        degraded = (not loaded) and self._load_attempted and self._load_error is not None
        return {
            "model": self.config.model_name,
            "model_source": self.config.model_source,
            "device": self.config.device,
            "cached": is_reranker_model_cached(
                self.config.model_name,
                self.config.model_path,
            ),
            "load_attempted": self._load_attempted,
            "loaded": loaded,
            "degraded": degraded,
            "load_error": self._load_error,
            "score_cache": self._score_cache.stats(),
        }

    @staticmethod
    def _clear_producer_scores(metadata: dict) -> None:
        for key in (
            "rerank_score",
            "rerank_prob",
            "rerank_probability",
            "rerank_error",
            "rerank_output_space",
        ):
            metadata.pop(key, None)

    @staticmethod
    def _fallback_documents(
        documents: list[Document],
        top_k: int,
        error: str | None = None,
    ) -> list[Document]:
        results = []
        for doc in documents[:top_k]:
            try:
                result = doc.model_copy(deep=True)
            except Exception:
                metadata = {}
                for key, value in doc.metadata.items():
                    try:
                        metadata[key] = copy.deepcopy(value)
                    except Exception:
                        continue
                result = Document(id=doc.id, page_content=doc.page_content, metadata=metadata)
            metadata = result.metadata
            Reranker._clear_producer_scores(metadata)
            metadata["rerank_applied"] = False
            if error:
                metadata["rerank_error"] = error
            results.append(result)
        return results

    def rerank(
        self,
        query: str,
        documents: list[Document],
        top_k: int | None = None,
    ) -> list[Document]:
        if not documents:
            return []
        top_k = top_k or self.config.top_k

        if not self.load():
            return self._fallback_documents(documents, top_k, self._load_error)

        try:
            pairs = [
                (
                    query,
                    doc.metadata.get("index_text", doc.page_content)
                    if isinstance(doc.metadata.get("index_text", doc.page_content), str)
                    else doc.page_content,
                )
                for doc in documents
            ]
            scores = self._scores(pairs)
            activation = getattr(self._model, "activation_fn", None)
            if activation is None:
                activation = getattr(self._model, "default_activation_function", None)
            kind = type(activation)
            space = None
            if kind.__module__ == "torch.nn.modules.activation" and kind.__name__ == "Sigmoid":
                space = "probability"
            elif kind.__module__ == "torch.nn.modules.linear" and kind.__name__ == "Identity":
                space = "logit"
            scored_docs = sorted(zip(documents, scores), key=lambda item: item[1], reverse=True)

            results = []
            for doc, score in scored_docs[:top_k]:
                result = doc.model_copy(deep=True)
                metadata = result.metadata
                self._clear_producer_scores(metadata)
                # Preserve the upstream retrieval score (e.g. RRF) under its
                # own key so downstream stages (MMR) still see it; previously
                # the raw cross-encoder logit overwrote "score", which broke
                # MMR's score-blending (negative logits got clamped to 0).
                if "score" not in metadata:
                    metadata["score"] = 0.0
                metadata["retrieval_score"] = metadata.get("score", 0.0)
                if space:
                    metadata["rerank_output_space"] = space
                metadata["rerank_score"] = float(score)
                metadata["rerank_applied"] = True
                results.append(result)
            log.debug(f"Reranked {len(documents)} documents -> {len(results)}")
            return results
        except Exception as exc:
            log.warning(f"Reranking failed: {type(exc).__name__}")
            return self._fallback_documents(documents, top_k, type(exc).__name__)

    async def arerank(
        self,
        query: str,
        documents: list[Document],
        top_k: int | None = None,
    ) -> list[Document]:
        return await asyncio.to_thread(self.rerank, query, documents, top_k)


_reranker: Reranker | None = None
_reranker_lock = threading.Lock()


def get_reranker() -> Reranker:
    global _reranker
    if _reranker is None:
        with _reranker_lock:
            if _reranker is None:
                _reranker = Reranker()
    return _reranker
