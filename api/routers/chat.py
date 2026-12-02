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
from contextlib import aclosing, nullcontext
from dataclasses import dataclass, field

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from pydantic import BaseModel, Field

from api.schemas.chat import ChatRequest, ChatResponse, SourceDocument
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


def _matches_profile(message, keywords, patterns):
    text = (message or "").lower()
    if not text:
        return False
    if any(keyword.lower() in text for keyword in keywords):
        return True
    for pattern in patterns:
        try:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        except re.error:
            continue
    return False


def _looks_like_domain_query(message: str) -> bool:
    profile = _profile()
    return _matches_profile(
        message, profile.domain_keywords or profile.rag_keywords, profile.query_patterns
    )


def _is_identity_capability_query(message: str) -> bool:
    profile = _profile()
    return _matches_profile(
        (message or "").strip(), profile.capability_keywords, profile.capability_patterns
    )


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


def _current_assistant_text(answer: str, question: str) -> str:
    """Stop at a complete model-generated user turn in ordinary chat prose."""
    if "<|im_start|>" in question or "<|endoftext|>" in question:
        return answer
    for boundary in re.finditer(r"<\|endoftext\|><\|im_start\|>user\r?\n", answer):
        prefix = answer[: boundary.start()]
        if prefix.count("```") % 2 == 0 and prefix.rsplit("\n", 1)[-1].count("`") % 2 == 0:
            return prefix.rstrip()
    return answer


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
    history_msgs = [
        SystemMessage(content=GENERAL_CHAT_SYSTEM_PROMPT),
        *history,
        HumanMessage(content=message),
    ]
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
        answer = _current_assistant_text(answer, message)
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
    source_count: int,
    structured_answer,
    force_rag: bool = False,
    confidence=None,
    confidence_level: str | None = None,
    refused: bool = False,
    history_persisted: bool | None = None,
    degradation_code: str | None = None,
    answer_validation: dict | None = None,
    retrieval_diagnostics: dict | None = None,
) -> dict:
    """Build the public answer metadata for a checked turn."""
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


def prompt_status():
    """Return the active prompt signature and its public preview."""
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


@router.get("/prompt-status")
async def get_prompt_status():
    """Return current prompt profile and signature for runtime verification."""
    return prompt_status()


# =============================================================================
# Endpoints
# =============================================================================


@dataclass
class _Reply:
    route: str
    profile: str
    intent: str
    intent_confidence: float | None
    body: str = ""
    sources: list[SourceDocument] = field(default_factory=list)
    fields: dict = field(default_factory=dict)
    timing: dict = field(default_factory=dict)
    source_count: int | None = None
    sections: bool = True
    shunted: bool = False
    generation_failed: bool = False

    def graph_message(self, message):
        self.body = sanitize_model_text(
            message.content if hasattr(message, "content") else str(message)
        )
        flags = getattr(message, "additional_kwargs", {}) or {}
        if flags.get("generation_failed"):
            self.generation_failed = True
            self.body = ""
        if flags.get("confidence") is not None:
            self.fields["confidence"] = flags["confidence"]
        if flags.get("refused"):
            self.fields["refused"] = True

    def evidence(self, shared, messages):
        self.shunted = bool(shared.get("fallback_general_chat"))
        if self.shunted:
            return
        evidence = shared.get("generation_evidence")
        self.sources = (
            _extract_sources_from_evidence(evidence)
            if isinstance(evidence, list)
            else _extract_sources(messages)
        )
        self.fields.update(
            answer_validation=shared.get("answer_validation"),
            retrieval_diagnostics={
                **(shared.get("retrieval_diagnostics") or {}),
                **(shared.get("generation_coverage") or {}),
            },
        )


class _StreamAnswerError(Exception):
    """A terminal answer error with a public SSE message."""


def _stream_reader(events):
    return aclosing(events) if callable(getattr(events, "aclose", None)) else nullcontext(events)


def _status(message):
    return {"type": "status", "message": message}


def _node(name, message):
    return ({"type": "node", "name": name}, _status(message))


def _intent_event(reply):
    return {
        "type": "intent",
        "intent": reply.intent,
        "confidence": reply.intent_confidence,
        "route": reply.route,
        "force_rag": reply.fields.get("force_rag", False),
    }


@dataclass
class _ChatTurn:
    request: ChatRequest
    session_memory: object
    streaming: bool = False
    trace_id: str = ""
    started: float = field(default_factory=time.perf_counter)
    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    rag_history: list | None = None
    routed_on_evidence: bool = False
    public_text: str = ""

    def __post_init__(self):
        self.session_id = self.request.session_id or str(uuid.uuid4())
        self.trace_id = self.trace_id or str(uuid.uuid4())[:16]

    async def history(self):
        if self.rag_history is None:
            self.rag_history = await _load_history_for_rag(self.session_id, self.session_memory)
        return self.rag_history

    async def route(self):
        from core.intent.classifier import get_intent_classifier
        from core.retrieval.query_transform import (
            personal_followup_candidate,
            personal_followup_text,
        )
        from utils.env_utils import LOW_INTENT_THRESHOLD

        question = self.request.message
        if self.request.session_id and personal_followup_candidate(question):
            question = personal_followup_text(question, await self.history())
        intent = await get_intent_classifier().aclassify(question)
        forced = bool(getattr(intent, "force_rag", False))
        use_rag = forced or (
            intent.intent.value != "general_chat"
            and intent.confidence is not None
            and intent.confidence >= LOW_INTENT_THRESHOLD
        )
        override = not use_rag and _looks_like_domain_query(self.request.message)
        if not use_rag and not override and question != self.request.message:
            from core.retrieval.query_transform import personal_followup_evidence

            self.routed_on_evidence = await personal_followup_evidence(
                self.request.message, self.rag_history or []
            )
            override = self.routed_on_evidence
        return intent, use_rag or override, forced or override, override

    def graph_state(self, intent):
        return {
            "intent_confidence": None if self.routed_on_evidence else intent.confidence,
            "intent": intent.intent.value,
            "intent_retrieval_only": getattr(intent, "retrieval_only", None),
            "intent_retrieval_query": getattr(intent, "retrieval_query", None),
        }

    async def save(self, answer, visible_sources):
        try:
            result = await self.session_memory.save_exchange(
                self.session_id,
                HumanMessage(content=self.request.message),
                AIMessage(content=answer, additional_kwargs={"sources": visible_sources}),
            )
            persisted = getattr(result, "persisted", None)
            return persisted if isinstance(persisted, bool) else None
        except Exception as exc:
            log.warning("Session exchange save failed: {}", type(exc).__name__)
            return None

    async def finish(self, reply, early_cost=None):
        """Commit one checked body and one set of citations to the public and sampled outputs."""
        elapsed = (time.perf_counter() - self.started) * 1000
        sources = [source.model_dump() for source in reply.sources]
        visible = sources if self.request.include_sources else []
        persisted = await self.save(reply.body, visible)
        if self.streaming:
            elapsed = (time.perf_counter() - self.started) * 1000
        metadata = _build_metadata(
            route=reply.route,
            prompt_profile=reply.profile,
            intent_confidence=reply.intent_confidence,
            message_id=self.message_id,
            trace_id=self.trace_id,
            source_count=len(sources) if reply.source_count is None else reply.source_count,
            structured_answer=_extract_structured_answer(reply.body) if reply.sections else None,
            history_persisted=persisted,
            **reply.fields,
        )
        if early_cost is not None:
            metadata["request_cost"] = early_cost
        metadata.update(reply.timing)
        try:
            from agent.eval.capture import maybe_capture_inference

            await asyncio.to_thread(
                maybe_capture_inference,
                request_message=self.request.message,
                answer=reply.body,
                sources=sources,
                reasoning="",
                route=reply.route,
                prompt_profile=reply.profile,
                intent=reply.intent,
                metadata=metadata,
                latency_ms=elapsed,
                trace_id=self.trace_id,
                session_id=self.session_id,
            )
        except Exception as exc:
            log.debug("inference capture skipped: {}", type(exc).__name__)
        if self.streaming:
            return {
                "type": "done",
                "full_response": reply.body,
                "sources": visible,
                "processing_time_ms": elapsed,
                "metadata": metadata,
            }
        return ChatResponse(
            response=reply.body,
            session_id=self.session_id,
            intent=reply.intent,
            sources=reply.sources if self.request.include_sources else [],
            processing_time_ms=elapsed,
            metadata=metadata,
        )

    def tokens(self, content, node=None):
        if content:
            if node and not self.public_text:
                yield from _node(node, "正在生成回答...")
            self.public_text += content
            yield {"type": "token", "content": content}

    def progress(self, event, parser, node):
        kind = event.get("type")
        if kind == "token":
            yield from self.tokens(parser.push(str(event.get("content", ""))), node)
        elif kind == "status":
            yield _status("正在生成并核验回答...")
        elif kind == "error" and node == "fast_generate":
            raise _StreamAnswerError("服务暂时不可用，请稍后重试")

    def complete(self, reply, parser, error=None):
        yield from self.tokens(parser.finish())
        if error:
            raise _StreamAnswerError(error)
        if reply.shunted:
            if self.public_text.strip():
                raise _StreamAnswerError("回答路径发生冲突，请重试")
            return
        if reply.body:
            if not reply.body.startswith(self.public_text):
                raise _StreamAnswerError("回答内容不一致，请重试")
            yield from self.tokens(reply.body[len(self.public_text) :])
        if not self.public_text.strip():
            raise _StreamAnswerError(EMPTY_PUBLIC_MESSAGE)
        reply.body = self.public_text

    async def fast(self, reply):
        from core.fast_mode import fast_generate_async, fast_generate_stream

        if self.streaming:
            parser = IncrementalThinkFilter()
            done = None
            async with _stream_reader(fast_generate_stream(self.request.message)) as stream:
                async for event in stream:
                    if event.get("type") == "done":
                        done = event
                    else:
                        for frame in self.progress(event, parser, "fast_generate"):
                            yield frame
            done = {} if done is None else done
            reply.body = sanitize_model_text(str(done.get("full_response", "")))
            for frame in self.complete(reply, parser, None if done else "回答在完成前中断，请重试"):
                yield frame
            items = done.get("sources", [])
            reply.fields.update(
                answer_validation=done.get("answer_validation"),
                retrieval_diagnostics=done.get("retrieval_diagnostics"),
            )
        else:
            result = await fast_generate_async(self.request.message)
            reply.body = _public_answer_or_502(result.answer)
            reply.sections = False
            reply.source_count = result.retrieval_count
            reply.timing.update(
                retrieval_time_ms=result.retrieval_time_ms,
                generation_time_ms=result.generation_time_ms,
            )
            reply.fields.update(
                answer_validation=getattr(result, "answer_validation", None),
                retrieval_diagnostics=getattr(result, "retrieval_diagnostics", None),
            )
            items = result.sources
        reply.sources = [SourceDocument(**item) for item in items]

    async def graph(self, reply, intent):
        from agent.harness import get_agent_harness

        harness = get_agent_harness()
        args = dict(
            thread_id=self.session_id,
            shared_state=self.graph_state(intent),
            history=await self.history(),
        )
        if not self.streaming:
            result = await harness.ainvoke(self.request.message, **args)
            messages = result.get("messages", [])
            reply.evidence(result.get("shared_state") or {}, messages)
            if not reply.shunted:
                if messages:
                    reply.graph_message(messages[-1])
                else:
                    reply.body = "抱歉，无法生成回答。"
            return

        parser = IncrementalThinkFilter()
        shared = {"generation_evidence": [], "retrieval_diagnostics": {}}
        retrieved = []
        events = harness.astream(self.request.message, stream_mode=["updates", "custom"], **args)
        async with _stream_reader(events) as stream:
            async for event in stream:
                if isinstance(event, tuple) and len(event) == 2:
                    kind, event = event
                    if kind == "custom":
                        for frame in self.progress(event, parser, "generate"):
                            yield frame
                        continue
                if not isinstance(event, dict):
                    continue
                for name, output in event.items():
                    if not isinstance(output, dict):
                        continue
                    update = output.get("shared_state") or {}
                    for key in ("generation_evidence", "answer_validation"):
                        if key in update:
                            shared[key] = update[key]
                    if update.get("fallback_general_chat"):
                        shared["fallback_general_chat"] = True
                    for key in ("retrieval_diagnostics", "generation_coverage"):
                        if isinstance(update.get(key), dict):
                            shared["retrieval_diagnostics"].update(update[key])
                    messages = output.get("messages", [])
                    if name == "agent" and messages:
                        last = messages[-1]
                        if getattr(last, "tool_calls", None):
                            for frame in _node("retrieve", "正在检索知识库..."):
                                yield frame
                        elif getattr(last, "content", None):
                            reply.body = sanitize_model_text(str(last.content))
                    elif name == "retrieve":
                        retrieved.extend(messages)
                        for frame in _node("grade", "正在评估文档相关性..."):
                            yield frame
                    elif name == "rewrite":
                        for frame in _node("rewrite", "正在优化查询..."):
                            yield frame
                        yield {"type": "node", "name": "agent"}
                    elif name == "generate":
                        for frame in _node("generate", "正在生成回答..."):
                            yield frame
                        if messages:
                            reply.graph_message(messages[-1])
        reply.shunted = bool(shared.get("fallback_general_chat"))
        for frame in self.complete(
            reply, parser, "回答生成失败，请重试" if reply.generation_failed else None
        ):
            yield frame
        reply.evidence(shared, retrieved)

    async def exchange(self):
        from core.fallback.circuit_breaker import CircuitBreakerError

        question = self.request.message
        early_cost = None
        try:
            if self.streaming:
                yield {"type": "session", "session_id": self.session_id}
            profile = _profile()
            if _is_identity_capability_query(question):
                reply = _Reply(
                    "general_chat",
                    profile.prompt_profile_identity,
                    "general_chat",
                    1.0,
                    sanitize_model_text(profile.identity_response),
                    sections=False,
                )
                if self.streaming:
                    if not reply.body:
                        raise _StreamAnswerError(EMPTY_PUBLIC_MESSAGE)
                    yield _intent_event(reply)
                    yield _status("正在返回平台能力说明...")
            elif self.request.mode == "fast":
                reply = _Reply("fast", profile.prompt_profile_fast, "rag_query", 1.0)
                if self.streaming:
                    yield _intent_event(reply)
                    yield _status("正在检索知识库...")
                async with aclosing(self.fast(reply)) as events:
                    async for frame in events:
                        yield frame
            else:
                if self.streaming:
                    yield _status("正在分析意图...")
                intent, use_rag, force_rag, override = await self.route()
                label = intent.intent.value
                reply = _Reply(
                    "rag" if use_rag else "general_chat",
                    profile.prompt_profile_generate,
                    label,
                    intent.confidence,
                    fields={"force_rag": force_rag},
                )
                if self.streaming:
                    if override:
                        yield _status("检测为专业问题，已切换知识库检索模式...")
                    yield _intent_event(reply)
                if use_rag:
                    if self.streaming:
                        reply.intent = "rag_query"
                    async with aclosing(self.graph(reply, intent)) as events:
                        async for frame in events:
                            yield frame
                if not use_rag or reply.shunted:
                    if self.streaming:
                        yield _status("正在重新组织回答..." if use_rag else "正在生成回答...")
                    reply = _Reply(
                        route="general_chat",
                        profile=profile.prompt_profile_general,
                        intent="general_chat" if use_rag else label,
                        intent_confidence=intent.confidence,
                        sections=not use_rag,
                        fields={"force_rag": force_rag if self.streaming or not use_rag else False},
                    )
                    reply.body, *_ = await _run_general_chat(
                        question, self.session_id, self.session_memory, streaming=self.streaming
                    )
                    if use_rag and not self.streaming:
                        early_cost = work.snapshot("pre_publish")
            if self.streaming:
                if reply.route == "general_chat":
                    if not reply.body.strip():
                        raise _StreamAnswerError(EMPTY_PUBLIC_MESSAGE)
                    for frame in self.tokens(reply.body):
                        yield frame
            elif reply.route != "fast":
                reply.body = _public_answer_or_502(reply.body)
            yield await self.finish(reply, early_cost)
        except _StreamAnswerError as exc:
            yield {"type": "error", "message": str(exc)}
        except CircuitBreakerError:
            if self.public_text:
                yield {"type": "error", "message": "服务暂时不可用，请稍后重试"}
                return
            from core.fallback.degradation import get_degradation_handler

            reply = _Reply(
                "degraded",
                "degraded",
                "degraded",
                None,
                _safe_degraded_answer(get_degradation_handler(), question),
                sections=False,
                fields={"degradation_code": "circuit_breaker_open"},
            )
            done = await self.finish(reply)
            if self.streaming:
                yield {"type": "token", "content": reply.body}
            yield done
        except Exception as exc:
            log.error("Chat error: {} trace={}", type(exc).__name__, self.trace_id)
            if self.streaming:
                yield {"type": "error", "message": "服务暂时不可用，请稍后重试"}
            elif isinstance(exc, HTTPException):
                raise
            else:
                raise HTTPException(status_code=500, detail="服务暂时不可用，请稍后重试") from None


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest, http_request: Request, session_memory=Depends(get_session_memory)
):
    """
    Send a message and get a response.

    This endpoint:
    1. Classifies user intent
    2. Routes to appropriate handler
    3. Returns response with sources
    """
    turn = _ChatTurn(request, session_memory, trace_id=getattr(http_request.state, "trace_id", ""))
    async with aclosing(turn.exchange()) as events:
        return await anext(events)


@router.post("/stream")
async def chat_stream(request: ChatRequest, session_memory=Depends(get_session_memory)):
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

    async def generate():
        turn = _ChatTurn(request, session_memory, streaming=True)
        async with aclosing(turn.exchange()) as events:
            async for frame in events:
                yield _sse(frame)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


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
