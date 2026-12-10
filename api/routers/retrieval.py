"""
Retrieval Router — 知识库向量/关键词检索

提供三种检索策略，全部不调用 LLM，仅做知识库匹配：
- 混合检索 (dense + active sparse backend + RRF/optional rerank)
- 纯向量检索 (dense only)
- 纯关键词检索 (BM25 sparse only)

These are low-level retrieval endpoints. Chat Fast/Thinking and MCP
rag_retrieve use the higher-level RetrievalWorkflow instead.
"""

from __future__ import annotations

import asyncio
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from utils.log_utils import log

router = APIRouter()


# =============================================================================
# Request / Response Models
# =============================================================================


class RetrievalRequest(BaseModel):
    query: str = Field(..., min_length=1, description="检索查询文本")
    top_k: int = Field(5, ge=1, le=50, description="返回结果数量")


class RetrievedDocument(BaseModel):
    content: str
    source: str = ""
    title: str = ""
    score: float = 0.0
    retrieval_score: float | None = None
    rerank_score: float | None = None
    rerank_applied: bool = False


class RetrievalResponse(BaseModel):
    query: str
    results: list[RetrievedDocument]
    total: int
    retrieval_time_ms: float


# =============================================================================
# Helpers
# =============================================================================


def _build_response(query: str, results, elapsed_ms: float) -> RetrievalResponse:
    docs = []
    for r in results:
        if hasattr(r, "page_content"):
            content = r.page_content
            meta = getattr(r, "metadata", {})
            score = meta.get("score", 0.0)
        elif hasattr(r, "text"):
            content = r.text
            score = getattr(r, "score", 0.0)
            meta = getattr(r, "metadata", {})
        elif hasattr(r, "document"):
            doc = r.document
            content = doc.page_content
            score = r.score
            meta = doc.metadata
        else:
            continue
        docs.append(
            RetrievedDocument(
                content=content,
                source=meta.get("source", ""),
                title=meta.get("title", ""),
                score=score,
                retrieval_score=meta.get("retrieval_score"),
                rerank_score=meta.get("rerank_score"),
                rerank_applied=bool(meta.get("rerank_applied", False)),
            )
        )
    return RetrievalResponse(
        query=query,
        results=docs,
        total=len(docs),
        retrieval_time_ms=elapsed_ms,
    )


async def _retrieve(req, operation, failure):
    started = time.perf_counter()
    try:
        results = await operation()
    except Exception:
        log.exception("Retrieval failed: {}", failure)
        raise HTTPException(500, failure)
    return _build_response(req.query, results, (time.perf_counter() - started) * 1000)


# =============================================================================
# Endpoints
# =============================================================================


@router.post("", response_model=RetrievalResponse)
async def hybrid_retrieve(req: RetrievalRequest):
    """
    混合检索 — dense + 当前 sparse backend，RRF 融合并可选重排。

    适用场景：通用检索，兼顾语义匹配和关键词精确匹配。
    """
    from core.retrieval.hybrid_retriever import get_hybrid_retriever

    retriever = get_hybrid_retriever()
    return await _retrieve(
        req, lambda: retriever.aretrieve(req.query, top_k=req.top_k), "检索失败，请稍后重试"
    )


@router.post("/dense", response_model=RetrievalResponse)
async def dense_retrieve(req: RetrievalRequest):
    """
    纯向量检索 — 仅 dense embedding 相似度搜索，不经过 BM25。

    适用场景：语义匹配优先，如「意思相近但关键词不同」的查询。
    """
    from documents.milvus_db import get_milvus_manager

    manager = get_milvus_manager()
    return await _retrieve(
        req,
        lambda: asyncio.to_thread(manager.search, query=req.query, top_k=req.top_k),
        "向量检索失败，请稍后重试",
    )


@router.post("/sparse", response_model=RetrievalResponse)
async def sparse_retrieve(req: RetrievalRequest):
    """
    纯 BM25 关键词检索 — 仅词频匹配，不使用向量。

    适用场景：精确关键词匹配，如标识符、型号、错误代码。
    """
    from core.retrieval.hybrid_retriever import get_hybrid_retriever

    retriever = get_hybrid_retriever()

    def search():
        # 首次水合和本次查询在同一工作线程内完成。
        return retriever.sparse_retriever.retrieve(req.query, top_k=req.top_k)

    return await _retrieve(req, lambda: asyncio.to_thread(search), "BM25 检索失败，请稍后重试")
