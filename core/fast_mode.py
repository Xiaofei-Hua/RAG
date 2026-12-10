"""
Fast Mode Pipeline for Enterprise RAG Platform

Skips the full LangGraph pipeline and directly retrieves + generates.
Uses one shared workflow invocation (which may perform one bounded changed
retry) and at most one LLM call. Weak/conflict/empty states skip generation.

Thinking mode (current graph): Intent → Agent → Retrieve → Grade → Generate  (4+ LLM calls)
Fast mode (this module):       Retrieve → Generate                               (1 LLM call)
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from core import request_budget as work
from core.local_rag_generation import (
    UNAVAILABLE_ANSWER,
    bounded_inputs,
    complete_draft,
    generation_chain,
)
from core.model_steps import amodel_step, model_step
from core.prompts.profile_prompts import GENERATE_HUMAN_PROMPT, GENERATE_SYSTEM_PROMPT
from core.rag_architecture import enabled as rag_enabled
from core.rag_architecture import model_identity
from core.request_scope import request_scope
from core.retrieval.comparison import fast_comparison_plan_enabled
from core.segmented_generation import generation_outcome
from core.workflow_steps import adrive, drive
from models.local_model_queue import BUSY_ANSWER, ModelBusyError
from models.local_rag_policy import bounded_local_rag
from utils.log_utils import log
from utils.think_tag_utils import IncrementalThinkFilter, strip_think_tags

__all__ = [
    "FastModeResult",
    "fast_generate",
    "fast_generate_async",
    "fast_generate_stream",
]

# Module-level chain cache
_chain = None


@dataclass
class FastModeResult:
    answer: str
    sources: list[dict[str, Any]]
    retrieval_count: int
    retrieval_time_ms: float
    generation_time_ms: float
    retrieval_diagnostics: dict[str, Any] | None = None
    answer_validation: dict[str, Any] | None = None
    request_cost: dict | None = field(default_factory=work.snapshot)
    generation_outcome: dict[str, Any] | None = None

    def __post_init__(self):
        if self.answer:
            work.mark_checked_body()
            self.request_cost = work.snapshot("pre_publish")


def _finalize_answer(answer, documents):
    from agent.guardrails.manager import GuardrailManager
    from core.retrieval.corrections import add_conflict_notice
    from core.retrieval.evidence import documents_to_evidence

    answer = add_conflict_notice(answer, documents_to_evidence(documents))

    try:
        work.check_active()
        verdict = GuardrailManager().finalize_output(
            answer,
            sources=[str(doc.metadata.get("source", "")) for doc in documents],
            numbered_evidence=True,
            grounding_assessment={
                "raw_score": None,
                "total": None,
                "judged": 0,
                "unknown": None,
                "coverage": None,
                "degraded": True,
                "reason": "fast_mode",
            },
        )
        work.check_active()
        return verdict
    except work.BudgetExceeded:
        verdict = GuardrailManager.unavailable_output()
        verdict.sanitized_content = work.SAFE_BUDGET_MESSAGE
        return verdict
    except Exception as exc:
        log.warning("Fast output check unavailable: {}", type(exc).__name__)
        return GuardrailManager.unavailable_output()


def _planned_result(query, documents, kept_documents, diagnostics, retrieval_ms):
    if not fast_comparison_plan_enabled():
        return None
    started = time.perf_counter()
    try:
        work.check_active()
        from core.prompts.domain_profile import get_active_profile
        from core.retrieval.comparison_plan import (
            build_comparison_plan,
            comparison_profile_supported,
            render_comparison_plan,
        )
        from core.retrieval.evidence import documents_to_evidence

        if (
            not comparison_profile_supported(get_active_profile())
            or len(documents) != len(kept_documents)
            or any(a.page_content != b.page_content for a, b in zip(documents, kept_documents))
        ):
            return None
        plan = build_comparison_plan(query, documents_to_evidence(kept_documents))
        if plan is None:
            return None
        answer = render_comparison_plan(plan)
    except work.BudgetExceeded:
        answer = work.SAFE_BUDGET_MESSAGE
    except Exception as exc:
        log.warning("Fast comparison delivery unavailable: {}", type(exc).__name__)
        return None
    verdict = _finalize_answer(answer, kept_documents)
    return FastModeResult(
        answer=verdict.sanitized_content,
        sources=_docs_to_sources(kept_documents),
        retrieval_count=len(kept_documents),
        retrieval_time_ms=retrieval_ms,
        generation_time_ms=(time.perf_counter() - started) * 1000,
        answer_validation=verdict.metadata["answer_validation"],
        retrieval_diagnostics=diagnostics,
    )


def _retrieval_backend(top_k, filter_expr):
    from core.retrieval.workflow import get_retrieval_workflow, retrieval_workflow_enabled

    if retrieval_workflow_enabled():
        return get_retrieval_workflow(), {"final_k": top_k, "filter_expr": filter_expr}, True
    from core.retrieval.hybrid_retriever import get_hybrid_retriever

    return get_hybrid_retriever, {"top_k": top_k, "filter_expr": filter_expr}, False


def _retrieve_sync(query: str, top_k: int, filter_expr: str | None = None):
    backend, options, workflow = _retrieval_backend(top_k, filter_expr)
    if workflow:
        result = backend.retrieve(query, **options)
        return result.documents, result
    try:
        return work.run("retrieval", backend().retrieve, query, **options), None
    except work.BudgetExceeded:
        return [], None


async def _retrieve_async(query: str, top_k: int, filter_expr: str | None = None):
    backend, options, workflow = _retrieval_backend(top_k, filter_expr)
    if workflow:
        result = await backend.aretrieve(query, **options)
        return result.documents, result
    try:
        return await work.await_run("retrieval", backend().aretrieve, query, **options), None
    except work.BudgetExceeded:
        return [], None


def _format_context(documents) -> str:
    """Format retrieved documents into context string.

    Delegates to the shared :mod:`core.retrieval.formatting` layer (the single
    source of truth for the evidence-line format). The Chinese fallback labels
    (未知来源/未知标题) are preserved via ``defaults`` so existing prompts are
    unaffected.
    """
    from core.retrieval.formatting import format_documents

    context, _ = format_documents(documents, defaults={"source": "未知来源", "title": "未知标题"})
    return context


def _prepare_documents(documents, query=""):
    from core.retrieval.coverage import MIN_RELEVANCE, evidence_relevance
    from core.retrieval.evidence import (
        document_to_evidence,
        evidence_to_document,
        is_valid_evidence,
        prepare_evidence,
    )

    def supported(item):
        value = evidence_relevance(evidence_to_document(item))
        return value is not None and value >= MIN_RELEVANCE

    evidence = [document_to_evidence(doc, verify_retained_score=True) for doc in documents]
    if query:
        from core.segmented_generation import segmented_enabled

        if segmented_enabled(question=query):
            from core.procedure_generation import select_procedure_evidence

            evidence = select_procedure_evidence(evidence, query)
    prepared = prepare_evidence(evidence, token_budget=2048)
    if (
        not prepared["publication"]["reason"]
        and (
            prepared["truncated"]
            or any(item["metadata"].get("child_evidence") for item in evidence)
        )
        and not any(item["metadata"].get("facet_support") for item in evidence)
        and not any(supported(item) for item in prepared["evidence"])
    ):
        support, others = [], []
        for item in evidence:
            child = item["metadata"].get("child_evidence")
            if supported(item):
                support.append(item)
            elif is_valid_evidence(child) and supported(child):
                support.append(child)
            else:
                others.append(item)
        if support:
            prepared = prepare_evidence(support + others, token_budget=2048)
    kept_documents = [evidence_to_document(item) for item in prepared["evidence"]]
    return prepared["context"], kept_documents, prepared.get("publication")


def _terminal_result(state, documents, diagnostics, retrieval_ms, question=""):
    from core.generation import terminal_notice
    from core.prompts.domain_profile import get_active_profile
    from core.retrieval.evidence import documents_to_evidence, evidence_to_document

    answer, cited, unavailable = terminal_notice(
        question,
        state,
        diagnostics or {},
        documents_to_evidence(documents),
        empty=get_active_profile().empty_context_message,
        weak="现有资料不足以可靠回答该问题，请补充更具体的范围、标识符或相关文档。",
    )
    if unavailable:
        diagnostics = {**(diagnostics or {}), "degraded": True, "max_relevance": None}
    if cited is not None:
        documents = [evidence_to_document(item) for item in cited]
    return FastModeResult(
        answer,
        _docs_to_sources(documents),
        len(documents),
        retrieval_ms,
        0,
        retrieval_diagnostics=diagnostics,
    )


def _packed_diagnostics(documents, workflow_result, publication):
    from core.generation import coverage_after_packing
    from core.retrieval.corrective import evaluate_evidence

    diagnostics = coverage_after_packing(
        documents, workflow_result.diagnostics if workflow_result is not None else None, publication
    )
    plan = getattr(workflow_result, "plan", None)
    if plan is None or not diagnostics or (publication and publication.get("reason")):
        return diagnostics
    corrections = diagnostics.get("corrections") or {}
    if corrections.get("standalone") and any(
        d.metadata.get("correction_standalone") is True
        and d.metadata.get("correction_match") == "exact"
        and d.metadata.get("correction_id") in corrections.get("ids", [])
        for d in documents
    ):
        return {**diagnostics, "document_count": len(documents)}
    decision = evaluate_evidence(documents, plan, retry_index=plan.retry_budget)
    if diagnostics.get("should_generate") is False:
        return {
            **diagnostics,
            "max_relevance": decision.max_relevance,
            "document_count": len(documents),
        }
    return {
        **diagnostics,
        "state": decision.state.value,
        "should_generate": decision.should_generate,
        "degraded": diagnostics.get("degraded", False) or decision.degraded,
        "document_count": len(documents),
        "max_relevance": decision.max_relevance,
    }


def _docs_to_sources(documents) -> list[dict[str, Any]]:
    """Convert retrieved Documents to source dicts for API response."""
    from core.retrieval.citations import citation_snapshot

    sources = []
    for doc in documents:
        meta = getattr(doc, "metadata", None) or {}
        try:
            content = doc.page_content
        except AttributeError:
            content = str(doc)
        sources.append(citation_snapshot(content, meta, score=meta.get("score")))
    return sources


# Fast mode prompt — appends /no_think to suppress Qwen3 reasoning
_FAST_HUMAN_PROMPT = GENERATE_HUMAN_PROMPT.rstrip() + "\n\n/no_think"


def _get_chain(llm: BaseChatModel):
    """Build the generate chain (cached across calls)."""
    global _chain
    if bounded_local_rag(llm):
        return generation_chain(llm)
    cached = _chain
    if cached is not None and cached[0] is llm:
        return cached[1]
    from models.llm_models import bind_task_policy

    prompt, _ = _get_prompt(llm)
    chain = prompt | bind_task_policy(llm, "fast", source=llm) | StrOutputParser()
    _chain = (llm, chain)
    return chain


# Cache for the streaming prompt chain (no StrOutputParser — we iterate chunks directly)
_stream_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", GENERATE_SYSTEM_PROMPT),
        ("human", _FAST_HUMAN_PROMPT),
    ]
)


def _prompt_values(question, context, kept_documents):
    from core.prompts.evidence_answer import correction_prompt_options

    options = correction_prompt_options(
        getattr(doc, "metadata", None) or {} for doc in kept_documents
    )
    values = {"question": question, "context": context, **options}
    if all(
        rag_enabled(flag)
        for flag in ("FAST_NUMERIC_COMPARISON_ENABLED", "FAST_EVIDENCE_LED_ANSWER_ENABLED")
    ):
        try:
            from core.retrieval.evidence import documents_to_evidence

            values["fast_kept_evidence"] = documents_to_evidence(kept_documents)
        except Exception as exc:
            log.warning("Fast numeric evidence unavailable: {}", type(exc).__name__)
    return values


def _get_prompt(_llm: BaseChatModel):
    """Build Fast rules and report whether the candidate template is usable."""
    from core.prompts.evidence_answer import build_evidence_answer_prompt

    source = model_identity(_llm)
    enabled = {
        key: rag_enabled(flag, **source)
        for key, flag in (
            ("fast_citation_rules", "FAST_CITATION_PROMPT_ENABLED"),
            ("fast_answer_contract", "FAST_ANSWER_CONTRACT_ENABLED"),
            ("fast_query_reread", "FAST_QUERY_REREAD_ENABLED"),
            ("fast_evidence_led_rules", "FAST_EVIDENCE_LED_ANSWER_ENABLED"),
            ("fast_evidence_comparison_rules", "FAST_EVIDENCE_LED_ANSWER_ENABLED"),
        )
    }
    return build_evidence_answer_prompt(
        enabled=enabled,
        compact=rag_enabled("FAST_COMPACT_EVIDENCE_ENABLED", **source),
        numeric=rag_enabled("FAST_NUMERIC_COMPARISON_ENABLED", **source),
        fallback=_stream_prompt,
        **source,
    )


def _prepare_generation(query, documents, workflow_result, retrieval_ms):
    if workflow_result is not None and not workflow_result.should_generate:
        return _terminal_result(
            workflow_result.state.value, documents, workflow_result.diagnostics, retrieval_ms, query
        )

    if documents:
        context, kept_documents, publication = _prepare_documents(documents, query)
        diagnostics = _packed_diagnostics(kept_documents, workflow_result, publication)
        if diagnostics is not None and diagnostics.get("should_generate") is False:
            return _terminal_result(
                diagnostics.get("state", "weak"), kept_documents, diagnostics, retrieval_ms, query
            )
        if kept_documents and context.strip():
            planned = _planned_result(query, documents, kept_documents, diagnostics, retrieval_ms)
            if planned is not None:
                return planned
            original = documents[0].page_content if len(documents) == 1 else None
            return context, kept_documents, diagnostics, original

    return _terminal_result("empty", [], None, retrieval_ms, query)


def _finish_generation(
    answer, kept_documents, diagnostics, retrieval_ms, started, *, log_time, outcome=None
):
    answer = strip_think_tags(answer)
    verdict = _finalize_answer(answer, kept_documents) if answer else None
    if verdict is not None:
        answer = verdict.sanitized_content
        if outcome and verdict.metadata.get("output_check_failed"):
            outcome = generation_outcome(False, "output_check_failed")
    gen_ms = (time.perf_counter() - started) * 1000
    if log_time:
        log.info(f"Fast mode generation: {len(answer)} chars, {gen_ms:.0f}ms")
    return FastModeResult(
        answer=answer,
        sources=_docs_to_sources(kept_documents),
        retrieval_count=len(kept_documents),
        retrieval_time_ms=retrieval_ms,
        generation_time_ms=gen_ms,
        answer_validation=verdict.metadata["answer_validation"] if verdict else None,
        generation_outcome=outcome,
        retrieval_diagnostics=diagnostics,
    )


def _prepare_retrieved(query, retrieved, start):
    documents, workflow = retrieved
    elapsed = (time.perf_counter() - start) * 1000
    return _prepare_generation(query, documents, workflow, elapsed), elapsed


def _answer_steps(query, retrieved, start, *, asynchronous):
    from models.llm_models import get_llm

    prepared, elapsed = _prepare_retrieved(query, retrieved, start)
    if isinstance(prepared, FastModeResult):
        return prepared
    return (yield from _draft_steps(query, prepared, elapsed, get_llm(), asynchronous))


def _draft_steps(query, prepared, elapsed, llm, asynchronous):
    from core.retrieval.evidence import documents_to_evidence

    context, documents, diagnostics, original = prepared
    bounded = bounded_local_rag(llm)
    outcome = None
    chain = None if asynchronous else _get_chain(llm)
    started = time.perf_counter()
    try:
        values = (
            bounded_inputs(
                query,
                context,
                documents_to_evidence(documents),
                diagnostics=diagnostics,
                original_text=original,
            )
            if bounded
            else _prompt_values(query, context, documents)
        )
        answer = yield "generate", chain if chain is not None else _get_chain(llm), values
        if bounded:
            answer, outcome = complete_draft(answer, values)
    except work.BudgetExceeded:
        answer = work.SAFE_BUDGET_MESSAGE
        outcome = generation_outcome(False, "budget_exceeded")
    except ModelBusyError as exc:
        return FastModeResult(
            BUSY_ANSWER,
            [],
            0,
            elapsed,
            (time.perf_counter() - started) * 1000,
            generation_outcome=exc.outcome(),
        )
    except Exception as exc:
        if not bounded:
            raise
        log.warning("Bounded generation failed: {}", type(exc).__name__)
        answer, outcome = UNAVAILABLE_ANSWER, generation_outcome(False, "generation_failed")
    return _finish_generation(
        answer, documents, diagnostics, elapsed, started, log_time=True, outcome=outcome
    )


@request_scope
def fast_generate(query: str, top_k: int = 3, *, filter_expr: str | None = None) -> FastModeResult:
    start = time.perf_counter()
    retrieved = _retrieve_sync(query, top_k, filter_expr)
    return drive(_answer_steps(query, retrieved, start, asynchronous=False), model_step)


@request_scope
async def fast_generate_async(
    query: str, top_k: int = 3, *, filter_expr: str | None = None
) -> FastModeResult:
    start = time.perf_counter()
    retrieved = await _retrieve_async(query, top_k, filter_expr)
    return await adrive(_answer_steps(query, retrieved, start, asynchronous=True), amodel_step)


def _done_event(result):
    data = {
        "type": "done",
        "full_response": result.answer,
        "sources": result.sources,
        "processing_time_ms": result.retrieval_time_ms + result.generation_time_ms,
        "request_cost": result.request_cost,
    }
    if result.generation_outcome is not None:
        data["generation_outcome"] = result.generation_outcome
    if result.retrieval_diagnostics is not None:
        data["retrieval_diagnostics"] = result.retrieval_diagnostics
    if result.answer_validation is not None:
        data["answer_validation"] = result.answer_validation
    return data


@request_scope
async def fast_generate_stream(
    query: str,
    top_k: int = 3,
    *,
    filter_expr: str | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Emit status while drafting and publish only checked text."""
    t0 = time.perf_counter()
    retrieved = await _retrieve_async(query, top_k, filter_expr)
    prepared, retrieval_ms = _prepare_retrieved(query, retrieved, t0)
    if isinstance(prepared, FastModeResult):
        yield {"type": "token", "content": prepared.answer}
        yield _done_event(prepared)
        return
    context, kept_documents, diagnostics, _ = prepared

    # --- Stream generate ---
    from models.llm_models import bind_task_policy, get_llm

    llm = get_llm()
    if bounded_local_rag(llm):
        yield {"type": "status", "message": "正在生成并核验回答..."}
        result = await adrive(_draft_steps(query, prepared, retrieval_ms, llm, True), amodel_step)
        yield {"type": "token", "content": result.answer}
        yield _done_event(result)
        return
    prompt, _ = _get_prompt(llm)
    chain = prompt | bind_task_policy(llm, "fast", source=llm)

    t1 = time.perf_counter()
    parser = IncrementalThinkFilter()
    full_response = ""
    yield {"type": "status", "message": "正在生成并核验回答..."}
    try:
        async for chunk in work.stream_run(
            "generate", lambda: chain.astream(_prompt_values(query, context, kept_documents))
        ):
            if hasattr(chunk, "content") and chunk.content:
                full_response += parser.push(str(chunk.content))
        full_response += parser.finish()
    except work.BudgetExceeded:
        full_response = work.SAFE_BUDGET_MESSAGE
    gen_ms = (time.perf_counter() - t1) * 1000

    full_response = full_response.strip()

    if not full_response:
        yield {"type": "error", "message": "模型未返回可展示内容，请重试"}
        return

    verdict = _finalize_answer(full_response, kept_documents)
    full_response = verdict.sanitized_content
    result = FastModeResult(
        full_response,
        _docs_to_sources(kept_documents),
        len(kept_documents),
        retrieval_ms,
        gen_ms,
        retrieval_diagnostics=diagnostics,
        answer_validation=verdict.metadata["answer_validation"],
    )
    yield {"type": "token", "content": full_response}
    yield _done_event(result)
