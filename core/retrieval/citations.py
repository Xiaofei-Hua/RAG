"""Bounded public citation snapshots without provider URLs or storage paths."""

from __future__ import annotations

import re

from core.retrieval.scoring import finite_real, probability


def citation_snapshot(content, metadata, *, source=None, title=None, score=None):
    def text(value, limit=256):
        return value[:limit] if isinstance(value, str) and value else None

    identity = text(metadata.get("document_id"), 64)
    digest = text(metadata.get("file_hash"), 64)
    identity = identity if identity and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", identity) else None
    digest = digest if digest and re.fullmatch(r"[a-f0-9]{64}", digest) else None
    page = metadata.get("page", metadata.get("page_number"))
    section = (
        metadata.get("section")
        or metadata.get("header_path")
        or metadata.get("heading")
        or metadata.get("title_path")
    )
    if isinstance(section, list):
        section = " / ".join(item for item in section if isinstance(item, str))
    available = False
    if identity and digest:
        try:
            from documents.document_registry import get_document_registry
            from documents.originals import original_available

            record = get_document_registry().get(identity)
            available = bool(
                record and record["file_hash"] == digest and original_available(record)
            )
        except Exception:
            pass
    return {
        "content": str(content or "")[:4000],
        "source": text(source or metadata.get("source"), 500),
        "title": text(title or metadata.get("title"), 500),
        "score": probability(score),
        "retrieval_score": finite_real(metadata.get("retrieval_score")),
        "rerank_score": finite_real(metadata.get("rerank_score")),
        "rerank_applied": metadata.get("rerank_applied") is True,
        "document_id": identity,
        "file_hash": digest,
        "ingestion_generation": text(metadata.get("ingestion_generation")),
        "chunk_id": text(metadata.get("chunk_id")),
        "page": page if type(page) is int and page > 0 else None,
        "section": text(section, 500),
        "original_available": available,
    }
