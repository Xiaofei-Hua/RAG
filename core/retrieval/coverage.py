"""Scoped facet support tied to the exact evidence retained for generation."""

from __future__ import annotations

import hashlib

from langchain_core.documents import Document

from core.retrieval.scoring import probability, raw_logit_probability

MIN_RELEVANCE = 0.35


def facet_id(facet: str, scope: str = "") -> str:
    raw = scope + "\n" + " ".join(facet.split())
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def evidence_relevance(document: Document) -> float | None:
    metadata = document.metadata
    for key in ("rerank_probability", "grade_score"):
        value = probability(metadata.get(key))
        if value is not None:
            return value
    if metadata.get("rerank_applied") is True:
        return raw_logit_probability(metadata.get("rerank_score"))
    return None


def mark_facet(
    document: Document,
    identity: str,
    facet: str,
    *,
    anchor: str = "",
    attribute: str = "",
    peers: tuple[str, ...] = (),
) -> Document:
    content = document.page_content
    complete = 0 < len(content) <= 4000
    if complete and anchor:
        try:
            from core.retrieval.comparison import comparison_witness

            complete = comparison_witness(content, anchor, attribute, peers)
        except Exception:
            complete = False
    return Document(
        page_content=content,
        metadata={
            **document.metadata,
            "matched_facets": [facet],
            "facet_support": [
                {
                    "facet_id": identity,
                    "score": evidence_relevance(document) if complete else None,
                    "content": content if complete else "",
                }
            ],
        },
    )


def merge_support(*groups: object) -> list[dict]:
    combined: dict[tuple[str, str], dict] = {}
    for group in groups:
        for record in group[:64] if isinstance(group, list) else []:
            if not isinstance(record, dict):
                continue
            identity, content = record.get("facet_id"), record.get("content")
            if not isinstance(identity, str) or not identity or not isinstance(content, str):
                continue
            if len(content) > 4000:
                content = ""
            score = probability(record.get("score")) if content else None
            key = identity, content
            before = combined.get(key, {}).get("score")
            if key not in combined or (score is not None and (before is None or score > before)):
                combined[key] = {"facet_id": identity, "content": content, "score": score}
    return list(combined.values())[:64]


def coverage(
    documents: list[Document], required: list[str], threshold: float = MIN_RELEVANCE
) -> dict:
    known, supported = set(), set()
    for document in documents:
        for record in merge_support(document.metadata.get("facet_support")):
            score, content = record["score"], record["content"]
            if content and content in document.page_content and score is not None:
                known.add(record["facet_id"])
                if score >= threshold:
                    supported.add(record["facet_id"])
    return {
        "required": required,
        "supported": [identity for identity in required if identity in supported],
        "missing": [identity for identity in required if identity not in supported],
        "unknown": [identity for identity in required if identity not in known],
    }


def recheck_coverage(documents: list[Document], diagnostics: dict | None) -> dict | None:
    if not isinstance(diagnostics, dict):
        return diagnostics
    plan = diagnostics.get("plan", {})
    if not isinstance(plan, dict) or (not plan.get("facet_count") and not plan.get("facet_ids")):
        return dict(diagnostics)
    required = plan.get("facet_ids")
    if (
        not isinstance(required, list)
        or not required
        or len(required) > 64
        or any(not isinstance(value, str) or not value for value in required)
        or type(plan.get("facet_count")) is not int
        or plan["facet_count"] != len(set(required))
    ):
        return {
            **diagnostics,
            "state": diagnostics.get("state", "weak")
            if diagnostics.get("should_generate") is False
            else "weak",
            "should_generate": False,
            "degraded": True,
            "coverage_reason": "facet_identity_unavailable",
        }
    summary = coverage(documents, list(dict.fromkeys(required)))
    updated = {
        **diagnostics,
        "facet_coverage": summary,
        "document_count": len(documents),
        "degraded": bool(diagnostics.get("degraded") or summary["unknown"]),
    }
    if summary["missing"] and diagnostics.get("should_generate") is not False:
        updated.update(state="weak", should_generate=False, coverage_reason="facet_gap")
    return updated
