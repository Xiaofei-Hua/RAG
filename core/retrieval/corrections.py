"""Shared, fail-safe human-example evidence selection."""

from __future__ import annotations

import os

from langchain_core.documents import Document

from core.context.token_budget import estimate_tokens
from utils.log_utils import log

CONFLICT_NOTICE = "人工纠错与文档可能存在差异，请核对适用条件和版本。"


def add_conflict_notice(answer: str, evidence: list[dict]) -> str:
    human = [item for item in evidence if item.get("metadata", {}).get("correction_id")]
    ordinary = [item for item in evidence if not item.get("metadata", {}).get("correction_id")]
    if human and ordinary:
        return CONFLICT_NOTICE + "\n\n" + answer
    return answer


def enrich_corrections(
    query: str, documents: list[Document], diagnostics: dict, filter_expr: str | None = None
) -> tuple[list[Document], dict]:
    diagnostic = {
        "available": True,
        "degraded": False,
        "score": None,
        "matched": 0,
        "ids": [],
        "standalone": False,
    }
    updated = {**diagnostics, "corrections": diagnostic}
    if os.getenv("FEEDBACK_CORRECTIONS_ENABLED", "true").lower() in {"0", "false", "off"}:
        diagnostic["disabled"] = True
        return documents, updated
    plan = diagnostics.get("plan", {})
    weights = plan.get("weights", {})
    if not documents and diagnostics.get("state") == "accept":
        updated.update(state="weak", should_generate=False, degraded=True)
        return documents, updated
    if (
        diagnostics.get("state") not in {"accept", "empty"}
        or plan.get("facet_count", 0)
        or (weights and not any(weights.values()))
    ):
        return documents, updated
    try:
        from agent.feedback.corrections import get_correction_store, scope_key, select_corrections
        from core.prompts.domain_profile import get_active_profile
        from core.retrieval.evidence import documents_to_evidence, render_untrusted_evidence

        try:
            scope = scope_key(filter_expr)
        except ValueError:
            return documents, updated
        rows = select_corrections(get_correction_store(), query, get_active_profile().name, scope)
        selected = []
        for row in rows:
            standalone = not documents and diagnostics.get("state") == "empty"
            if standalone and row["match_type"] != "exact":
                continue
            content = (
                f"人工纠错问答示例\n适用问题：{row['match_question']}\n"
                f"正确答案：{row['corrected_answer']}\n"
                f"适用版本：{row['version'] or '未指定'}\n依据：{row['reference']}"
            )
            doc = Document(
                page_content=content,
                metadata={
                    "source": f"correction:{row['id']}@{row['revision']}",
                    "title": "人工纠错 · " + row["match_question"][:100],
                    "correction_id": row["id"],
                    "correction_revision": row["revision"],
                    "correction_match": row["match_type"],
                    "correction_standalone": standalone,
                },
            )
            if (
                len(content) > 4000
                or estimate_tokens(
                    render_untrusted_evidence(documents_to_evidence([*selected, doc]))
                )
                > 1200
            ):
                diagnostic["degraded"] = True
                continue
            selected.append(doc)
        if selected:
            diagnostic.update(
                matched=len(selected),
                ids=[d.metadata["correction_id"] for d in selected],
                standalone=not documents,
            )
            if not documents:
                updated.update(state="accept", should_generate=True, degraded=True)
            documents = [*selected, *documents]
    except Exception as exc:
        log.warning("Correction retrieval unavailable: {}", type(exc).__name__)
        diagnostic.update(available=False, degraded=True)
    updated["degraded"] = bool(updated.get("degraded") or diagnostic["degraded"])
    updated["document_count"] = len(documents)
    return documents, updated
