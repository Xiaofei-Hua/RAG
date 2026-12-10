"""Deterministic evidence-state evaluation with bounded changed retries."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from langchain_core.documents import Document

from core.retrieval.authority import structured_version_conflict
from core.retrieval.coverage import MIN_RELEVANCE, coverage, evidence_relevance, facet_id
from core.retrieval.planner import QueryType, RetrievalPlan

__all__ = ["CorrectiveDecision", "EvidenceState", "evaluate_evidence"]


class EvidenceState(str, Enum):
    ACCEPT = "accept"
    WEAK = "weak"
    CONFLICT = "conflict"
    EMPTY = "empty"


@dataclass(frozen=True)
class CorrectiveDecision:
    state: EvidenceState
    degraded: bool
    retry_action: str | None
    should_generate: bool
    max_relevance: float | None
    uncovered_facets: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()


def evaluate_evidence(
    documents: list[Document],
    plan: RetrievalPlan,
    *,
    retry_index: int,
    relevance_threshold: float = MIN_RELEVANCE,
) -> CorrectiveDecision:
    if not documents:
        return _decision(EvidenceState.EMPTY, plan, retry_index, None, reasons=("no_evidence",))
    if structured_version_conflict(documents):
        return _decision(
            EvidenceState.CONFLICT,
            plan,
            retry_index,
            _max_relevance(documents),
            reasons=("structured_version_conflict",),
        )

    required = [facet_id(facet, plan.scope_fingerprint) for facet in plan.facets]
    support = coverage(documents, required, relevance_threshold)
    uncovered = tuple(
        facet for facet, identity in zip(plan.facets, required) if identity in support["missing"]
    )
    relevance = _max_relevance(documents)
    if relevance is None:
        return _decision(
            EvidenceState.WEAK,
            plan,
            retry_index,
            None,
            uncovered,
            degraded=True,
            reasons=("scoring_unavailable",),
        )
    if relevance < relevance_threshold or uncovered:
        reasons = ("low_relevance",) if relevance < relevance_threshold else ("facet_gap",)
        return _decision(
            EvidenceState.WEAK,
            plan,
            retry_index,
            relevance,
            uncovered,
            degraded=bool(support["unknown"]),
            reasons=reasons,
        )
    return CorrectiveDecision(EvidenceState.ACCEPT, False, None, True, relevance, (), ())


def _decision(
    state: EvidenceState,
    plan: RetrievalPlan,
    retry_index: int,
    max_relevance: float | None,
    uncovered_facets: tuple[str, ...] = (),
    *,
    degraded: bool = False,
    reasons: tuple[str, ...] = (),
) -> CorrectiveDecision:
    retry_action = _retry_action(plan) if retry_index < plan.retry_budget else None
    return CorrectiveDecision(
        state=state,
        degraded=degraded,
        retry_action=retry_action,
        should_generate=False,
        max_relevance=max_relevance,
        uncovered_facets=uncovered_facets,
        reasons=reasons,
    )


def _retry_action(plan: RetrievalPlan) -> str:
    if plan.query_type is QueryType.EXACT:
        return "increase_sparse_budget"
    if plan.query_type in {QueryType.COMPARISON, QueryType.MULTI_CONSTRAINT}:
        return "retrieve_missing_facets"
    if plan.query_type is QueryType.MULTI_HOP:
        return "enable_graph_ppr"
    if plan.query_type is QueryType.GLOBAL_SUMMARY:
        return "enable_raptor"
    if plan.query_type is QueryType.VISUAL:
        return "enable_visual_or_ocr"
    return "multi_query"


def _max_relevance(documents: list[Document]) -> float | None:
    values = [
        value for document in documents if (value := evidence_relevance(document)) is not None
    ]
    return max(values) if values else None
