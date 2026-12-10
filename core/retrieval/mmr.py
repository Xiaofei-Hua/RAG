"""Maximal marginal relevance over local embeddings and pool-normalized retrieval scores."""

from __future__ import annotations

import numpy as np
from langchain_core.documents import Document

from utils.log_utils import log

__all__ = ["mmr_rerank", "DEFAULT_LAMBDA"]


DEFAULT_LAMBDA = 0.7  # 1.0 = pure relevance, 0.0 = pure diversity


def _embeddings():
    """Lazy access to the shared BGE embedding model."""
    from models.embedding_models import get_local_embeddings

    return get_local_embeddings()


def mmr_rerank(
    query: str,
    documents: list[Document],
    top_k: int = 4,
    lambda_: float = DEFAULT_LAMBDA,
    fetch_k: int | None = None,
    query_vector: list[float] | np.ndarray | None = None,
) -> list[Document]:
    """Choose diverse evidence, reusing the query vector when available."""
    if len(documents) <= 1 or top_k <= 1:
        return documents[: max(1, top_k)]
    limit = fetch_k if fetch_k and fetch_k < len(documents) else 4 * top_k
    pool = documents[:limit]
    try:
        emb = _embeddings()
    except Exception as e:
        log.debug(f"MMR embeddings unavailable, returning relevance order: {e}")
        return documents[:top_k]
    try:
        from models.bge_m3_embeddings import BGEM3Embeddings

        texts = [d.page_content for d in pool]
        doc_vecs = (
            emb.embed_mmr_batch(texts)
            if isinstance(emb, BGEM3Embeddings)
            else np.asarray(emb.embed_documents(texts), dtype=np.float32)
        )
        q_vec = np.asarray(
            query_vector if query_vector is not None else emb.embed_query(query), dtype=np.float32
        )
    except Exception as e:
        log.debug(f"MMR embedding failed, returning relevance order: {e}")
        return pool[:top_k]
    if (
        not pool
        or doc_vecs.ndim != 2
        or q_vec.ndim != 1
        or doc_vecs.shape != (len(pool), q_vec.size)
    ):
        return pool[:top_k]

    norms = np.linalg.norm(doc_vecs, axis=1)
    q_norm = np.linalg.norm(q_vec) or 1.0
    relevance = (doc_vecs @ q_vec) / (norms * q_norm + 1e-9)
    scores = _norm_scores([d.metadata.get("rerank_score", d.metadata.get("score")) for d in pool])
    if scores.max() > 0:
        relevance = 0.5 * relevance + 0.5 * scores
    normalized = doc_vecs / np.where(norms == 0, 1.0, norms)[:, None]
    similarity = normalized @ normalized.T

    selected = []
    available = np.ones(len(pool), dtype=bool)
    redundancy = 0.0
    for _ in range(min(top_k, len(pool))):
        values = lambda_ * relevance - (1.0 - lambda_) * redundancy
        eligible = available & (values > -np.inf)
        if not eligible.any():
            break
        best = int(np.argmax(np.where(eligible, values, -np.inf)))
        # 第一列允许负相似度，之后只更新每个候选的最大冗余度。
        column = similarity[:, best]
        redundancy = np.maximum(redundancy, column) if selected else column
        selected.append(pool[best])
        available[best] = False
    return selected


def _norm_scores(raw_scores) -> np.ndarray:
    """Normalize relative scores within the candidate pool, including negative logits."""
    numeric = []
    for s in raw_scores:
        try:
            numeric.append(float(s))
        except (TypeError, ValueError):
            numeric.append(None)
    present = [v for v in numeric if v is not None]
    if not present:
        return np.zeros(len(numeric), dtype=np.float32)
    fill = min(present)
    vals = np.array([fill if v is None else v for v in numeric], dtype=np.float32)
    lo, hi = float(vals.min()), float(vals.max())
    if hi - lo < 1e-9:
        # All equal: no discriminative signal; treat as uniform (0.5 mid-band).
        return np.full(len(vals), 0.5, dtype=np.float32)
    return (vals - lo) / (hi - lo)
