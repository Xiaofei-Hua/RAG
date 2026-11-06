"""Shared adaptive/corrective retrieval workflow for every generation entry."""

from __future__ import annotations

import asyncio
import hashlib
import os
import time
from dataclasses import dataclass, replace
from typing import Any

from langchain_core.documents import Document

from core import request_budget as work
from core.request_scope import request_scope
from core.retrieval.authority import rank_by_authority
from core.retrieval.comparison_selection import select_supported_comparison
from core.retrieval.corrective import CorrectiveDecision, EvidenceState, evaluate_evidence
from core.retrieval.filter_scope import FilterKind, FilterScope
from core.retrieval.planner import RetrievalPlan, RetrievalPlanner, apply_channel_health
from utils.log_utils import log

__all__ = [
    "RetrievalWorkflow",
    "RetrievalWorkflowResult",
    "get_retrieval_workflow",
    "reset_retrieval_workflow",
    "retrieval_workflow_enabled",
]


@dataclass(frozen=True)
class RetrievalWorkflowResult:
    documents: list[Document]
    plan: RetrievalPlan
    state: EvidenceState
    should_generate: bool
    retry_action: str | None
    degraded: bool
    diagnostics: dict[str, Any]


@dataclass(frozen=True)
class _RetrievalBatch:
    documents: list[Document]
    executions: tuple[Any, ...] = ()


class RetrievalWorkflow:
    def __init__(self, retriever: Any | None = None, planner: RetrievalPlanner | None = None):
        self._retriever = retriever
        self._planner = planner or RetrievalPlanner()

    def close(self) -> None:
        """Release references owned by the workflow singleton.

        The hybrid retriever has its own process singleton and lifecycle closer,
        so this method deliberately does not close an injected/shared retriever.
        """
        self._retriever = None

    @property
    def retriever(self):
        if self._retriever is None:
            from core.retrieval.hybrid_retriever import get_hybrid_retriever

            self._retriever = get_hybrid_retriever()
        return self._retriever

    @staticmethod
    def _gate_publication(result):
        from documents.publication import select_visible

        selection = select_visible(result.documents)
        if not selection.reason:
            return result
        state = EvidenceState.WEAK if selection.documents else EvidenceState.EMPTY
        if not result.should_generate:
            state = result.state
        return replace(
            result,
            documents=selection.documents,
            state=state,
            should_generate=False,
            degraded=True,
            diagnostics={
                **result.diagnostics,
                "state": state.value,
                "should_generate": False,
                "degraded": True,
                "max_relevance": None,
                "publication": {
                    "available": selection.available,
                    "removed": selection.removed,
                    "reason": selection.reason,
                },
            },
        )

    @request_scope
    def retrieve(
        self,
        query: str,
        *,
        filter_expr: str | None = None,
        final_k: int = 5,
        channel_health: dict[str, bool] | None = None,
        include_corrections: bool = True,
    ) -> RetrievalWorkflowResult:
        result = self._retrieve(
            query, filter_expr=filter_expr, final_k=final_k, channel_health=channel_health
        )
        if include_corrections:
            result = self._with_corrections(query, result, filter_expr)
        return self._gate_publication(result)

    @request_scope
    async def aretrieve(
        self,
        query: str,
        *,
        filter_expr: str | None = None,
        final_k: int = 5,
        channel_health: dict[str, bool] | None = None,
        include_corrections: bool = True,
    ) -> RetrievalWorkflowResult:
        try:
            result = await self._aretrieve(
                query, filter_expr=filter_expr, final_k=final_k, channel_health=channel_health
            )
            if not include_corrections:
                return self._gate_publication(result)
            result = await work.await_remaining(
                asyncio.to_thread, self._with_corrections, query, result, filter_expr
            )
            return self._gate_publication(result)

        except work.BudgetExceeded:
            plan = self._planner.plan(query, final_k=final_k)
            return RetrievalWorkflowResult(
                [],
                plan,
                EvidenceState.WEAK,
                False,
                None,
                True,
                {
                    "state": "weak",
                    "should_generate": False,
                    "degraded": True,
                    "reason": "work_budget_exhausted",
                    "request_cost": work.snapshot(),
                },
            )

    @staticmethod
    def _with_corrections(query, result, filter_expr):
        from core.retrieval.corrections import enrich_corrections

        documents, diagnostics = enrich_corrections(
            query, result.documents, result.diagnostics, filter_expr
        )
        return replace(
            result,
            documents=documents,
            diagnostics=diagnostics,
            state=EvidenceState(diagnostics["state"]),
            should_generate=diagnostics["should_generate"],
            degraded=diagnostics["degraded"],
        )

    def _retrieve(
        self,
        query: str,
        *,
        filter_expr: str | None = None,
        final_k: int = 5,
        channel_health: dict[str, bool] | None = None,
    ) -> RetrievalWorkflowResult:
        started = time.perf_counter()
        scope = FilterScope.parse(filter_expr)
        effective_health = self._effective_channel_health(channel_health)
        plan = replace(
            self._planner.plan(query, final_k=final_k, channel_health=effective_health),
            scope_fingerprint=scope.fingerprint,
        )
        if scope.kind is FilterKind.INVALID:
            return self._result(
                [],
                plan,
                CorrectiveDecision(
                    EvidenceState.EMPTY,
                    True,
                    None,
                    False,
                    None,
                    reasons=("invalid_filter",),
                ),
                scope,
                None,
                started,
            )

        if _no_active_evidence_channels(plan):
            terminal_plan = replace(plan, facets=(), query_transform=None, retry_budget=0)
            batch = self._call_retriever(
                query,
                filter_expr,
                terminal_plan,
                _request_identity(terminal_plan, "no_active_channel", 0),
            )
            return self._result(
                batch.documents,
                terminal_plan,
                CorrectiveDecision(
                    EvidenceState.EMPTY,
                    True,
                    None,
                    False,
                    None,
                    reasons=("no_active_channel",),
                ),
                scope,
                None,
                started,
                batch.executions,
            )

        first_identity = _request_identity(plan, "initial", 0)
        batch = self._retrieve_once(query, filter_expr, plan, first_identity)
        executions = batch.executions
        documents = select_supported_comparison(query, rank_by_authority(batch.documents), plan)
        decision = evaluate_evidence(documents, plan, retry_index=0)
        action_used = decision.retry_action
        active_plan = plan

        if action_used is not None:
            retry_plan = apply_channel_health(plan.for_retry(action_used), effective_health)
            retry_identity = _request_identity(retry_plan, action_used, 1)
            retry_batch = self._retrieve_once(
                query,
                filter_expr,
                retry_plan,
                retry_identity,
            )
            executions += retry_batch.executions
            if retry_batch.documents:
                documents = select_supported_comparison(
                    query, rank_by_authority(retry_batch.documents), retry_plan
                )
            active_plan = retry_plan
            decision = evaluate_evidence(
                documents, active_plan, retry_index=active_plan.retry_budget
            )

        return self._result(
            documents,
            active_plan,
            decision,
            scope,
            action_used,
            started,
            executions,
        )

    async def _aretrieve(
        self,
        query: str,
        *,
        filter_expr: str | None = None,
        final_k: int = 5,
        channel_health: dict[str, bool] | None = None,
    ) -> RetrievalWorkflowResult:
        started = time.perf_counter()
        scope = FilterScope.parse(filter_expr)
        effective_health = self._effective_channel_health(channel_health)
        plan = replace(
            self._planner.plan(query, final_k=final_k, channel_health=effective_health),
            scope_fingerprint=scope.fingerprint,
        )
        if scope.kind is FilterKind.INVALID:
            return self._result(
                [],
                plan,
                CorrectiveDecision(
                    EvidenceState.EMPTY,
                    True,
                    None,
                    False,
                    None,
                    reasons=("invalid_filter",),
                ),
                scope,
                None,
                started,
            )
        if _no_active_evidence_channels(plan):
            terminal_plan = replace(plan, facets=(), query_transform=None, retry_budget=0)
            batch = await self._call_aretriever(
                query,
                filter_expr,
                terminal_plan,
                _request_identity(terminal_plan, "no_active_channel", 0),
            )
            return self._result(
                batch.documents,
                terminal_plan,
                CorrectiveDecision(
                    EvidenceState.EMPTY,
                    True,
                    None,
                    False,
                    None,
                    reasons=("no_active_channel",),
                ),
                scope,
                None,
                started,
                batch.executions,
            )
        first_identity = _request_identity(plan, "initial", 0)
        batch = await self._aretrieve_once(query, filter_expr, plan, first_identity)
        executions = batch.executions
        documents = select_supported_comparison(query, rank_by_authority(batch.documents), plan)
        decision = evaluate_evidence(documents, plan, retry_index=0)
        action_used = decision.retry_action
        active_plan = plan
        if action_used is not None:
            retry_plan = apply_channel_health(plan.for_retry(action_used), effective_health)
            retry_identity = _request_identity(retry_plan, action_used, 1)
            retry_batch = await self._aretrieve_once(
                query,
                filter_expr,
                retry_plan,
                retry_identity,
            )
            executions += retry_batch.executions
            if retry_batch.documents:
                documents = select_supported_comparison(
                    query, rank_by_authority(retry_batch.documents), retry_plan
                )
            active_plan = retry_plan
            decision = evaluate_evidence(
                documents, active_plan, retry_index=active_plan.retry_budget
            )
        return self._result(
            documents,
            active_plan,
            decision,
            scope,
            action_used,
            started,
            executions,
        )

    def _effective_channel_health(
        self,
        provided: dict[str, bool] | None,
    ) -> dict[str, bool]:
        health = dict(provided or {})
        try:
            policy = self.retriever.active_policy()
        except (AttributeError, TypeError):
            return health
        policy_values = {
            "dense": policy.dense,
            "sparse": policy.sparse,
            "graph": policy.graph,
            "mmr": policy.mmr,
            "time_decay": policy.time_decay,
        }
        for key, available in policy_values.items():
            health[key] = bool(health.get(key, True) and available)
        return health

    def _retrieve_once(
        self,
        query: str,
        filter_expr: str | None,
        plan: RetrievalPlan,
        retry_identity: str,
    ) -> _RetrievalBatch:
        if plan.facets:
            facet_plan = replace(
                plan,
                facets=(),
                facet_anchors=(),
                facet_attribute="",
                query_transform=None,
                final_k=min(200, plan.rerank_k) if plan.facet_anchors else plan.final_k,
                selection_k=min(200, plan.rerank_k) if plan.facet_anchors else plan.selection_k,
            )
            combined: list[Document] = []
            executions = ()
            for index, facet in enumerate(plan.facets):
                batch = self._call_retriever(
                    facet,
                    filter_expr,
                    facet_plan,
                    f"{retry_identity}:{_short_hash(facet)}",
                )
                executions += batch.executions
                for document in batch.documents:
                    from core.retrieval.coverage import facet_id, mark_facet

                    combined.append(
                        mark_facet(
                            document,
                            facet_id(facet, plan.scope_fingerprint),
                            facet,
                            anchor=plan.facet_anchors[index] if plan.facet_anchors else "",
                            attribute=plan.facet_attribute,
                            peers=plan.facet_anchors,
                        )
                    )
            from core.retrieval.selector import select_evidence

            return _RetrievalBatch(
                select_evidence(
                    combined,
                    final_k=plan.final_k,
                    selection_k=plan.selection_k,
                    facets=tuple(plan.to_metadata()["facet_ids"]),
                ),
                executions,
            )
        queries = self._transformed_queries(query, plan)
        if len(queries) > 1:
            batches = [
                self._call_retriever(
                    variant,
                    filter_expr,
                    replace(plan, query_transform=None),
                    f"{retry_identity}:{index}",
                )
                for index, variant in enumerate(queries)
            ]
            from core.retrieval.query_transform import _rrf_fuse

            return _RetrievalBatch(
                _rrf_fuse([batch.documents for batch in batches])[: plan.final_k],
                tuple(info for batch in batches for info in batch.executions),
            )
        return self._call_retriever(queries[0], filter_expr, plan, retry_identity)

    def _call_retriever(
        self,
        query: str,
        filter_expr: str | None,
        plan: RetrievalPlan,
        retry_identity: str,
    ) -> _RetrievalBatch:
        from core.retrieval.hybrid_retriever import _request_execution_info

        token = _request_execution_info.set(None)
        try:
            operation = (
                getattr(self.retriever, "retrieve_with_info", None) or self.retriever.retrieve
            )

            def invoke():
                try:
                    result = operation(
                        query,
                        top_k=plan.final_k,
                        filter_expr=filter_expr,
                        plan=plan,
                        retry_identity=retry_identity,
                    )
                except TypeError as exc:
                    if "unexpected keyword" not in str(exc):
                        raise
                    result = operation(query, top_k=plan.final_k, filter_expr=filter_expr)
                return result

            result = work.run("retrieval", invoke)
            execution = getattr(result, "execution", None) or _request_execution_info.get()
            documents = getattr(result, "documents", result)
            return self._augment_with_info(query, filter_expr, plan, documents, execution)
        except Exception as exc:
            return self._failed_batch(retry_identity, exc)
        finally:
            _request_execution_info.reset(token)

    async def _aretrieve_once(
        self,
        query: str,
        filter_expr: str | None,
        plan: RetrievalPlan,
        retry_identity: str,
    ) -> _RetrievalBatch:
        if plan.facets:
            facet_plan = replace(
                plan,
                facets=(),
                facet_anchors=(),
                facet_attribute="",
                query_transform=None,
                final_k=min(200, plan.rerank_k) if plan.facet_anchors else plan.final_k,
                selection_k=min(200, plan.rerank_k) if plan.facet_anchors else plan.selection_k,
            )
            gathered = await asyncio.gather(
                *(
                    self._call_aretriever(
                        facet,
                        filter_expr,
                        facet_plan,
                        f"{retry_identity}:{_short_hash(facet)}",
                    )
                    for facet in plan.facets
                ),
                return_exceptions=True,
            )
            combined: list[Document] = []
            executions = ()
            for index, (facet, result) in enumerate(zip(plan.facets, gathered)):
                if isinstance(result, Exception):
                    result = self._failed_batch(retry_identity, result)
                executions += result.executions
                for document in result.documents:
                    from core.retrieval.coverage import facet_id, mark_facet

                    combined.append(
                        mark_facet(
                            document,
                            facet_id(facet, plan.scope_fingerprint),
                            facet,
                            anchor=plan.facet_anchors[index] if plan.facet_anchors else "",
                            attribute=plan.facet_attribute,
                            peers=plan.facet_anchors,
                        )
                    )
            from core.retrieval.selector import select_evidence

            return _RetrievalBatch(
                select_evidence(
                    combined,
                    final_k=plan.final_k,
                    selection_k=plan.selection_k,
                    facets=tuple(plan.to_metadata()["facet_ids"]),
                ),
                executions,
            )
        queries = (
            await work.await_remaining(asyncio.to_thread, self._transformed_queries, query, plan)
            if plan.query_transform is not None
            else [query]
        )
        gathered = await asyncio.gather(
            *(
                self._call_aretriever(
                    variant,
                    filter_expr,
                    replace(plan, query_transform=None),
                    f"{retry_identity}:{index}",
                )
                for index, variant in enumerate(queries)
            ),
            return_exceptions=True,
        )
        batches = [
            self._failed_batch(retry_identity, result) if isinstance(result, Exception) else result
            for result in gathered
        ]
        lists = [batch.documents for batch in batches]
        executions = tuple(info for batch in batches for info in batch.executions)
        if len(lists) > 1:
            from core.retrieval.query_transform import _rrf_fuse

            return _RetrievalBatch(_rrf_fuse(lists)[: plan.final_k], executions)
        return _RetrievalBatch(lists[0] if lists else [], executions)

    async def _call_aretriever(
        self,
        query: str,
        filter_expr: str | None,
        plan: RetrievalPlan,
        retry_identity: str,
    ) -> _RetrievalBatch:
        from core.retrieval.hybrid_retriever import _request_execution_info

        if not hasattr(self.retriever, "aretrieve"):
            try:
                return await work.await_remaining(
                    asyncio.to_thread,
                    self._call_retriever,
                    query,
                    filter_expr,
                    plan,
                    retry_identity,
                )
            except work.BudgetExceeded as exc:
                return self._failed_batch(retry_identity, exc)
        token = _request_execution_info.set(None)
        try:
            operation = (
                getattr(self.retriever, "aretrieve_with_info", None) or self.retriever.aretrieve
            )

            async def invoke():
                try:
                    result = await operation(
                        query,
                        top_k=plan.final_k,
                        filter_expr=filter_expr,
                        plan=plan,
                        retry_identity=retry_identity,
                    )
                except TypeError as exc:
                    if "unexpected keyword" not in str(exc):
                        raise
                    result = await operation(query, top_k=plan.final_k, filter_expr=filter_expr)
                execution = getattr(result, "execution", None) or _request_execution_info.get()
                return result, execution

            result, execution = await work.await_run("retrieval", invoke)
            return await work.await_remaining(
                asyncio.to_thread,
                self._augment_with_info,
                query,
                filter_expr,
                plan,
                getattr(result, "documents", result),
                execution,
            )
        except Exception as exc:
            return self._failed_batch(retry_identity, exc)
        finally:
            _request_execution_info.reset(token)

    @staticmethod
    def _failed_batch(identity: str, exc: Exception) -> _RetrievalBatch:
        from core.retrieval.hybrid_retriever import RetrievalExecutionInfo

        log.warning(f"Workflow retrieval degraded: {type(exc).__name__}")
        return _RetrievalBatch(
            [], (RetrievalExecutionInfo(identity=identity, statuses=(), degraded=True),)
        )

    @classmethod
    def _augment_with_info(cls, query, filter_expr, plan, documents, execution):
        from core.retrieval.hybrid_retriever import RetrievalExecutionInfo

        diagnostics = {}
        documents = cls._augment_optional_channels(query, filter_expr, plan, documents, diagnostics)
        if diagnostics:
            execution = replace(
                execution or RetrievalExecutionInfo(identity="optional", statuses=()),
                degraded=True,
                statuses=tuple(getattr(execution, "statuses", ())) + tuple(diagnostics.items()),
            )
        return _RetrievalBatch(documents, (execution,))

    @staticmethod
    def _augment_optional_channels(
        query: str,
        filter_expr: str | None,
        plan: RetrievalPlan,
        documents: list[Document],
        diagnostics: dict | None = None,
    ) -> list[Document]:
        from documents.publication import select_visible

        def visible(candidates, channel):
            selection = select_visible(candidates)
            if selection.reason and diagnostics is not None:
                diagnostics[f"{channel}_publication"] = selection.reason
            return selection.documents

        channels: list[tuple[list[Document], float]] = [
            (
                documents,
                max(0.0, plan.dense_weight + plan.sparse_weight + plan.graph_weight),
            )
        ]
        if plan.use_raptor and plan.summary_weight > 0:
            try:
                from core.retrieval.raptor_store import get_raptor_store

                result = get_raptor_store().retrieve(
                    query,
                    top_k=plan.rerank_k,
                    filter_expr=filter_expr,
                )
                candidates = visible(result.documents, "raptor")
                if candidates:
                    channels.append((candidates, plan.summary_weight))
            except Exception:
                pass
        if plan.use_visual and plan.visual_weight > 0:
            try:
                from core.retrieval.visual_retriever import get_visual_retriever

                result = get_visual_retriever().retrieve(
                    query,
                    top_k=plan.rerank_k,
                    filter_expr=filter_expr,
                )
                candidates = visible(result.documents, "visual")
                if candidates:
                    channels.append((candidates, plan.visual_weight))
            except Exception:
                pass
        if len(channels) == 1:
            return documents
        fused = _weighted_document_rrf(channels)
        try:
            from core.retrieval.selector import select_evidence

            return select_evidence(
                fused,
                final_k=plan.final_k,
                selection_k=plan.selection_k,
                facets=tuple(plan.to_metadata()["facet_ids"]),
            )
        except Exception:
            return fused[: plan.final_k]

    @staticmethod
    def _transformed_queries(query: str, plan: RetrievalPlan) -> list[str]:
        if plan.query_transform == "hyde":
            try:
                from core.retrieval.query_transform import hyde

                return [hyde(query)]
            except Exception:
                return [query]
        if plan.query_transform == "multi_query":
            try:
                from core.retrieval.query_transform import multi_query_expand

                variants = multi_query_expand(query)
                return variants or [query]
            except Exception:
                return [query]
        return [query]

    @staticmethod
    def _result(
        documents: list[Document],
        plan: RetrievalPlan,
        decision: CorrectiveDecision,
        scope: FilterScope,
        action_used: str | None,
        started: float,
        executions: tuple[Any, ...] = (),
    ) -> RetrievalWorkflowResult:
        channel_counts = _channel_counts(documents)
        optional_channel_status = {
            "colbert": (
                "contributed"
                if any((document.metadata or {}).get("colbert_applied") for document in documents)
                else "unavailable_or_no_match"
            )
            if plan.use_colbert
            else "disabled",
            "raptor": (
                "contributed" if channel_counts.get("raptor", 0) else "unavailable_or_no_match"
            )
            if plan.use_raptor
            else "disabled",
            "ppr": (
                "contributed"
                if any(
                    (document.metadata or {}).get("graph_mode") == "ppr" for document in documents
                )
                else "unavailable_or_no_match"
            )
            if plan.use_ppr
            else "disabled",
            "visual": (
                "contributed" if channel_counts.get("visual", 0) else "unavailable_or_no_match"
            )
            if plan.use_visual
            else "disabled",
        }
        # 未发布诊断的调用仍占一个槽位，不能被当成已知的完整缓存命中。
        known_executions = tuple(execution for execution in executions if execution is not None)
        complete_execution_info = len(known_executions) == len(executions)
        primary_statuses: dict[str, set[str]] = {}
        for execution in known_executions:
            for channel, status in execution.channel_status.items():
                primary_statuses.setdefault(channel, set()).add(status)
        primary_channel_status = {
            channel: next(iter(statuses))
            if len(statuses) == 1 and complete_execution_info
            else "partial"
            for channel, statuses in primary_statuses.items()
        }
        identities = (
            tuple(execution.identity for execution in known_executions)
            if complete_execution_info
            else ()
        )
        identity = (
            identities[0]
            if len(identities) == 1
            else _short_hash("|".join(identities))
            if identities
            else None
        )
        degraded = bool(
            plan.degraded
            or decision.degraded
            or scope.kind is FilterKind.INVALID
            or any(execution.degraded for execution in known_executions)
        )
        diagnostics = {
            "plan": plan.to_metadata(),
            "state": decision.state.value,
            "should_generate": decision.should_generate,
            "retry_action": action_used,
            "degraded": degraded,
            "document_count": len(documents),
            "channel_counts": channel_counts,
            "optional_channel_status": optional_channel_status,
            "primary_channel_status": primary_channel_status,
            "retrieval_identity": identity,
            "retrieval_cache_hit": bool(executions)
            and complete_execution_info
            and all(info.cache_hit for info in known_executions),
            "uncovered_facets": list(decision.uncovered_facets),
            "filter_kind": scope.kind.value,
            "filter_fingerprint": scope.fingerprint,
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 3),
        }
        from core.retrieval.coverage import facet_id, recheck_coverage

        diagnostics["uncovered_facets"] = [
            facet_id(facet, plan.scope_fingerprint) for facet in decision.uncovered_facets
        ]
        diagnostics = recheck_coverage(documents, diagnostics)
        return RetrievalWorkflowResult(
            documents=documents,
            plan=plan,
            state=decision.state,
            should_generate=decision.should_generate,
            retry_action=action_used,
            degraded=degraded,
            diagnostics=diagnostics,
        )


def _request_identity(plan: RetrievalPlan, action: str, retry_index: int) -> str:
    raw = f"{plan.fingerprint}|{action}|{retry_index}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _no_active_evidence_channels(plan: RetrievalPlan) -> bool:
    return not any(
        weight > 0
        for weight in (
            plan.dense_weight,
            plan.sparse_weight,
            plan.graph_weight,
            plan.summary_weight,
            plan.visual_weight,
        )
    )


def _short_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:8]


def _weighted_document_rrf(
    channels: list[tuple[list[Document], float]],
    *,
    rrf_k: int = 60,
) -> list[Document]:
    total_weight = sum(weight for _documents, weight in channels if weight > 0) or 1.0
    folded: dict[str, tuple[float, int, Document]] = {}
    insertion = 0
    for documents, weight in channels:
        if weight <= 0:
            continue
        normalized_weight = weight / total_weight
        for rank, document in enumerate(documents, 1):
            metadata = document.metadata or {}
            identity = "|".join(
                (
                    str(metadata.get("source", "")),
                    str(metadata.get("parent_id", "")),
                    hashlib.sha1(document.page_content.encode("utf-8")).hexdigest()[:16],
                )
            )
            score = normalized_weight / (rrf_k + rank)
            if identity in folded:
                previous, order, selected = folded[identity]
                folded[identity] = (previous + score, order, selected)
            else:
                folded[identity] = (score, insertion, document)
                insertion += 1
    ordered = sorted(folded.values(), key=lambda item: (-item[0], item[1]))
    output: list[Document] = []
    for score, _order, document in ordered:
        metadata = dict(document.metadata)
        metadata["fusion_score"] = score
        metadata.setdefault("score", score)
        output.append(Document(page_content=document.page_content, metadata=metadata))
    return output


def _channel_counts(documents: list[Document]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for document in documents:
        channel = str((document.metadata or {}).get("retrieval_source") or "hybrid")
        counts[channel] = counts.get(channel, 0) + 1
    return counts


_workflow: RetrievalWorkflow | None = None


def get_retrieval_workflow() -> RetrievalWorkflow:
    global _workflow
    if _workflow is None:
        _workflow = RetrievalWorkflow()
    return _workflow


def reset_retrieval_workflow() -> None:
    """Close and clear the process-wide workflow singleton."""
    global _workflow
    previous = _workflow
    _workflow = None
    if previous is not None:
        try:
            previous.close()
        except Exception:
            pass


def retrieval_workflow_enabled() -> bool:
    return os.getenv("RETRIEVAL_WORKFLOW_ENABLED", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
