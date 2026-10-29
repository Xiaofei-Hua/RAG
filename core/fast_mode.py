"""
Fast Mode Pipeline for Enterprise RAG Platform

Skips the full LangGraph pipeline and directly retrieves + generates.
Uses one shared workflow invocation (which may perform one bounded changed
retry) and at most one LLM call. Weak/conflict/empty states skip generation.

Thinking mode (current graph): Intent → Agent → Retrieve → Grade → Generate  (4+ LLM calls)
Fast mode (this module):       Retrieve → Generate                               (1 LLM call)
"""

from __future__ import annotations

import os
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from core import request_budget as work
from core.prompts.profile_prompts import GENERATE_HUMAN_PROMPT, GENERATE_SYSTEM_PROMPT
from core.request_scope import request_scope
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


def _terminal_message(state: str, diagnostics=None) -> str:
    if ((diagnostics or {}).get("publication") or {}).get("available") is False:
        return "文档可用状态暂时无法核验，请稍后重试。"
    if state == "conflict":
        return "检索到的资料存在无法自动消解的版本冲突，请指定适用版本或权威来源后重试。"
    if state == "weak":
        return "现有资料不足以可靠回答该问题，请补充更具体的范围、标识符或相关文档。"
    from core.prompts.domain_profile import get_active_profile

    return get_active_profile().empty_context_message


def _planned_result(query, documents, kept_documents, workflow_result, retrieval_ms):
    if os.getenv("FAST_COMPARISON_PLAN_ENABLED", "false").lower() != "true":
        return None
    started = time.perf_counter()
    try:
        work.check_active()
        from core.prompts.domain_profile import DomainProfile, get_active_profile
        from core.retrieval.comparison_plan import build_comparison_plan, render_comparison_plan
        from core.retrieval.evidence import documents_to_evidence

        profile = get_active_profile()
        if (
            profile.name != "general"
            or profile.section_template
            or profile.prompts != DomainProfile.general().prompts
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
        retrieval_diagnostics=workflow_result.diagnostics if workflow_result is not None else None,
    )


def _retrieve_sync(query: str, top_k: int, filter_expr: str | None = None):
    from core.retrieval.workflow import get_retrieval_workflow, retrieval_workflow_enabled

    if retrieval_workflow_enabled():
        result = get_retrieval_workflow().retrieve(
            query,
            final_k=top_k,
            filter_expr=filter_expr,
        )
        return result.documents, result
    from core.retrieval.hybrid_retriever import get_hybrid_retriever

    try:
        return work.run(
            "retrieval",
            get_hybrid_retriever().retrieve,
            query,
            top_k=top_k,
            filter_expr=filter_expr,
        ), None
    except work.BudgetExceeded:
        return [], None


async def _retrieve_async(query: str, top_k: int, filter_expr: str | None = None):
    from core.retrieval.workflow import get_retrieval_workflow, retrieval_workflow_enabled

    if retrieval_workflow_enabled():
        result = await get_retrieval_workflow().aretrieve(
            query,
            final_k=top_k,
            filter_expr=filter_expr,
        )
        return result.documents, result
    from core.retrieval.hybrid_retriever import get_hybrid_retriever

    try:
        return await work.await_run(
            "retrieval",
            get_hybrid_retriever().aretrieve,
            query,
            top_k=top_k,
            filter_expr=filter_expr,
        ), None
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


def _prepare_documents(documents):
    from core.retrieval.evidence import (
        documents_to_evidence,
        evidence_to_document,
        prepare_evidence,
    )

    prepared = prepare_evidence(documents_to_evidence(documents), token_budget=2048)
    kept_documents = [evidence_to_document(item) for item in prepared["evidence"]]
    return prepared["context"], kept_documents, prepared.get("publication")


def _coverage_terminal(documents, workflow_result, retrieval_ms, publication=None):
    from core.retrieval.coverage import recheck_coverage

    diagnostics = recheck_coverage(
        documents, workflow_result.diagnostics if workflow_result is not None else None
    )
    if publication and publication.get("reason"):
        diagnostics = {
            **(diagnostics or {}),
            "state": "weak" if documents else "empty",
            "should_generate": False,
            "degraded": True,
            "max_relevance": None,
            "publication": publication,
        }
    if diagnostics is None or diagnostics.get("should_generate") is not False:
        return None
    return FastModeResult(
        answer=_terminal_message(diagnostics.get("state", "weak"), diagnostics),
        sources=_docs_to_sources(documents),
        retrieval_count=len(documents),
        retrieval_time_ms=retrieval_ms,
        generation_time_ms=0,
        retrieval_diagnostics=diagnostics,
    )


def _docs_to_sources(documents) -> list[dict[str, Any]]:
    """Convert retrieved Documents to source dicts for API response."""
    from core.retrieval.citations import citation_snapshot

    return [
        citation_snapshot(
            getattr(doc, "page_content", str(doc)),
            getattr(doc, "metadata", None) or {},
            score=(getattr(doc, "metadata", None) or {}).get("score"),
        )
        for doc in documents
    ]


# Fast mode prompt — appends /no_think to suppress Qwen3 reasoning
_FAST_HUMAN_PROMPT = GENERATE_HUMAN_PROMPT.rstrip() + "\n\n/no_think"


def _get_chain(llm: BaseChatModel):
    """Build the generate chain (cached across calls)."""
    global _chain
    if _chain is None:
        from models.llm_models import bind_task_policy

        prompt, _ = _get_prompt(llm)
        _chain = prompt | bind_task_policy(llm, "fast", source=llm) | StrOutputParser()
    return _chain


# Cache for the streaming prompt chain (no StrOutputParser — we iterate chunks directly)
_stream_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", GENERATE_SYSTEM_PROMPT),
        ("human", _FAST_HUMAN_PROMPT),
    ]
)


def _prompt_values(question, context, kept_documents):
    values = {"question": question, "context": context}
    if all(
        os.getenv(flag, "false").lower() == "true"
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
    enabled = {
        key: os.getenv(flag, "false").lower() == "true"
        for key, flag in (
            ("fast_citation_rules", "FAST_CITATION_PROMPT_ENABLED"),
            ("fast_answer_contract", "FAST_ANSWER_CONTRACT_ENABLED"),
            ("fast_query_reread", "FAST_QUERY_REREAD_ENABLED"),
            ("fast_evidence_led_rules", "FAST_EVIDENCE_LED_ANSWER_ENABLED"),
            ("fast_evidence_comparison_rules", "FAST_EVIDENCE_LED_ANSWER_ENABLED"),
        )
    }
    if not any(enabled.values()):
        return _stream_prompt, False
    try:
        from core.prompts.domain_profile import get_active_profile

        profile = get_active_profile()
        rules = {key: profile.prompts.get(key) for key, active in enabled.items() if active}
        if any(not isinstance(rule, str) or not rule.strip() for rule in rules.values()):
            return _stream_prompt, False
        if (
            enabled["fast_evidence_led_rules"]
            and os.getenv("FAST_COMPACT_EVIDENCE_ENABLED", "false").lower() == "true"
        ):
            try:
                candidate = profile.prompts.get("fast_compact_evidence_rules")
                if isinstance(candidate, str) and candidate.strip():
                    candidate.format(
                        question="",
                        context="",
                        fast_response_language="",
                        fast_comparison_guidance="",
                    )
                    rules["fast_evidence_led_rules"] = candidate
            except Exception as exc:
                log.warning("Fast compact rules unavailable: {}", type(exc).__name__)
        if "fast_evidence_comparison_rules" in rules:
            rules["fast_evidence_comparison_rules"].format()
        system = profile.prompts["generate_system"]
        human = profile.prompts["generate_human"].rstrip()
        for key in ("fast_citation_rules",):
            if key in rules:
                system += "\n\n" + rules[key]
        for key in ("fast_query_reread", "fast_evidence_led_rules"):
            if key in rules:
                human += "\n\n" + rules[key]
        prompt = ChatPromptTemplate.from_messages(
            [("system", system), ("human", human + "\n\n/no_think")]
        )
        prompt.format_messages(
            question="", context="", fast_response_language="", fast_comparison_guidance=""
        )
        numeric_rules = None
        if (
            enabled["fast_evidence_led_rules"]
            and os.getenv("FAST_NUMERIC_COMPARISON_ENABLED", "false").lower() == "true"
        ):
            try:
                candidate = profile.prompts.get("fast_numeric_comparison_rules")
                if isinstance(candidate, str) and candidate.strip():
                    numeric_rules = candidate.format()
            except Exception as exc:
                log.warning("Fast numeric rules unavailable: {}", type(exc).__name__)
        contract_enabled = "fast_answer_contract" in rules
        evidence_enabled = "fast_evidence_led_rules" in rules
        if not contract_enabled and not evidence_enabled:
            return prompt, enabled["fast_citation_rules"]
        guided = prompt
        if contract_enabled:
            guided = ChatPromptTemplate.from_messages(
                [
                    ("system", system + "\n\n" + rules["fast_answer_contract"]),
                    ("human", human + "\n\n/no_think"),
                ]
            )
            guided.format_messages(
                question="", context="", fast_response_language="", fast_comparison_guidance=""
            )

        def render(values):
            selected = prompt
            if contract_enabled:
                try:
                    from core.retrieval.comparison import condition_guidance_needed

                    if condition_guidance_needed(values["question"], values["context"]):
                        selected = guided
                except Exception as exc:
                    log.warning("Fast condition guidance unavailable: {}", type(exc).__name__)
            if evidence_enabled:
                language = "原问题明确指定的语言；未指定时用原问题的主要语言"
                try:
                    from core.prompts.answer_language import answer_language_hint

                    language = answer_language_hint(values["question"]) or language
                except Exception as exc:
                    log.warning("Fast language hint unavailable: {}", type(exc).__name__)
                comparison = ""
                try:
                    from core.prompts.answer_task import comparison_instruction_applicable

                    if comparison_instruction_applicable(values["question"]):
                        comparison = rules["fast_evidence_comparison_rules"]
                except Exception as exc:
                    log.warning("Fast comparison instruction unavailable: {}", type(exc).__name__)
                values = {
                    **values,
                    "fast_response_language": language,
                    "fast_comparison_guidance": comparison,
                }
            result = selected.invoke(values)
            if numeric_rules and values.get("fast_kept_evidence"):
                try:
                    import json

                    from core.retrieval.numeric_comparison import numeric_comparison

                    derived = numeric_comparison(values["question"], values["fast_kept_evidence"])
                    if derived is not None:
                        result.messages[-1].content += (
                            "\n\n"
                            + numeric_rules
                            + "\n<<<DERIVED_RECORD_VALUES>>>\n"
                            + json.dumps(derived, ensure_ascii=False)
                            + "\n<<<END_DERIVED_RECORD_VALUES>>>"
                        )
                except Exception as exc:
                    log.warning("Fast numeric guidance unavailable: {}", type(exc).__name__)
            return result

        async def arender(values):
            return render(values)

        return RunnableLambda(render, afunc=arender), enabled["fast_citation_rules"]
    except Exception as exc:
        log.warning("Fast answer prompt unavailable: {}", type(exc).__name__)
        return _stream_prompt, False


@request_scope
def fast_generate(
    query: str,
    top_k: int = 3,
    *,
    filter_expr: str | None = None,
) -> FastModeResult:
    """
    Fast mode: direct retrieve + generate (synchronous).
    Uses /no_think to suppress Qwen3 reasoning for lower latency.

    Args:
        query: User question
        top_k: Number of documents to retrieve

    Returns:
        FastModeResult with answer, sources, and timing info
    """
    # --- Retrieve ---
    t0 = time.perf_counter()
    documents, workflow_result = _retrieve_sync(query, top_k, filter_expr)
    retrieval_ms = (time.perf_counter() - t0) * 1000

    log.info(f"Fast mode retrieval: {len(documents)} docs, {retrieval_ms:.0f}ms")

    if workflow_result is not None and not workflow_result.should_generate:
        return FastModeResult(
            answer=_terminal_message(workflow_result.state.value, workflow_result.diagnostics),
            sources=_docs_to_sources(documents),
            retrieval_count=len(documents),
            retrieval_time_ms=retrieval_ms,
            generation_time_ms=0,
            retrieval_diagnostics=workflow_result.diagnostics,
        )

    if not documents:
        from core.prompts.domain_profile import get_active_profile

        return FastModeResult(
            answer=get_active_profile().empty_context_message,
            sources=[],
            retrieval_count=0,
            retrieval_time_ms=retrieval_ms,
            generation_time_ms=0,
        )

    # --- Generate ---
    context, kept_documents, publication = _prepare_documents(documents)
    terminal = _coverage_terminal(kept_documents, workflow_result, retrieval_ms, publication)
    if terminal is not None:
        return terminal
    if not kept_documents or not context.strip():
        from core.prompts.domain_profile import get_active_profile

        return FastModeResult(
            answer=get_active_profile().empty_context_message,
            sources=[],
            retrieval_count=0,
            retrieval_time_ms=retrieval_ms,
            generation_time_ms=0,
        )

    planned = _planned_result(query, documents, kept_documents, workflow_result, retrieval_ms)
    if planned is not None:
        return planned

    from models.llm_models import get_llm

    llm = get_llm()
    chain = _get_chain(llm)

    t1 = time.perf_counter()
    try:
        answer = work.run("generate", chain.invoke, _prompt_values(query, context, kept_documents))
    except work.BudgetExceeded:
        answer = work.SAFE_BUDGET_MESSAGE
    answer = strip_think_tags(answer)
    verdict = _finalize_answer(answer, kept_documents) if answer else None
    if verdict is not None:
        answer = verdict.sanitized_content
    gen_ms = (time.perf_counter() - t1) * 1000

    log.info(f"Fast mode generation: {len(answer)} chars, {gen_ms:.0f}ms")

    return FastModeResult(
        answer=answer,
        sources=_docs_to_sources(kept_documents),
        retrieval_count=len(kept_documents),
        retrieval_time_ms=retrieval_ms,
        generation_time_ms=gen_ms,
        answer_validation=verdict.metadata["answer_validation"] if verdict else None,
        retrieval_diagnostics=(
            workflow_result.diagnostics if workflow_result is not None else None
        ),
    )


@request_scope
async def fast_generate_stream(
    query: str,
    top_k: int = 3,
    *,
    filter_expr: str | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """
    Fast mode: direct retrieve + streaming generate.

    Yields SSE-style event dicts:
        {"type": "status", ...}
        {"type": "token", "content": ...}
        {"type": "sources", "data": [...]}
        {"type": "done", ...}

    Args:
        query: User question
        top_k: Number of documents to retrieve
    """
    # --- Retrieve ---
    t0 = time.perf_counter()
    documents, workflow_result = await _retrieve_async(query, top_k, filter_expr)
    retrieval_ms = (time.perf_counter() - t0) * 1000

    log.info(f"Fast mode retrieval: {len(documents)} docs, {retrieval_ms:.0f}ms")

    if workflow_result is not None and not workflow_result.should_generate:
        terminal = _terminal_message(workflow_result.state.value, workflow_result.diagnostics)
        work.mark_checked_body()
        yield {"type": "token", "content": terminal}
        yield {
            "type": "done",
            "request_cost": work.snapshot("pre_publish"),
            "full_response": terminal,
            "sources": _docs_to_sources(documents),
            "processing_time_ms": retrieval_ms,
            "retrieval_diagnostics": workflow_result.diagnostics,
        }
        return

    if not documents:
        from core.prompts.domain_profile import get_active_profile

        empty_msg = get_active_profile().empty_context_message
        work.mark_checked_body()
        yield {"type": "token", "content": empty_msg}
        # full_response must carry the same message as the non-streaming
        # path's `answer` (fast_generate), not an empty string (B5).
        yield {
            "type": "done",
            "request_cost": work.snapshot("pre_publish"),
            "full_response": empty_msg,
            "sources": [],
            "processing_time_ms": retrieval_ms,
        }
        return

    context, kept_documents, publication = _prepare_documents(documents)
    terminal = _coverage_terminal(kept_documents, workflow_result, retrieval_ms, publication)
    if terminal is not None:
        work.mark_checked_body()
        yield {"type": "token", "content": terminal.answer}
        yield {
            "type": "done",
            "request_cost": work.snapshot("pre_publish"),
            "full_response": terminal.answer,
            "sources": terminal.sources,
            "processing_time_ms": retrieval_ms,
            "retrieval_diagnostics": terminal.retrieval_diagnostics,
        }
        return
    if not kept_documents or not context.strip():
        from core.prompts.domain_profile import get_active_profile

        empty_msg = get_active_profile().empty_context_message
        work.mark_checked_body()
        yield {"type": "token", "content": empty_msg}
        yield {
            "type": "done",
            "request_cost": work.snapshot("pre_publish"),
            "full_response": empty_msg,
            "sources": [],
            "processing_time_ms": retrieval_ms,
        }
        return

    planned = _planned_result(query, documents, kept_documents, workflow_result, retrieval_ms)
    if planned is not None:
        yield {"type": "token", "content": planned.answer}
        yield {
            "type": "done",
            "full_response": planned.answer,
            "sources": planned.sources,
            "processing_time_ms": retrieval_ms + planned.generation_time_ms,
            "answer_validation": planned.answer_validation,
            "request_cost": planned.request_cost,
            **(
                {"retrieval_diagnostics": planned.retrieval_diagnostics}
                if planned.retrieval_diagnostics is not None
                else {}
            ),
        }
        return

    # --- Stream generate ---
    from models.llm_models import bind_task_policy, get_llm

    llm = get_llm()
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
                public = parser.push(str(chunk.content))
                if public:
                    full_response += public
        tail = parser.finish()
        if tail:
            full_response += tail
    except work.BudgetExceeded:
        full_response = work.SAFE_BUDGET_MESSAGE
    gen_ms = (time.perf_counter() - t1) * 1000

    full_response = full_response.strip()

    if not full_response:
        yield {"type": "error", "message": "模型未返回可展示内容，请重试"}
        return

    verdict = _finalize_answer(full_response, kept_documents)
    full_response = verdict.sanitized_content
    work.mark_checked_body()
    yield {"type": "token", "content": full_response}

    log.info(f"Fast mode stream done: {len(full_response)} chars, {gen_ms:.0f}ms")

    yield {
        "type": "done",
        "full_response": full_response,
        "sources": _docs_to_sources(kept_documents),
        "processing_time_ms": retrieval_ms + gen_ms,
        "answer_validation": verdict.metadata["answer_validation"],
        "request_cost": work.snapshot("pre_publish"),
        **(
            {"retrieval_diagnostics": workflow_result.diagnostics}
            if workflow_result is not None
            else {}
        ),
    }


@request_scope
async def fast_generate_async(
    query: str,
    top_k: int = 3,
    *,
    filter_expr: str | None = None,
) -> FastModeResult:
    """Native async fast mode for non-streaming API calls."""
    t0 = time.perf_counter()
    documents, workflow_result = await _retrieve_async(query, top_k, filter_expr)
    retrieval_ms = (time.perf_counter() - t0) * 1000
    if workflow_result is not None and not workflow_result.should_generate:
        return FastModeResult(
            answer=_terminal_message(workflow_result.state.value, workflow_result.diagnostics),
            sources=_docs_to_sources(documents),
            retrieval_count=len(documents),
            retrieval_time_ms=retrieval_ms,
            generation_time_ms=0,
            retrieval_diagnostics=workflow_result.diagnostics,
        )
    if not documents:
        from core.prompts.domain_profile import get_active_profile

        return FastModeResult(
            answer=get_active_profile().empty_context_message,
            sources=[],
            retrieval_count=0,
            retrieval_time_ms=retrieval_ms,
            generation_time_ms=0,
        )

    context, kept_documents, publication = _prepare_documents(documents)
    terminal = _coverage_terminal(kept_documents, workflow_result, retrieval_ms, publication)
    if terminal is not None:
        return terminal
    if not kept_documents or not context.strip():
        from core.prompts.domain_profile import get_active_profile

        return FastModeResult(
            answer=get_active_profile().empty_context_message,
            sources=[],
            retrieval_count=0,
            retrieval_time_ms=retrieval_ms,
            generation_time_ms=0,
        )

    planned = _planned_result(query, documents, kept_documents, workflow_result, retrieval_ms)
    if planned is not None:
        return planned

    from models.llm_models import get_llm

    t1 = time.perf_counter()
    try:
        answer = await work.await_run(
            "generate",
            _get_chain(get_llm()).ainvoke,
            _prompt_values(query, context, kept_documents),
        )
    except work.BudgetExceeded:
        answer = work.SAFE_BUDGET_MESSAGE
    answer = strip_think_tags(answer)
    verdict = _finalize_answer(answer, kept_documents) if answer else None
    if verdict is not None:
        answer = verdict.sanitized_content
    generation_ms = (time.perf_counter() - t1) * 1000
    return FastModeResult(
        answer=answer,
        sources=_docs_to_sources(kept_documents),
        retrieval_count=len(kept_documents),
        retrieval_time_ms=retrieval_ms,
        generation_time_ms=generation_ms,
        answer_validation=verdict.metadata["answer_validation"] if verdict else None,
        retrieval_diagnostics=(
            workflow_result.diagnostics if workflow_result is not None else None
        ),
    )
