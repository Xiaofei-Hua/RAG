"""
Chat Router for Enterprise RAG Platform

Handles conversation/chat endpoints.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from pydantic import BaseModel, Field

from api.schemas.chat import SourceDocument
from core import request_budget as work
from core.prompts.profile_prompts import (
    GENERAL_CHAT_SYSTEM_PROMPT,
    GENERATE_SYSTEM_PROMPT,
    GRADE_HUMAN_PROMPT,
    GRADE_SYSTEM_PROMPT,
    INTENT_CLASSIFICATION_PROMPT,
    PER_DOC_GRADE_HUMAN_PROMPT,
    PER_DOC_GRADE_SYSTEM_PROMPT,
)
from utils.log_utils import log
from utils.think_tag_utils import IncrementalThinkFilter, sanitize_model_text

router = APIRouter()

PUBLIC_CONTRACT_VERSION = 2
EMPTY_PUBLIC_MESSAGE = "模型未返回可展示内容，请重试"
SAFE_DEGRADED_MESSAGE = "服务暂时受限，当前无法完成请求。请稍后重试。"


def _profile():
    """Active domain profile accessor (cached in domain_profile module).

    Used to derive the prompt_profile label strings (``<label>_<suffix>`` etc.)
    and identity/section behaviour from the configured domain instead of
    hardcoding domain-specific labels.
    """
    from core.prompts.domain_profile import get_active_profile

    return get_active_profile()


# =============================================================================
# Request/Response Models
# =============================================================================


class ChatMessage(BaseModel):
    """Single chat message."""

    role: str = Field(..., description="Message role: user, assistant, or system")
    content: str = Field(..., description="Message content")
    timestamp: float | None = Field(None, description="Unix timestamp when message was saved")
    sources: list[SourceDocument] = Field(default_factory=list)


class ChatRequest(BaseModel):
    """Chat request model."""

    message: str = Field(..., description="User message", min_length=1)
    session_id: str | None = Field(None, description="Session ID for conversation continuity")
    stream: bool = Field(False, description="Enable streaming response")
    include_sources: bool = Field(True, description="Include source documents in response")
    mode: Literal["thinking", "fast"] = Field(
        "thinking",
        description="Response mode: 'thinking' uses full graph pipeline, 'fast' uses direct retrieval + generation",
    )


class ChatResponse(BaseModel):
    """Chat response model."""

    response: str = Field(..., description="Assistant response")
    session_id: str = Field(..., description="Session ID")
    intent: str = Field(..., description="Detected intent")
    sources: list[SourceDocument] = Field(default_factory=list, description="Source documents")
    processing_time_ms: float = Field(..., description="Processing time in milliseconds")
    metadata: dict = Field(default_factory=dict, description="Additional metadata")


class StructuredAnswer(BaseModel):
    """Structured answer extracted from a model response.

    Fields are domain-neutral positional slots. The active domain profile's
    ``section_template`` labels fill them positionally (summary, details, steps,
    notes, sources, gaps); the matching labels are returned alongside as
    ``section_labels`` so the UI can render the profile-specific captions
    (e.g. an aviation profile shows "风险与安全提示" for ``notes``) instead of
    hardcoding generic labels. Profiles without a section template yield
    free-form answers (caller gets None from ``_extract_structured_answer``).
    """

    summary: str = ""
    details: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    notes: str = ""
    sources: list[str] = Field(default_factory=list)
    gaps: str = ""


class ChatHistoryResponse(BaseModel):
    """Chat history response."""

    session_id: str
    messages: list[ChatMessage]
    total_messages: int
    contract_version: int = PUBLIC_CONTRACT_VERSION
    complete: bool
    degraded: bool
    backend: str


# =============================================================================
# Helpers
# =============================================================================


def _confidence_level(confidence: float | None) -> str:
    """Map a numeric confidence to a coarse level for the UI."""
    if confidence is None:
        return "unknown"
    if confidence >= 0.8:
        return "high"
    if confidence >= 0.5:
        return "medium"
    return "low"


async def _capture(
    http_request: Request | None,
    request_message: str,
    answer: str,
    sources: list,
    reasoning: str,
    route: str,
    prompt_profile: str,
    intent: str,
    metadata: dict,
    latency_ms: float,
    trace_id: str,
    session_id: str,
) -> None:
    """
    Capture this inference for the evaluation flywheel (sampled).

    Never raises — capture failures are logged but never break the chat
    response. The sampled trace_id / message_id are written back into
    ``metadata`` so the client can reference them when submitting feedback.
    """
    try:
        from agent.eval.capture import maybe_capture_inference

        await asyncio.to_thread(
            maybe_capture_inference,
            request_message=request_message,
            answer=answer,
            sources=sources,
            # Reasoning is deliberately excluded from the public/evaluation
            # boundary; only the sanitized answer is persisted here.
            reasoning="",
            route=route,
            prompt_profile=prompt_profile,
            intent=intent,
            metadata=metadata,
            latency_ms=latency_ms,
            trace_id=trace_id,
            session_id=session_id,
        )
    except Exception as exc:  # noqa: BLE001 - capture must not break chat
        log.debug("inference capture skipped: {}", type(exc).__name__)


def _extract_sources(messages: list) -> list[SourceDocument]:
    """Extract source documents from graph result messages."""
    from core.retrieval.scoring import finite_real

    sources = []
    seen = set()
    for msg in messages:
        if isinstance(msg, ToolMessage):
            content = msg.content
            if isinstance(content, list):
                content = " ".join(
                    item.get("text", "") if isinstance(item, dict) else str(item)
                    for item in content
                )
            if content and content not in seen:
                seen.add(content)
                # ToolMessage may not have metadata attribute or it may be None
                meta = getattr(msg, "metadata", None) or {}
                if isinstance(meta, dict):
                    source = meta.get("source")
                    title = meta.get("title")
                    score = finite_real(meta.get("score"))
                else:
                    source, title, score = None, None, None
                if not source:
                    source = _extract_line_value(content, "Source")
                if not title:
                    title = _extract_line_value(content, "Title")
                parsed_score = _extract_line_value(content, "Score")
                if parsed_score:
                    parsed_value = finite_real(parsed_score)
                    if parsed_value is not None:
                        score = parsed_value
                sources.append(
                    SourceDocument(
                        content=content[:500],
                        source=source,
                        title=title,
                        score=score,
                    )
                )
    return sources


def _extract_sources_from_evidence(evidence: list[dict]) -> list[SourceDocument]:
    sources = []
    for item in evidence:
        if not isinstance(item, dict):
            continue
        from core.retrieval.citations import citation_snapshot

        metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        sources.append(
            SourceDocument(
                **citation_snapshot(
                    item.get("content"),
                    metadata,
                    source=item.get("source"),
                    title=item.get("title"),
                    score=item.get("score"),
                )
            )
        )
    return sources


def _extract_line_value(text: str, key: str) -> str | None:
    """Extract a value from a line like `Key: value`."""
    pattern = rf"(?im)^\s*{re.escape(key)}\s*:\s*(.+?)\s*$"
    match = re.search(pattern, text)
    if match:
        value = match.group(1).strip()
        return value if value else None
    return None


def _extract_section(text: str, title: str, next_titles: list[str]) -> str:
    """Extract section content from a structured answer (【title】...)."""
    marker = f"【{title}】"
    start = text.find(marker)
    if start < 0:
        return ""
    start += len(marker)
    end = len(text)
    for next_title in next_titles:
        next_marker = f"【{next_title}】"
        idx = text.find(next_marker, start)
        if idx >= 0:
            end = min(end, idx)
    return text[start:end].strip()


def _extract_numbered_items(text: str) -> list[str]:
    """Parse numbered items from a section."""
    if not text:
        return []
    items = re.findall(r"(?:^|\n)\s*\d+[.)、]\s*(.+)", text)
    if items:
        return [item.strip() for item in items if item.strip()]
    # Fallback: split by lines when numbering is absent
    return [line.strip("- ").strip() for line in text.splitlines() if line.strip()]


def _active_sections() -> list[str]:
    """Section template from the active domain profile (empty for general)."""
    from core.prompts.domain_profile import get_active_profile

    return list(get_active_profile().section_template)


def _extract_structured_answer(answer: str) -> StructuredAnswer | None:
    """
    Extract structured answer blocks from a generated response.

    The section order is sourced from the active domain profile's
    ``section_template``. When the profile defines no sections (e.g. the
    general profile), this returns None — the answer is treated as free-form.
    """
    section_order = _active_sections()
    if not section_order:
        return None

    extracted: dict[str, str] = {}
    for idx, section in enumerate(section_order):
        extracted[section] = _extract_section(answer, section, section_order[idx + 1 :])

    if not any(extracted.values()):
        return None

    # Map extracted sections into the StructuredAnswer schema. Fields are
    # domain-neutral positional slots; the active profile's section labels fill
    # them positionally (summary, details, steps, notes, sources, gaps). The
    # UI renders the profile's own captions via ``section_labels`` (F-C1), so
    # these field names carry no domain semantics. Profiles with fewer
    # sections simply leave later fields empty.
    vals = list(extracted.values())

    def _at(i: int) -> str:
        return vals[i] if i < len(vals) else ""

    return StructuredAnswer(
        summary=_at(0),
        details=_extract_numbered_items(_at(1)),
        steps=_extract_numbered_items(_at(2)),
        notes=_at(3),
        sources=_extract_numbered_items(_at(4)),
        gaps=_at(5),
    )


def _looks_like_domain_query(message: str) -> bool:
    """
    Heuristic domain-query detection to prevent misrouting.

    Keywords and regex patterns are sourced from the active domain profile,
    so this fast-path matches the configured domain (general by default;
    aviation when ``DOMAIN_PROFILE=aviation_phm``). The general profile has no
    domain keywords/patterns, so this returns False and lets the intent
    classifier decide.
    """
    from core.prompts.domain_profile import get_active_profile

    text = (message or "").lower()
    if not text:
        return False

    profile = get_active_profile()
    # Use domain-specific vocabulary (not the classifier's rag_keywords, which
    # include generic question words like 如何/什么 that would route nearly
    # every query to RAG).
    domain_kws = profile.domain_keywords or profile.rag_keywords
    keywords = [kw.lower() for kw in domain_kws]
    if any(k in text for k in keywords):
        return True

    # Domain-specific query patterns (e.g. chapter codes for a domain that uses them).
    for pattern in profile.query_patterns:
        try:
            if re.search(pattern, text, flags=re.IGNORECASE):
                return True
        except re.error:
            continue

    return False


def _is_identity_capability_query(message: str) -> bool:
    """Detect 'who are you / what can you do' style questions.

    Bug2 Layer ①: detection is driven by the active domain profile's
    ``capability_keywords`` (substring fast-path) and ``capability_patterns``
    (regex fuzzy fallback), NOT a hardcoded regex list. This satisfies the
    "no domain literals in source" invariant (core/prompts/domain_profile.py)
    and lets each domain tune which self-referential questions get the canned
    ``identity_response``. The regex layer is the fuzzy backstop so the
    keyword list need not be exhaustive — Layer ② confidence gate catches
    anything missed here.
    """
    from core.prompts.domain_profile import get_active_profile

    text = (message or "").strip().lower()
    if not text:
        return False
    profile = get_active_profile()
    # Substring match (lowercased; .lower() only matters for English patterns).
    keywords = [kw.lower() for kw in profile.capability_keywords]
    if any(k in text for k in keywords):
        return True
    # Regex fuzzy fallback (IGNORECASE covers English; Chinese has no case).
    for pattern in profile.capability_patterns:
        try:
            if re.search(pattern, text, flags=re.IGNORECASE):
                return True
        except re.error:
            continue
    return False


async def _load_history_for_rag(session_id: str, session_memory) -> list:
    """Load + compress session history for the multi-turn RAG path (REQ-CR-001).

    Reads history from session_memory, compresses via rolling summary when the
    conversation is long, and returns messages oldest-first. Degrades to []
    (single-turn) on any failure — never blocks the RAG path.
    """
    try:
        history = await session_memory.get_messages(session_id)
        history = list(reversed(history))  # oldest-first
        if not history:
            return []
        if _conversational_rag_enabled():
            from core.memory.summarizer import compress_history

            return await compress_history(history)
        return history
    except Exception:  # noqa: BLE001 — degrade to single-turn
        return []


def _conversational_rag_enabled() -> bool:
    """Whether multi-turn RAG (history injection + condensation) is enabled."""
    import os

    return os.getenv("CONVERSATIONAL_RAG_ENABLED", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


async def _run_general_chat(
    message: str, session_id: str, session_memory, *, streaming: bool = False
) -> tuple[str, list, float | None, bool, str]:
    """Run the general_chat LLM path (no retrieval).

    Bug2 Layer ⑤: shared by the direct general_chat route (intent=general_chat)
    and the sentinel takeover (generate node shunted a misrouted general
    question). Returns (answer, sources, confidence, refused, reasoning).
    """
    from models.llm_models import get_llm

    llm = get_llm()
    history = await session_memory.get_messages(session_id)
    history = list(reversed(history))  # oldest-first
    history_msgs = [SystemMessage(content=GENERAL_CHAT_SYSTEM_PROMPT)]
    for hm in history:
        history_msgs.append(hm)
    history_msgs.append(HumanMessage(content=message))
    try:
        if streaming:
            chunks = []
            async for chunk in work.stream_run("generate", lambda: llm.astream(history_msgs)):
                if getattr(chunk, "content", None):
                    chunks.append(str(chunk.content))
            answer = sanitize_model_text("".join(chunks))
        else:
            response = await work.await_run("generate", llm.ainvoke, history_msgs)
            answer = sanitize_model_text(response.content)
        if answer.strip():
            from agent.guardrails.manager import GuardrailManager
            from agent.guardrails.types import GuardrailConfig

            work.check_active()
            manager = GuardrailManager(
                GuardrailConfig(
                    enable_hallucination_check=False,
                    enable_structure_check=False,
                    enable_pii_check=True,
                    pii_redact_output=True,
                )
            )
            answer = manager.finalize_output(answer).sanitized_content
            work.check_active()
    except work.BudgetExceeded:
        answer = work.SAFE_BUDGET_MESSAGE
    return answer, [], None, False, ""


def _history_sources(additional_kwargs):
    from pydantic import ValidationError

    sources = (additional_kwargs or {}).get("sources", [])
    if not isinstance(sources, list):
        return []
    restored = []
    for item in sources[:20]:
        if isinstance(item, dict):
            try:
                restored.append(SourceDocument(**item))
            except ValidationError:
                continue
    return restored


async def _save_exchange(session_memory, session_id: str, question: str, answer: str, sources=None):
    """Persist one complete exchange and return true/false/unknown."""
    try:
        result = await session_memory.save_exchange(
            session_id,
            HumanMessage(content=question),
            AIMessage(
                content=answer,
                additional_kwargs={
                    "sources": [
                        source.model_dump()
                        if isinstance(source, SourceDocument)
                        else SourceDocument(**source).model_dump()
                        for source in sources or []
                    ]
                },
            ),
        )
        persisted = getattr(result, "persisted", None)
        return persisted if persisted is True or persisted is False else None
    except Exception as exc:  # noqa: BLE001 - history never breaks an answer
        log.warning("Session exchange save failed: {}", type(exc).__name__)
        return None


def _public_answer_or_502(value: str) -> str:
    answer = sanitize_model_text(value)
    if not answer.strip():
        raise HTTPException(status_code=502, detail=EMPTY_PUBLIC_MESSAGE)
    work.mark_checked_body()
    return answer


def _safe_degraded_answer(handler, query: str) -> str:
    """Build a non-empty degraded body without echoing internal exceptions."""
    try:
        candidate = handler.generate_degraded_response(query).content
    except Exception as exc:  # noqa: BLE001 - fixed safe fallback below
        log.warning("Degraded response builder failed: {}", type(exc).__name__)
        candidate = ""
    return sanitize_model_text(candidate) or SAFE_DEGRADED_MESSAGE


def _sse(event: dict) -> str:
    """Format an SSE event."""
    if event.get("type") == "token" and event.get("content"):
        work.mark_checked_body()
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


def _public_retrieval_diagnostics(value) -> dict | None:
    if not isinstance(value, dict):
        return None
    scalar_keys = (
        "state",
        "should_generate",
        "degraded",
        "retry_action",
        "document_count",
        "retrieval_cache_hit",
        "retrieval_identity",
        "filter_kind",
        "filter_fingerprint",
        "elapsed_ms",
        "max_relevance",
        "coverage_reason",
    )
    result = {
        key: value[key]
        for key in scalar_keys
        if key in value and (value[key] is None or type(value[key]) in (bool, int, float, str))
    }
    for key, allowed in (
        ("publication", ("available", "removed", "reason")),
        ("facet_coverage", ("required", "supported", "missing", "unknown")),
        ("primary_channel_status", ("dense", "sparse", "graph")),
        ("optional_channel_status", ("raptor", "visual")),
        ("channel_counts", ("dense", "sparse", "graph", "raptor", "visual")),
    ):
        nested = value.get(key)
        if isinstance(nested, dict):
            result[key] = {
                field: nested[field]
                for field in allowed
                if field in nested
                and (
                    nested[field] is None
                    or type(nested[field]) in (bool, int, float, str)
                    or isinstance(nested[field], list)
                    and len(nested[field]) <= 64
                    and all(isinstance(item, str) for item in nested[field])
                )
            }
    return result


def _build_metadata(
    *,
    route: str,
    prompt_profile: str,
    message_id: str,
    trace_id: str,
    intent_confidence: float | None,
    intent_reasoning: str,
    source_count: int,
    structured_answer,
    force_rag: bool = False,
    reasoning: str = "",
    confidence=None,
    confidence_level: str | None = None,
    refused: bool = False,
    history_persisted: bool | None = None,
    degradation_code: str | None = None,
    answer_validation: dict | None = None,
    retrieval_diagnostics: dict | None = None,
) -> dict:
    """Build the per-response metadata dict shared by chat() and chat_stream().

    Q7 (F-EG-09): both the non-streaming and SSE paths emitted near-identical
    metadata dicts inline, which drifted whenever one was updated without the
    other. Centralizing the shape here makes the contract explicit — every
    route returns the same key set, so the frontend / eval flywheel can rely
    on it. Characterization tests in test_e2e_chat.py pin trace_id,
    prompt_profile, message_id, route, confidence_level, refused.

    ``structured_answer`` carries the domain-neutral positional slots; the
    accompanying ``section_labels`` are the active profile's section captions
    so the UI renders profile-specific labels (e.g. an aviation profile shows
    "风险与安全提示") rather than hardcoded generic text (domain-generalization
    F-C1).
    """
    meta = {
        "request_cost": work.snapshot("pre_publish"),
        "contract_version": PUBLIC_CONTRACT_VERSION,
        "intent_confidence": intent_confidence,
        "source_count": source_count,
        "structured_answer": structured_answer.model_dump() if structured_answer else None,
        "section_labels": _active_sections(),
        "route": route,
        "prompt_profile": prompt_profile,
        "force_rag": force_rag,
        "message_id": message_id,
        "trace_id": trace_id,
        "history_persisted": history_persisted,
    }
    # Answer-trustworthiness fields. The pre-refactor chat() always included
    # these (confidence_level defaults to "unknown" when confidence is None),
    # even on general_chat where there is no grounding signal — the refuse test
    # and frontend rely on confidence_level being present on every route. Keep
    # the same shape so the refactor is behavior-preserving.
    meta["confidence"] = confidence
    meta["confidence_level"] = (
        confidence_level if confidence_level is not None else _confidence_level(confidence)
    )
    meta["refused"] = refused
    if isinstance(answer_validation, dict):
        meta["answer_validation"] = answer_validation
    if degradation_code:
        meta["degradation_code"] = degradation_code
    diagnostics = _public_retrieval_diagnostics(retrieval_diagnostics)
    if diagnostics is not None:
        meta["retrieval_diagnostics"] = diagnostics
        if diagnostics.get("should_generate") is False:
            meta["refused"] = True
        if (diagnostics.get("publication") or {}).get("available") is False:
            meta["confidence"] = None
            meta["confidence_level"] = "unknown"
            meta["degradation_code"] = "publication_unavailable"
    return meta


def _degraded_metadata(*, message_id: str, trace_id: str, history_persisted: bool | None) -> dict:
    """Metadata for the circuit-breaker degraded response path (chat + stream)."""
    return _build_metadata(
        route="degraded",
        prompt_profile="degraded",
        message_id=message_id,
        trace_id=trace_id,
        intent_confidence=None,
        intent_reasoning="",
        source_count=0,
        structured_answer=None,
        history_persisted=history_persisted,
        degradation_code="circuit_breaker_open",
    )


# =============================================================================
# Dependencies
# =============================================================================


async def get_session_memory():
    """Get session memory instance."""
    from core.memory.redis_memory import get_session_memory

    return get_session_memory()


async def get_intent_classifier():
    """Get intent classifier instance."""
    from core.intent.classifier import get_intent_classifier

    return get_intent_classifier()


async def get_rag_graph():
    """Get agent harness instance."""
    from agent.harness import get_agent_harness

    return get_agent_harness()


@router.get("/prompt-status")
async def get_prompt_status():
    """Return current prompt profile and signature for runtime verification."""
    # 与启动日志覆盖相同的热路径提示，便于运行时核对。
    signature = hashlib.sha1(
        (
            GENERATE_SYSTEM_PROMPT
            + INTENT_CLASSIFICATION_PROMPT
            + PER_DOC_GRADE_SYSTEM_PROMPT
            + PER_DOC_GRADE_HUMAN_PROMPT
            + GRADE_SYSTEM_PROMPT
            + GRADE_HUMAN_PROMPT
        ).encode("utf-8")
    ).hexdigest()[:12]
    return {
        "loaded": True,
        "prompt_profile": _profile().prompt_profile_generate,
        "generate_prompt_signature": signature,
        "generate_prompt_preview": GENERATE_SYSTEM_PROMPT[:120],
    }


# =============================================================================
# Endpoints
# =============================================================================


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    http_request: Request,
    session_memory=Depends(get_session_memory),
):
    """
    Send a message and get a response.

    This endpoint:
    1. Classifies user intent
    2. Routes to appropriate handler
    3. Returns response with sources
    """
    start_time = time.perf_counter()

    # Generate or use existing session ID
    session_id = request.session_id or str(uuid.uuid4())
    route = "general_chat"
    prompt_profile = "base"
    force_rag = False
    # trace_id propagated by the tracing middleware; message_id minted here so
    # feedback can later point back at this exact answer.
    trace_id = (
        getattr(getattr(http_request, "state", None), "trace_id", "") or str(uuid.uuid4())[:16]
    )
    message_id = str(uuid.uuid4())
    # Answer trustworthiness, populated by the generate skill (RAG route).
    gen_confidence = None
    gen_refused = False
    answer_validation = None
    retrieval_diagnostics = None
    reasoning_text = ""  # initialised for general_chat / fast branches (RAG fills it)

    log.info(
        "Chat request: session={}... chars={} trace={}",
        session_id[:8],
        len(request.message),
        trace_id,
    )

    try:
        if _is_identity_capability_query(request.message):
            answer = _public_answer_or_502(_profile().identity_response)
            processing_time = (time.perf_counter() - start_time) * 1000
            history_persisted = await _save_exchange(
                session_memory, session_id, request.message, answer
            )
            identity_meta = _build_metadata(
                route="general_chat",
                prompt_profile=_profile().prompt_profile_identity,
                message_id=message_id,
                trace_id=trace_id,
                intent_confidence=1.0,
                intent_reasoning="Identity/capability shortcut",
                source_count=0,
                structured_answer=None,
                history_persisted=history_persisted,
            )
            await _capture(
                http_request,
                request.message,
                answer,
                [],
                "",
                "general_chat",
                _profile().prompt_profile_identity,
                "general_chat",
                identity_meta,
                processing_time,
                trace_id,
                session_id,
            )
            return ChatResponse(
                response=answer,
                session_id=session_id,
                intent="general_chat",
                sources=[],
                processing_time_ms=processing_time,
                metadata=identity_meta,
            )

        # Fast mode: skip intent classification / agent / grading, directly retrieve + generate
        if request.mode == "fast":
            from core.fast_mode import fast_generate_async

            result = await fast_generate_async(request.message)
            answer = _public_answer_or_502(result.answer)
            processing_time = (time.perf_counter() - start_time) * 1000
            fast_sources = [SourceDocument(**s) for s in result.sources]
            history_persisted = await _save_exchange(
                session_memory,
                session_id,
                request.message,
                answer,
                fast_sources if request.include_sources else [],
            )
            fast_meta = _build_metadata(
                route="fast",
                prompt_profile=_profile().prompt_profile_fast,
                message_id=message_id,
                trace_id=trace_id,
                intent_confidence=1.0,
                intent_reasoning="Fast mode (no classification)",
                source_count=result.retrieval_count,
                answer_validation=getattr(result, "answer_validation", None),
                retrieval_diagnostics=getattr(result, "retrieval_diagnostics", None),
                structured_answer=None,
                history_persisted=history_persisted,
            )
            # Fast mode surfaces retrieval/generation timing for the client.
            fast_meta["retrieval_time_ms"] = result.retrieval_time_ms
            fast_meta["generation_time_ms"] = result.generation_time_ms
            await _capture(
                http_request,
                request.message,
                answer,
                fast_sources,
                "",
                "fast",
                _profile().prompt_profile_fast,
                "rag_query",
                fast_meta,
                processing_time,
                trace_id,
                session_id,
            )
            return ChatResponse(
                response=answer,
                session_id=session_id,
                intent="rag_query",
                sources=fast_sources if request.include_sources else [],
                processing_time_ms=processing_time,
                metadata=fast_meta,
            )

        # Step 1: Intent classification
        from core.intent.classifier import get_intent_classifier

        intent_classifier = get_intent_classifier()
        intent_result = await intent_classifier.aclassify(request.message)

        log.info(f"Intent classified: {intent_result.intent.value}")

        # Step 2: Route based on intent + confidence + domain heuristic.
        # Bug2 Layer ②: a low-confidence rag_query falls back to general_chat
        # rather than misrouting ambiguous capability/general questions into
        # retrieval (the original bug: '你能解决什么问题' was tagged rag_query).
        # The domain-query override is a stronger signal and still forces RAG.
        from utils.env_utils import LOW_INTENT_THRESHOLD

        intent_val = intent_result.intent.value
        force_rag = bool(getattr(intent_result, "force_rag", False))
        use_rag = force_rag or (
            intent_val != "general_chat"
            and intent_result.confidence is not None
            and intent_result.confidence >= LOW_INTENT_THRESHOLD
        )
        if not use_rag and _looks_like_domain_query(request.message):
            use_rag = True
            force_rag = True
            log.info("Intent override: forcing RAG route for domain-like query")

        if not use_rag:
            # Direct LLM response without retrieval
            answer, sources, _gen_conf, _gen_refused, reasoning_text = await _run_general_chat(
                request.message, session_id, session_memory
            )
            route = "general_chat"
            prompt_profile = _profile().prompt_profile_general

        else:
            # RAG pipeline with retrieval
            from agent.harness import get_agent_harness

            harness = get_agent_harness()

            # REQ-CR-001: load compressed conversation history for multi-turn RAG
            # (coreference resolution in rewrite + context-aware generation).
            rag_history = await _load_history_for_rag(session_id, session_memory)

            # Bug2 Layer ⑤: inject intent_confidence so GenerateSkill's A/B
            # shunt can distinguish a misrouted general question (low conf) from
            # a genuine KB miss (high conf). The merge_shared_state reducer
            # propagates it to the generate node.
            result = await harness.ainvoke(
                request.message,
                thread_id=session_id,
                shared_state={
                    "intent_confidence": intent_result.confidence,
                    "intent": intent_val,
                    "intent_retrieval_only": getattr(intent_result, "retrieval_only", None),
                    "intent_retrieval_query": getattr(intent_result, "retrieval_query", None),
                },
                history=rag_history,
            )

            # Bug2 Layer ⑤ sentinel takeover: if the generate node shunted a
            # misrouted general question, re-run the general_chat LLM path.
            shared_after = result.get("shared_state") or {}
            if shared_after.get("fallback_general_chat"):
                answer, sources, gen_conf, gen_refused, reasoning_text = await _run_general_chat(
                    request.message, session_id, session_memory
                )
                route = "general_chat"
                prompt_profile = _profile().prompt_profile_general
                rag_meta = _build_metadata(
                    route=route,
                    prompt_profile=prompt_profile,
                    message_id=message_id,
                    trace_id=trace_id,
                    intent_confidence=intent_result.confidence,
                    intent_reasoning=intent_result.reasoning or "",
                    source_count=0,
                    structured_answer=None,
                )
                rag_meta["confidence"] = gen_conf
                rag_meta["refused"] = gen_refused
                processing_time = (time.perf_counter() - start_time) * 1000
                answer = _public_answer_or_502(answer)
                history_persisted = await _save_exchange(
                    session_memory, session_id, request.message, answer
                )
                rag_meta["history_persisted"] = history_persisted
                await _capture(
                    http_request,
                    request.message,
                    answer,
                    [],
                    "",
                    route,
                    prompt_profile,
                    "general_chat",
                    rag_meta,
                    processing_time,
                    trace_id,
                    session_id,
                )
                return ChatResponse(
                    response=answer,
                    session_id=session_id,
                    intent="general_chat",
                    sources=[],
                    processing_time_ms=processing_time,
                    metadata=rag_meta,
                )

            # Extract response and sources
            messages = result.get("messages", [])
            reasoning_text = ""
            gen_confidence = None
            gen_refused = False
            if messages:
                last_message = messages[-1]
                raw = (
                    last_message.content if hasattr(last_message, "content") else str(last_message)
                )
                answer = sanitize_model_text(raw)
                # Extract Qwen3 reasoning from generate node
                if hasattr(last_message, "additional_kwargs"):
                    kwargs = last_message.additional_kwargs
                    if kwargs.get("generation_failed"):
                        answer = ""
                    reasoning_text = kwargs.get("reasoning", "") or ""
                    gen_confidence = kwargs.get("confidence")
                    gen_refused = bool(kwargs.get("refused", False))
            else:
                answer = "抱歉，无法生成回答。"

            generation_evidence = shared_after.get("generation_evidence")
            answer_validation = shared_after.get("answer_validation")
            retrieval_diagnostics = {
                **(shared_after.get("retrieval_diagnostics") or {}),
                **(shared_after.get("generation_coverage") or {}),
            }
            sources = (
                _extract_sources_from_evidence(generation_evidence)
                if isinstance(generation_evidence, list)
                else _extract_sources(messages)
            )
            route = "rag"
            prompt_profile = _profile().prompt_profile_generate

        answer = _public_answer_or_502(answer)

        # Calculate processing time
        processing_time = (time.perf_counter() - start_time) * 1000

        history_persisted = await _save_exchange(
            session_memory,
            session_id,
            request.message,
            answer,
            sources if request.include_sources else [],
        )

        structured_answer = _extract_structured_answer(answer)

        main_meta = _build_metadata(
            route=route,
            prompt_profile=prompt_profile,
            message_id=message_id,
            trace_id=trace_id,
            intent_confidence=intent_result.confidence,
            intent_reasoning=intent_result.reasoning,
            source_count=len(sources),
            structured_answer=structured_answer,
            force_rag=force_rag,
            reasoning=reasoning_text,
            confidence=gen_confidence,
            refused=gen_refused,
            answer_validation=answer_validation,
            retrieval_diagnostics=retrieval_diagnostics,
            history_persisted=history_persisted,
        )
        await _capture(
            http_request,
            request.message,
            answer,
            sources,
            reasoning_text,
            route,
            prompt_profile,
            intent_result.intent.value,
            main_meta,
            processing_time,
            trace_id,
            session_id,
        )
        return ChatResponse(
            response=answer,
            session_id=session_id,
            intent=intent_result.intent.value,
            sources=sources if request.include_sources else [],
            processing_time_ms=processing_time,
            metadata=main_meta,
        )

    except HTTPException:
        raise
    except Exception as e:
        log.error("Chat error: {}", type(e).__name__)

        # Check if circuit breaker is open
        from core.fallback.circuit_breaker import CircuitBreakerError
        from core.fallback.degradation import get_degradation_handler

        if isinstance(e, CircuitBreakerError):
            handler = get_degradation_handler()
            degraded_answer = _safe_degraded_answer(handler, request.message)
            degraded_time = (time.perf_counter() - start_time) * 1000
            history_persisted = await _save_exchange(
                session_memory, session_id, request.message, degraded_answer
            )
            degraded_meta = _degraded_metadata(
                message_id=message_id,
                trace_id=trace_id,
                history_persisted=history_persisted,
            )
            # Degraded responses are always sampled (importance sampling).
            await _capture(
                http_request,
                request.message,
                degraded_answer,
                [],
                "",
                "degraded",
                "degraded",
                "degraded",
                degraded_meta,
                degraded_time,
                trace_id,
                session_id,
            )
            return ChatResponse(
                response=degraded_answer,
                session_id=session_id,
                intent="degraded",
                sources=[],
                processing_time_ms=degraded_time,
                metadata=degraded_meta,
            )

        raise HTTPException(status_code=500, detail="服务暂时不可用，请稍后重试")


@router.get("/history/{session_id}", response_model=ChatHistoryResponse)
async def get_chat_history(
    session_id: str,
    limit: int = Query(20, ge=1, le=200),
    session_memory=Depends(get_session_memory),
):
    """Get chat history for a session."""
    try:
        if hasattr(session_memory, "read_messages"):
            read_result = await session_memory.read_messages(session_id, limit=limit)
            if not getattr(read_result, "available", False):
                raise HTTPException(status_code=503, detail="会话历史暂时不可用，请稍后重试")
            messages = list(getattr(read_result, "messages", []))
            complete = bool(getattr(read_result, "complete", False))
            degraded = bool(getattr(read_result, "degraded", not complete))
            backend = str(getattr(read_result, "backend", "unknown"))
        else:
            messages = await session_memory.get_messages(session_id, limit=limit)
            complete = False
            degraded = True
            backend = "legacy"

        # Messages are stored newest-first via lpush; reverse to chronological order
        messages = list(reversed(messages))

        chat_messages = []
        for msg in messages:
            role = "user" if msg.type == "human" else "assistant"
            ts = (msg.additional_kwargs or {}).get("_timestamp")
            chat_messages.append(
                ChatMessage(
                    role=role,
                    content=msg.content,
                    timestamp=ts,
                    sources=_history_sources(msg.additional_kwargs) if role == "assistant" else [],
                )
            )

        return ChatHistoryResponse(
            session_id=session_id,
            messages=chat_messages,
            total_messages=len(chat_messages),
            complete=complete,
            degraded=degraded,
            backend=backend,
        )

    except HTTPException:
        raise
    except Exception as e:
        log.error("Failed to get chat history: {}", type(e).__name__)
        raise HTTPException(status_code=500, detail="服务暂时不可用，请稍后重试")


@router.delete("/session/{session_id}")
async def clear_session(
    session_id: str,
    session_memory=Depends(get_session_memory),
):
    """Clear a chat session."""
    try:
        if not await session_memory.clear_session(session_id):
            raise HTTPException(status_code=503, detail="会话删除未完成，请稍后重试")
        return {"status": "success", "message": f"Session {session_id} cleared"}
    except HTTPException:
        raise
    except Exception as e:
        log.error("Failed to clear session: {}", type(e).__name__)
        raise HTTPException(status_code=500, detail="服务暂时不可用，请稍后重试")


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    session_memory=Depends(get_session_memory),
):
    """
    Streaming chat endpoint using RAGGraph.

    Returns response as SSE stream with progress events:
    - session: Session info
    - intent: Intent classification result
    - status: Processing status updates
    - node: Current graph node being executed
    - token: Streaming token content
    - done: Completion signal
    - error: Error information
    """
    session_id = request.session_id or str(uuid.uuid4())

    async def generate():
        start_time = time.perf_counter()
        message_id = str(uuid.uuid4())
        trace_id = str(uuid.uuid4())[:16]
        public_emitted = False
        try:
            yield _sse({"type": "session", "session_id": session_id})

            if _is_identity_capability_query(request.message):
                answer = sanitize_model_text(_profile().identity_response)
                if not answer:
                    yield _sse({"type": "error", "message": EMPTY_PUBLIC_MESSAGE})
                    return
                yield _sse(
                    {
                        "type": "intent",
                        "intent": "general_chat",
                        "confidence": 1.0,
                        "route": "general_chat",
                        "force_rag": False,
                    }
                )
                yield _sse({"type": "status", "message": "正在返回平台能力说明..."})
                yield _sse({"type": "token", "content": answer})
                public_emitted = True
                history_persisted = await _save_exchange(
                    session_memory, session_id, request.message, answer
                )
                processing_time_ms = (time.perf_counter() - start_time) * 1000
                identity_meta = _build_metadata(
                    route="general_chat",
                    prompt_profile=_profile().prompt_profile_identity,
                    message_id=message_id,
                    trace_id=trace_id,
                    intent_confidence=1.0,
                    intent_reasoning="Identity/capability shortcut",
                    source_count=0,
                    structured_answer=None,
                    history_persisted=history_persisted,
                )
                await _capture(
                    None,
                    request.message,
                    answer,
                    [],
                    "",
                    "general_chat",
                    _profile().prompt_profile_identity,
                    "general_chat",
                    identity_meta,
                    processing_time_ms,
                    trace_id,
                    session_id,
                )
                yield _sse(
                    {
                        "type": "done",
                        "full_response": answer,
                        "sources": [],
                        "processing_time_ms": processing_time_ms,
                        "metadata": identity_meta,
                    }
                )
                return

            # Fast mode: direct retrieve + stream generate
            if request.mode == "fast":
                from core.fast_mode import fast_generate_stream

                yield _sse(
                    {
                        "type": "intent",
                        "intent": "rag_query",
                        "confidence": 1.0,
                        "route": "fast",
                        "force_rag": False,
                    }
                )
                yield _sse({"type": "status", "message": "正在检索知识库..."})

                parser = IncrementalThinkFilter()
                full_response = ""
                terminal_response = ""
                answer_validation = None
                retrieval_diagnostics = None
                sources_data: list = []
                generation_announced = False
                saw_done = False
                async for event in fast_generate_stream(request.message):
                    event_type = event.get("type")
                    if event_type == "token":
                        public = parser.push(str(event.get("content", "")))
                        if public and not generation_announced:
                            yield _sse({"type": "node", "name": "fast_generate"})
                            yield _sse({"type": "status", "message": "正在生成回答..."})
                            generation_announced = True
                        if public:
                            full_response += public
                            public_emitted = True
                            yield _sse({"type": "token", "content": public})
                    elif event_type == "status":
                        yield _sse({"type": "status", "message": "正在生成并核验回答..."})
                    elif event_type == "error":
                        yield _sse({"type": "error", "message": "服务暂时不可用，请稍后重试"})
                        return
                    elif event_type == "done":
                        saw_done = True
                        terminal_response = sanitize_model_text(str(event.get("full_response", "")))
                        sources_data = event.get("sources", [])
                        answer_validation = event.get("answer_validation")
                        retrieval_diagnostics = event.get("retrieval_diagnostics")

                tail = parser.finish()
                if tail:
                    full_response += tail
                    public_emitted = True
                    yield _sse({"type": "token", "content": tail})
                if not saw_done:
                    yield _sse({"type": "error", "message": "回答在完成前中断，请重试"})
                    return
                if terminal_response:
                    if not full_response:
                        full_response = terminal_response
                        public_emitted = True
                        yield _sse({"type": "token", "content": terminal_response})
                    elif terminal_response.startswith(full_response):
                        suffix = terminal_response[len(full_response) :]
                        if suffix:
                            full_response = terminal_response
                            public_emitted = True
                            yield _sse({"type": "token", "content": suffix})
                    elif terminal_response != full_response:
                        yield _sse({"type": "error", "message": "回答内容不一致，请重试"})
                        return
                if not full_response.strip():
                    yield _sse({"type": "error", "message": EMPTY_PUBLIC_MESSAGE})
                    return

                sources_data = [SourceDocument(**item).model_dump() for item in sources_data]
                history_persisted = await _save_exchange(
                    session_memory,
                    session_id,
                    request.message,
                    full_response,
                    sources_data if request.include_sources else [],
                )

                structured_answer = _extract_structured_answer(full_response)
                processing_time_ms = (time.perf_counter() - start_time) * 1000
                fast_meta = _build_metadata(
                    route="fast",
                    prompt_profile=_profile().prompt_profile_fast,
                    message_id=message_id,
                    trace_id=trace_id,
                    intent_confidence=1.0,
                    intent_reasoning="Fast mode (no classification)",
                    source_count=len(sources_data),
                    answer_validation=answer_validation,
                    retrieval_diagnostics=retrieval_diagnostics,
                    structured_answer=structured_answer,
                    history_persisted=history_persisted,
                )
                await _capture(
                    None,
                    request.message,
                    full_response,
                    sources_data,
                    "",
                    "fast",
                    _profile().prompt_profile_fast,
                    "rag_query",
                    fast_meta,
                    processing_time_ms,
                    trace_id,
                    session_id,
                )
                yield _sse(
                    {
                        "type": "done",
                        "full_response": full_response,
                        "sources": sources_data if request.include_sources else [],
                        "processing_time_ms": processing_time_ms,
                        "metadata": fast_meta,
                    }
                )
                return

            # Step 1: Intent classification
            yield _sse({"type": "status", "message": "正在分析意图..."})

            from core.intent.classifier import get_intent_classifier

            intent_classifier = get_intent_classifier()
            intent_result = await intent_classifier.aclassify(request.message)
            # Bug2 Layer ②: confidence-gated routing (see non-stream comment).
            from utils.env_utils import LOW_INTENT_THRESHOLD

            intent_val = intent_result.intent.value
            force_rag = bool(getattr(intent_result, "force_rag", False))
            use_rag = force_rag or (
                intent_val != "general_chat"
                and intent_result.confidence is not None
                and intent_result.confidence >= LOW_INTENT_THRESHOLD
            )
            if not use_rag and _looks_like_domain_query(request.message):
                use_rag = True
                force_rag = True
                yield _sse({"type": "status", "message": "检测为专业问题，已切换知识库检索模式..."})

            yield _sse(
                {
                    "type": "intent",
                    "intent": intent_result.intent.value,
                    "confidence": intent_result.confidence,
                    "route": "rag" if use_rag else "general_chat",
                    "force_rag": force_rag,
                }
            )

            # Step 2: Route based on intent
            if not use_rag:
                yield _sse({"type": "status", "message": "正在生成回答..."})

                full_response, _, _, _, _ = await _run_general_chat(
                    request.message, session_id, session_memory, streaming=True
                )
                if not full_response.strip():
                    yield _sse({"type": "error", "message": EMPTY_PUBLIC_MESSAGE})
                    return

                public_emitted = True
                yield _sse({"type": "token", "content": full_response})
                history_persisted = await _save_exchange(
                    session_memory, session_id, request.message, full_response
                )

                structured_answer = _extract_structured_answer(full_response)
                processing_time_ms = (time.perf_counter() - start_time) * 1000
                general_meta = _build_metadata(
                    route="general_chat",
                    prompt_profile=_profile().prompt_profile_general,
                    message_id=message_id,
                    trace_id=trace_id,
                    intent_confidence=intent_result.confidence,
                    intent_reasoning=intent_result.reasoning,
                    source_count=0,
                    structured_answer=structured_answer,
                    force_rag=force_rag,
                    history_persisted=history_persisted,
                )
                await _capture(
                    None,
                    request.message,
                    full_response,
                    [],
                    "",
                    "general_chat",
                    _profile().prompt_profile_general,
                    intent_result.intent.value,
                    general_meta,
                    processing_time_ms,
                    trace_id,
                    session_id,
                )
                done_payload = {
                    "type": "done",
                    "full_response": full_response,
                    "sources": [],
                    "processing_time_ms": processing_time_ms,
                    "metadata": general_meta,
                }

            else:
                from agent.harness import get_agent_harness

                harness = get_agent_harness()

                # REQ-CR-001: load compressed history for multi-turn RAG.
                rag_history = await _load_history_for_rag(session_id, session_memory)

                parser = IncrementalThinkFilter()
                full_response = ""
                final_snapshot = ""
                collected_messages = []
                gen_confidence = None
                gen_refused = False
                fallback_general_chat = False
                generation_evidence = []
                answer_validation = None
                retrieval_diagnostics = {}
                generation_announced = False
                generation_failed = False

                async for event in harness.astream(
                    request.message,
                    thread_id=session_id,
                    stream_mode=["updates", "custom"],
                    # Bug2 Layer ⑤: inject intent_confidence for the A/B shunt.
                    shared_state={
                        "intent_confidence": intent_result.confidence,
                        "intent": intent_val,
                        "intent_retrieval_only": getattr(intent_result, "retrieval_only", None),
                        "intent_retrieval_query": getattr(intent_result, "retrieval_query", None),
                    },
                    history=rag_history,
                ):
                    if isinstance(event, tuple) and len(event) == 2 and event[0] == "custom":
                        custom_event = event[1]
                        if custom_event.get("type") == "status":
                            yield _sse({"type": "status", "message": "正在生成并核验回答..."})
                        if custom_event.get("type") == "token":
                            public = parser.push(str(custom_event.get("content", "")))
                            if public and not generation_announced:
                                yield _sse({"type": "node", "name": "generate"})
                                yield _sse({"type": "status", "message": "正在生成回答..."})
                                generation_announced = True
                            if public:
                                full_response += public
                                public_emitted = True
                                yield _sse({"type": "token", "content": public})
                        continue

                    if isinstance(event, tuple) and len(event) == 2:
                        _, event = event

                    # B2: a combined stream_mode can yield a non-dict payload
                    # for some modes; guard so .items() never raises and
                    # aborts the stream mid-generation.
                    if not isinstance(event, dict):
                        continue

                    for node_name, node_output in event.items():
                        if not isinstance(node_output, dict):
                            continue
                        if (node_output.get("shared_state") or {}).get("fallback_general_chat"):
                            fallback_general_chat = True
                        shared_update = node_output.get("shared_state") or {}
                        if "generation_evidence" in shared_update:
                            generation_evidence = shared_update["generation_evidence"]
                        if "answer_validation" in shared_update:
                            answer_validation = shared_update["answer_validation"]
                        for key in ("retrieval_diagnostics", "generation_coverage"):
                            if isinstance(shared_update.get(key), dict):
                                retrieval_diagnostics.update(shared_update[key])
                        if node_name == "agent":
                            messages = node_output.get("messages", [])
                            if messages:
                                msg = messages[-1]
                                if hasattr(msg, "tool_calls") and msg.tool_calls:
                                    yield _sse({"type": "node", "name": "retrieve"})
                                    yield _sse({"type": "status", "message": "正在检索知识库..."})
                                elif hasattr(msg, "content") and msg.content:
                                    final_snapshot = sanitize_model_text(str(msg.content))

                        elif node_name == "retrieve":
                            collected_messages.extend(node_output.get("messages", []))
                            yield _sse({"type": "node", "name": "grade"})
                            yield _sse({"type": "status", "message": "正在评估文档相关性..."})

                        elif node_name == "rewrite":
                            yield _sse({"type": "node", "name": "rewrite"})
                            yield _sse({"type": "status", "message": "正在优化查询..."})
                            yield _sse({"type": "node", "name": "agent"})

                        elif node_name == "generate":
                            yield _sse({"type": "node", "name": "generate"})
                            yield _sse({"type": "status", "message": "正在生成回答..."})
                            messages = node_output.get("messages", [])
                            if messages:
                                gen_msg = messages[-1]
                                final_snapshot = sanitize_model_text(str(gen_msg.content))
                                ak = getattr(gen_msg, "additional_kwargs", {}) or {}
                                if ak.get("generation_failed"):
                                    generation_failed = True
                                    final_snapshot = ""
                                if ak.get("confidence") is not None:
                                    gen_confidence = ak.get("confidence")
                                if ak.get("refused"):
                                    gen_refused = True

                tail = parser.finish()
                if tail:
                    full_response += tail
                    public_emitted = True
                    yield _sse({"type": "token", "content": tail})

                if generation_failed:
                    yield _sse({"type": "error", "message": "回答生成失败，请重试"})
                    return

                if fallback_general_chat:
                    if full_response.strip():
                        yield _sse({"type": "error", "message": "回答路径发生冲突，请重试"})
                        return
                    yield _sse({"type": "status", "message": "正在重新组织回答..."})
                    full_response, _, _, _, _ = await _run_general_chat(
                        request.message, session_id, session_memory, streaming=True
                    )
                    if not full_response.strip():
                        yield _sse({"type": "error", "message": EMPTY_PUBLIC_MESSAGE})
                        return
                    public_emitted = True
                    yield _sse({"type": "token", "content": full_response})
                    history_persisted = await _save_exchange(
                        session_memory, session_id, request.message, full_response
                    )
                    processing_time_ms = (time.perf_counter() - start_time) * 1000
                    rag_meta = _build_metadata(
                        route="general_chat",
                        prompt_profile=_profile().prompt_profile_general,
                        message_id=message_id,
                        trace_id=trace_id,
                        intent_confidence=intent_result.confidence,
                        intent_reasoning=intent_result.reasoning or "",
                        source_count=0,
                        structured_answer=None,
                        force_rag=force_rag,
                        history_persisted=history_persisted,
                    )
                    await _capture(
                        None,
                        request.message,
                        full_response,
                        [],
                        "",
                        "general_chat",
                        _profile().prompt_profile_general,
                        "general_chat",
                        rag_meta,
                        processing_time_ms,
                        trace_id,
                        session_id,
                    )
                    yield _sse(
                        {
                            "type": "done",
                            "full_response": full_response,
                            "sources": [],
                            "processing_time_ms": processing_time_ms,
                            "metadata": rag_meta,
                        }
                    )
                    return

                if final_snapshot:
                    if not full_response:
                        full_response = final_snapshot
                        public_emitted = True
                        yield _sse({"type": "token", "content": final_snapshot})
                    elif final_snapshot.startswith(full_response):
                        suffix = final_snapshot[len(full_response) :]
                        if suffix:
                            full_response = final_snapshot
                            public_emitted = True
                            yield _sse({"type": "token", "content": suffix})
                    elif final_snapshot != full_response:
                        yield _sse({"type": "error", "message": "回答内容不一致，请重试"})
                        return
                if not full_response.strip():
                    yield _sse({"type": "error", "message": EMPTY_PUBLIC_MESSAGE})
                    return

                sources = (
                    _extract_sources_from_evidence(generation_evidence)
                    if isinstance(generation_evidence, list)
                    else _extract_sources(collected_messages)
                )
                history_persisted = await _save_exchange(
                    session_memory,
                    session_id,
                    request.message,
                    full_response,
                    sources if request.include_sources else [],
                )
                structured_answer = _extract_structured_answer(full_response)
                # Capture the streamed RAG inference into the eval flywheel
                # (parity with the non-streaming chat() path). Without this,
                # negative feedback on a streamed answer has no inference to
                # re-judge. Best-effort: never blocks the stream.
                processing_time_ms = (time.perf_counter() - start_time) * 1000
                rag_meta = _build_metadata(
                    route="rag",
                    prompt_profile=_profile().prompt_profile_generate,
                    message_id=message_id,
                    trace_id=trace_id,
                    intent_confidence=intent_result.confidence,
                    intent_reasoning=intent_result.reasoning,
                    source_count=len(sources),
                    structured_answer=structured_answer,
                    force_rag=force_rag,
                    confidence=gen_confidence,
                    refused=gen_refused,
                    answer_validation=answer_validation,
                    retrieval_diagnostics=retrieval_diagnostics,
                    history_persisted=history_persisted,
                )
                await _capture(
                    None,
                    request.message,
                    full_response,
                    [s.model_dump() for s in sources],
                    "",
                    "rag",
                    _profile().prompt_profile_generate,
                    "rag_query",
                    rag_meta,
                    processing_time_ms,
                    trace_id,
                    session_id,
                )
                done_payload = {
                    "type": "done",
                    "full_response": full_response,
                    "sources": (
                        [s.model_dump() for s in sources] if request.include_sources else []
                    ),
                    "processing_time_ms": processing_time_ms,
                    "metadata": rag_meta,
                }

            # Send completion signal
            yield _sse(done_payload)

        except Exception as e:
            from core.fallback.circuit_breaker import CircuitBreakerError

            if isinstance(e, CircuitBreakerError) and not public_emitted:
                from core.fallback.degradation import get_degradation_handler

                answer = _safe_degraded_answer(get_degradation_handler(), request.message)
                history_persisted = await _save_exchange(
                    session_memory, session_id, request.message, answer
                )
                processing_time_ms = (time.perf_counter() - start_time) * 1000
                degraded_meta = _degraded_metadata(
                    message_id=message_id,
                    trace_id=trace_id,
                    history_persisted=history_persisted,
                )
                await _capture(
                    None,
                    request.message,
                    answer,
                    [],
                    "",
                    "degraded",
                    "degraded",
                    "degraded",
                    degraded_meta,
                    processing_time_ms,
                    trace_id,
                    session_id,
                )
                yield _sse({"type": "token", "content": answer})
                yield _sse(
                    {
                        "type": "done",
                        "full_response": answer,
                        "sources": [],
                        "processing_time_ms": processing_time_ms,
                        "metadata": degraded_meta,
                    }
                )
                return
            log.error("Stream error: {} trace={}", type(e).__name__, trace_id)
            yield _sse({"type": "error", "message": "服务暂时不可用，请稍后重试"})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
