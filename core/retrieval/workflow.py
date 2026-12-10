"""Shared adaptive/corrective retrieval workflow for every generation entry."""

from __future__ import annotations

import asyncio
import hashlib
import time
from dataclasses import dataclass, replace
from functools import partial
from typing import Any

from langchain_core.documents import Document

from core import request_budget as work
from core.request_scope import request_scope
from core.retrieval.authority import rank_by_authority, structured_version_conflict
from core.retrieval.comparison_selection import select_supported_comparison
from core.retrieval.corrective import CorrectiveDecision, EvidenceState, evaluate_evidence
from core.retrieval.filter_scope import FilterKind, FilterScope
from core.retrieval.planner import QueryType, RetrievalPlan, RetrievalPlanner, apply_channel_health
from core.retrieval.scoring import reciprocal_rank_fusion
from core.retrieval.settings import env_enabled
from core.retrieval.support_grade import SupportGrade, reuse_support_grades
from core.workflow_steps import adrive, drive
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


@dataclass(frozen=True)
class _Lookups:
    plan: RetrievalPlan
    filter_expr: str | None
    identity: str
    variants: tuple[tuple[str, str], ...]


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

    def _plan_retrieval(self, query, filter_expr, final_k, channel_health):
        scope = FilterScope.parse(filter_expr)
        health = self._effective_channel_health(channel_health)
        plan = replace(
            self._planner.plan(query, final_k=final_k, channel_health=health),
            scope_fingerprint=scope.fingerprint,
        )
        if scope.kind is FilterKind.INVALID:
            return scope, health, plan, "invalid_filter"
        if _no_active_evidence_channels(plan):
            return (
                scope,
                health,
                replace(plan, facets=(), query_transform=None, retry_budget=0),
                "no_active_channel",
            )
        return scope, health, plan, None

    def _empty_retrieval(self, plan, scope, reason, started, batch):
        decision = CorrectiveDecision(
            EvidenceState.EMPTY, True, None, False, None, reasons=(reason,)
        )
        return self._result(batch.documents, plan, decision, scope, None, started, batch.executions)

    @staticmethod
    def _evaluate_batch(query, plan, batch, *, retry_index, previous, first_window):
        from core.retrieval.coverage import coverage, facet_id
        from core.retrieval.selector import select_evidence
        from documents.publication import select_visible

        candidates = batch.documents or (previous or [])
        conflicting = []
        if plan.facets:
            required = [facet_id(facet, plan.scope_fingerprint) for facet in plan.facets]
            fresh = {id(doc) for doc in batch.documents}
            union = [*first_window, *batch.documents] if first_window else candidates
            visible = select_visible(union)
            if not visible.available:
                return [], CorrectiveDecision(
                    EvidenceState.WEAK,
                    True,
                    None,
                    False,
                    None,
                    reasons=("publication_unavailable",),
                )
            if structured_version_conflict(visible.documents):
                conflicting = visible.documents
            candidates = [
                doc
                for doc in visible.documents
                if not first_window or id(doc) in fresh or coverage([doc], required)["supported"]
            ]
            candidates = select_evidence(
                candidates, final_k=plan.final_k, selection_k=plan.selection_k, facets=required
            )
        documents = select_supported_comparison(query, rank_by_authority(candidates), plan)
        return documents, evaluate_evidence(conflicting or documents, plan, retry_index=retry_index)

    def _retrieve(self, query, **options):
        return drive(self._retrieval_steps(query, **options, indexed_single=False), self._perform)

    async def _aretrieve(self, query, **options):
        return await adrive(
            self._retrieval_steps(query, **options, indexed_single=True), self._aperform
        )

    def _retrieval_steps(self, query, filter_expr, final_k, channel_health, indexed_single):
        started = time.perf_counter()
        scope, health, plan, terminal = self._plan_retrieval(
            query, filter_expr, final_k, channel_health
        )
        if terminal:
            batch = _RetrievalBatch([])
            if terminal == "no_active_channel":
                identity = _request_identity(plan, terminal, 0)
                (batch,) = yield _Lookups(plan, filter_expr, identity, ((query, identity),))
            return self._empty_retrieval(plan, scope, terminal, started, batch)

        action, documents, executions = None, None, ()
        attempted_grade = False
        measured = []
        first_window, missing = [], ()
        for attempt in range(2):
            identity = _request_identity(plan, action or "initial", attempt)
            batch = yield from self._search_steps(
                query, filter_expr, plan, identity, indexed_single, missing
            )
            executions += batch.executions
            if measured:
                batch = replace(batch, documents=reuse_support_grades(measured, batch.documents))
            documents, decision = self._evaluate_batch(
                query,
                plan,
                batch,
                retry_index=plan.retry_budget if attempt else 0,
                previous=documents,
                first_window=first_window,
            )
            if (
                not attempted_grade
                and not plan.facets
                and decision.reasons == ("scoring_unavailable",)
                and env_enabled("RETRIEVAL_SUPPORT_GRADE_ENABLED")
            ):
                try:
                    step = yield partial(SupportGrade.prepare, query, documents)
                    if step is not None:
                        attempted_grade = True
                        response = yield step
                        documents = step.apply(response, documents)
                        measured = [doc for doc in documents[:3] if "grade_score" in doc.metadata]
                        decision = evaluate_evidence(documents, plan, retry_index=attempt)
                except Exception as exc:
                    log.warning("Support grade unavailable: {}", type(exc).__name__)
            if attempt or decision.retry_action is None:
                break
            action = decision.retry_action
            if decision.uncovered_facets and len(decision.uncovered_facets) < len(plan.facets):
                first_window, missing = batch.documents, decision.uncovered_facets
            plan = apply_channel_health(plan.for_retry(action), health)
        return self._result(documents, plan, decision, scope, action, started, executions)

    def _search_steps(self, query, expression, plan, identity, indexed_single, missing):
        if plan.facets:
            facets = missing or plan.facets
            variants = tuple((facet, f"{identity}:{_short_hash(facet)}") for facet in facets)
            batches = yield _Lookups(self._facet_plan(plan), expression, identity, variants)
            return self._mark_facet_batches(plan, facets, batches)

        queries = [query]
        if plan.query_transform is not None or not indexed_single:
            queries = yield partial(self._transformed_queries, query, plan)
        if (
            len(queries) == 1
            and plan.query_type is QueryType.SEMANTIC
            and not plan.query_transform
            and not plan.use_raptor
            and not plan.use_visual
        ):
            plan = replace(plan, final_authority_order=True)
        if len(queries) == 1 and not indexed_single:
            variants = ((queries[0], identity),)
        else:
            variants = tuple((variant, f"{identity}:{i}") for i, variant in enumerate(queries))
            plan = replace(plan, query_transform=None)
        batches = yield _Lookups(plan, expression, identity, variants)
        if len(batches) == 1:
            return batches[0]
        from core.retrieval.query_transform import _rrf_fuse

        return _RetrievalBatch(
            _rrf_fuse([batch.documents for batch in batches])[: plan.final_k],
            tuple(info for batch in batches for info in batch.executions),
        )

    def _perform(self, step):
        if isinstance(step, SupportGrade):
            return work.run("support_grade", step.request, False)
        if isinstance(step, _Lookups):
            return [
                self._call_retriever(query, step.filter_expr, step.plan, identity)
                for query, identity in step.variants
            ]
        return step()

    async def _aperform(self, step):
        if isinstance(step, SupportGrade):
            return await work.await_run("support_grade", step.request, True)
        if not isinstance(step, _Lookups):
            return await work.await_remaining(asyncio.to_thread, step)
        results = await asyncio.gather(
            *(
                self._call_aretriever(query, step.filter_expr, step.plan, identity)
                for query, identity in step.variants
            ),
            return_exceptions=True,
        )
        for index, value in enumerate(results):
            if isinstance(value, asyncio.CancelledError):
                raise value
            if isinstance(value, Exception):
                results[index] = self._failed_batch(step.identity, value)
        return results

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

    @staticmethod
    def _facet_plan(plan):
        return replace(
            plan,
            facets=(),
            facet_anchors=(),
            facet_attribute="",
            query_transform=None,
            final_k=min(200, plan.rerank_k) if plan.facet_anchors else plan.final_k,
            selection_k=min(200, plan.rerank_k) if plan.facet_anchors else plan.selection_k,
        )

    @staticmethod
    def _mark_facet_batches(plan, facets, batches):
        from core.retrieval.coverage import facet_id, mark_facet

        combined, executions = [], []
        for facet, batch in zip(facets, batches, strict=True):
            identity = facet_id(facet, plan.scope_fingerprint)
            anchor = plan.facet_anchors[plan.facets.index(facet)] if plan.facet_anchors else ""
            executions.extend(batch.executions)
            for doc in batch.documents:
                combined.append(
                    mark_facet(
                        doc,
                        identity,
                        facet,
                        anchor=anchor,
                        attribute=plan.facet_attribute,
                        peers=plan.facet_anchors,
                    )
                )
        return _RetrievalBatch(combined, tuple(executions))

    def _backend_steps(self, operation, query, filter_expr, plan, identity):
        from core.retrieval.hybrid_retriever import _request_execution_info

        options = {"top_k": plan.final_k, "filter_expr": filter_expr}
        try:
            result = yield partial(operation, query, **options, plan=plan, retry_identity=identity)
        except TypeError as exc:
            if "unexpected keyword" not in str(exc):
                raise
            result = yield partial(operation, query, **options)
        execution = getattr(result, "execution", None) or _request_execution_info.get()
        return getattr(result, "documents", result), execution

    def _call_retriever(self, query, filter_expr, plan, retry_identity):
        from core.retrieval.hybrid_retriever import _request_execution_info

        token = _request_execution_info.set(None)
        try:
            op = getattr(self.retriever, "retrieve_with_info", None) or self.retriever.retrieve
            steps = self._backend_steps(op, query, filter_expr, plan, retry_identity)
            documents, execution = work.run("retrieval", drive, steps, _call)
            return self._augment_with_info(query, filter_expr, plan, documents, execution)
        except Exception as exc:
            return self._failed_batch(retry_identity, exc)
        finally:
            _request_execution_info.reset(token)

    async def _call_aretriever(self, query, filter_expr, plan, retry_identity):
        from core.retrieval.hybrid_retriever import _request_execution_info

        token = _request_execution_info.set(None)
        try:
            if not hasattr(self.retriever, "aretrieve"):
                return await work.await_remaining(
                    asyncio.to_thread,
                    self._call_retriever,
                    query,
                    filter_expr,
                    plan,
                    retry_identity,
                )
            op = getattr(self.retriever, "aretrieve_with_info", None) or self.retriever.aretrieve
            steps = self._backend_steps(op, query, filter_expr, plan, retry_identity)
            # 预算在子 task 中等待后端，在同一 task 内读取通道诊断。
            documents, execution = await work.await_run("retrieval", adrive, steps, _call)
            if not (
                plan.use_raptor
                and plan.summary_weight > 0
                or plan.use_visual
                and plan.visual_weight > 0
            ):
                work.check_active()
                return _RetrievalBatch(documents, (execution,))
            return await work.await_remaining(
                asyncio.to_thread,
                self._augment_with_info,
                query,
                filter_expr,
                plan,
                documents,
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

        channels = [
            (documents, max(0.0, plan.dense_weight + plan.sparse_weight + plan.graph_weight))
        ]
        for channel, enabled, weight in (
            ("raptor", plan.use_raptor, plan.summary_weight),
            ("visual", plan.use_visual, plan.visual_weight),
        ):
            if not enabled or weight <= 0:
                continue
            try:
                if channel == "raptor":
                    from core.retrieval.raptor_store import get_raptor_store

                    retriever = get_raptor_store()
                else:
                    from core.retrieval.visual_retriever import get_visual_retriever

                    retriever = get_visual_retriever()
                result = retriever.retrieve(query, top_k=plan.rerank_k, filter_expr=filter_expr)
                selection = select_visible(result.documents)
                if selection.reason and diagnostics is not None:
                    diagnostics[f"{channel}_publication"] = selection.reason
                if selection.documents:
                    channels.append((selection.documents, weight))
            except Exception:
                continue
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
        optional_channels = {
            "colbert": (
                plan.use_colbert,
                any(d.metadata.get("colbert_applied") for d in documents),
            ),
            "raptor": (plan.use_raptor, channel_counts.get("raptor")),
            "ppr": (plan.use_ppr, any(d.metadata.get("graph_mode") == "ppr" for d in documents)),
            "visual": (plan.use_visual, channel_counts.get("visual")),
        }
        optional_channel_status = {
            name: ("contributed" if present else "unavailable_or_no_match")
            if enabled
            else "disabled"
            for name, (enabled, present) in optional_channels.items()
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
            "max_relevance": decision.max_relevance,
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
        if "publication_unavailable" in decision.reasons:
            diagnostics["publication"] = {"available": False, "reason": "publication_unavailable"}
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


def _call(operation):
    return operation()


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
    total_weight = sum(weight for _, weight in channels if weight > 0) or 1.0

    def identity(document):
        metadata = document.metadata or {}
        digest = hashlib.sha1(document.page_content.encode("utf-8")).hexdigest()[:16]
        return f"{metadata.get('source', '')}|{metadata.get('parent_id', '')}|{digest}"

    ordered = reciprocal_rank_fusion(
        ((docs, weight / total_weight) for docs, weight in channels if weight > 0), identity, rrf_k
    )
    output = []
    for score, document in ordered:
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
    return env_enabled("RETRIEVAL_WORKFLOW_ENABLED", default=True)
