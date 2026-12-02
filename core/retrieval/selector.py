"""Facet- and parent-aware final evidence selection."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from langchain_core.documents import Document

from core.retrieval.coverage import evidence_relevance, merge_support

__all__ = ["select_evidence"]


def select_evidence(
    documents: Sequence[Document],
    *,
    final_k: int,
    selection_k: int | None = None,
    facets: Sequence[str] = (),
) -> list[Document]:
    """Select distinct parents/orphans while retaining the full backfill reservoir."""
    if not documents or final_k <= 0:
        return []
    ranked = []
    by_child = {}
    for document in documents:
        key = (_evidence_key(document), document.page_content)
        if document.metadata.get("facet_support") and key in by_child:
            previous = by_child[key]
            support = merge_support(
                previous.metadata.get("facet_support"), document.metadata.get("facet_support")
            )
            matched = list(
                dict.fromkeys(
                    [
                        *previous.metadata.get("matched_facets", []),
                        *document.metadata.get("matched_facets", []),
                    ]
                )
            )
            old_score, new_score = evidence_relevance(previous), evidence_relevance(document)
            if new_score is not None and (old_score is None or new_score > old_score):
                # 合并后绝对筛选应使用最佳已知命中的元数据，而非先到查询的弱分。
                previous.metadata = dict(document.metadata)
            previous.metadata["facet_support"] = support
            previous.metadata["matched_facets"] = matched
        else:
            copied = Document(page_content=document.page_content, metadata=dict(document.metadata))
            ranked.append(copied)
            by_child[key] = copied
    selected: list[Document] = []
    selected_keys: set = set()

    def add(document: Document) -> bool:
        key = _evidence_key(document)
        if key in selected_keys:
            return False
        selected.append(document)
        selected_keys.add(key)
        return True

    # Facet coverage may inspect the full ranked reservoir so a lower-ranked
    # missing facet is not hidden by the primary selection target.
    def supports(document, facet):
        support = document.metadata.get("facet_support")
        if support:
            return any(
                record["facet_id"] == facet
                and record["score"] is not None
                and record["score"] >= 0.35
                and record["content"] in document.page_content
                for record in merge_support(support)
            )
        matched = document.metadata.get("matched_facets", ())
        return facet in ((matched,) if isinstance(matched, str) else matched)

    for facet in _unique_nonempty(facets):
        if any(supports(document, facet) for document in selected):
            continue
        for document in ranked:
            if supports(document, facet) and add(document):
                break
        if len(selected) >= final_k:
            return selected[:final_k]

    # 依原始顺序回填，直到取够不重复的父段或穷尽候选。
    for document in ranked:
        add(document)
        if len(selected) >= final_k:
            break
    return selected[:final_k]


def _evidence_key(document: Document) -> str | tuple:
    metadata = document.metadata if isinstance(document.metadata, dict) else {}
    parent_id = metadata.get("parent_id")
    if metadata.get("facet_support"):
        return (
            "facet",
            *(
                str(metadata.get(k) or "")
                for k in ("source", "document_id", "ingestion_generation", "file_hash")
            ),
            str(metadata.get("chunk_id") or metadata.get("id") or metadata.get("page") or ""),
            document.page_content,
        )
    if parent_id:
        return f"parent:{parent_id}"
    explicit = metadata.get("chunk_id") or metadata.get("id")
    if explicit:
        return f"chunk:{explicit}"
    raw = "|".join(
        (
            str(metadata.get("source", "")),
            str(metadata.get("page", "")),
            document.page_content,
        )
    )
    return "orphan:" + hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _unique_nonempty(values: Sequence[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(value.strip() for value in values if value and value.strip()))
