"""
Generate Skill

Produces a candidate answer from evidence and the user's question.
The harness applies mandatory output validation before publication.

Preserves Qwen3 thinking mode:
- Captures the `reasoning` field from OpenAI SDK responses
- Strips <think...> tags defensively
- Falls back to LangChain if direct OpenAI call fails
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from agent.context.state import get_last_human_message
from agent.skills.base import BaseSkill, SkillContext, SkillResult, SkillStatus, budget_failure
from agent.skills.generate.prompts import (
    GENERATE_HUMAN_PROMPT,
    GENERATE_SYSTEM_PROMPT,
)
from core import request_budget as work
from core.prompts.domain_profile import get_active_profile
from core.rag_architecture import enabled as rag_enabled
from core.rag_architecture import model_identity
from utils.log_utils import log
from utils.think_tag_utils import IncrementalThinkFilter, strip_think_tags

__all__ = ["GenerateSkill", "GenerateSkillConfig"]


@dataclass
class GenerateSkillConfig:
    """Configuration for GenerateSkill."""

    max_retries: int = 2
    retry_delay: float = 1.0
    max_context_length: int = 2500
    system_prompt: str = GENERATE_SYSTEM_PROMPT
    human_prompt: str = GENERATE_HUMAN_PROMPT
    # 最大重排概率低于阈值时，结合意图选择拒答或通用回答；信号不可用时不据此分流。
    min_relevance_threshold: float = 0.3
    # Token-budget context packing. When > 0, the context is truncated by
    # estimated TOKEN count (not raw characters), avoiding mid-token cuts and
    # model-window overflow. Set to 0 to keep the legacy char-based truncation.
    max_context_tokens: int = 2048
    # Generation output budget. Qwen3 thinking shares this between reasoning
    # and content; 6144 leaves ~2000 for reasoning and ~4000 for the six-section
    # answer (was 4096 shared, truncating answers mid-【排查步骤】).
    max_generation_tokens: int = 6144
    # Composite confidence weights (retrieval / grounding / intent).
    confidence_w_retrieval: float = 0.4
    confidence_w_grounding: float = 0.4
    confidence_w_intent: float = 0.2


# Refusal message when retrieval yields no sufficiently-relevant evidence.
# Sourced from the active domain profile so it matches the configured domain
# (a domain like aviation refers to maintenance manuals/fault codes; general is
# domain-neutral).
def _refusal_message() -> str:
    return get_active_profile().refusal_message


REFUSAL_MESSAGE = _refusal_message()


def _cleared_generation_state(*, fallback_general_chat: bool = False) -> dict[str, Any]:
    return {
        "generation_evidence": [],
        "generation_coverage": None,
        "relevance_scores": [],
        "retrieved_contexts": [],
        "sources": [],
        "grounding_faithfulness": None,
        "grounding_assessment": None,
        "fallback_general_chat": fallback_general_chat,
    }


def _partial_answer(content: str, *, refused: bool, **metadata) -> SkillResult:
    flags = {"confidence": 0.0, "refused": refused}
    return SkillResult(
        status=SkillStatus.PARTIAL,
        messages=[AIMessage(content=content, additional_kwargs=flags)],
        state_updates={"shared_state": _cleared_generation_state()},
        metadata={**flags, **metadata},
    )


_GENERATION_FIELDS = frozenset(_cleared_generation_state())


def _generation_updates(state):
    return {
        "shared_state": {key: value for key, value in state.items() if key in _GENERATION_FIELDS}
    }


class GenerateSkill(BaseSkill):
    """
    Skill that generates the final answer.

    1. Extracts the question from messages
    2. Packs structured retrieval/tool evidence within the context budget,
       with a message-based compatibility path
    3. Generates an answer using the LLM
    4. Captures Qwen3 reasoning via direct OpenAI SDK call
    5. Returns the answer as an AIMessage
    """

    name = "generate"
    description = "Generate the final answer based on retrieved documents"

    def __init__(
        self,
        config: GenerateSkillConfig | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._skill_config = config or GenerateSkillConfig()
        self._chain = None

    @property
    def chain(self):
        """Get the generation chain (lazy, cached)."""
        if self._chain is None:
            self._chain = self._build_generation_chain()
        return self._chain

    def _generation_prompt(self):
        """Select shared rules only for the qualified local generation entry."""
        config = self._skill_config
        legacy = ChatPromptTemplate.from_messages(
            [("system", config.system_prompt), ("human", config.human_prompt)]
        )
        try:
            from core.prompts.domain_profile import general_prompts
            from core.prompts.evidence_answer import build_evidence_answer_prompt
            from models.inference_engine import local_inference_engine

            identity = model_identity(self.llm)
            if local_inference_engine(identity.get("endpoint")) is None or not rag_enabled(
                "DEEP_EVIDENCE_LED_GENERATION_ENABLED", **identity
            ):
                return legacy, False
            profile = get_active_profile()
            enabled = {
                "fast_citation_rules": True,
                "fast_query_reread": True,
                "fast_evidence_led_rules": True,
                "fast_evidence_comparison_rules": True,
                "fast_answer_contract": False,
            }
            defaults = general_prompts()
            keys = ["generate_system", "generate_human", *(k for k, v in enabled.items() if v)]
            if (
                profile.name != "general"
                or profile.section_template
                or any(profile.prompts.get(k) != defaults[k] for k in keys)
                or config.system_prompt != profile.prompts["generate_system"]
                or config.human_prompt != profile.prompts["generate_human"]
            ):
                return legacy, False
            return build_evidence_answer_prompt(
                enabled=enabled,
                compact=False,
                numeric=False,
                fallback=legacy,
                **identity,
            )
        except Exception as exc:
            log.warning("Shared generation prompt unavailable: {}", type(exc).__name__)
            return legacy, False

    def _build_generation_chain(self, *, no_think=None):
        """Build a request-local fallback without changing the cached policy."""
        prompt, shared = self._generation_prompt()
        llm = self.llm
        if shared and no_think is not False:
            from models.llm_models import bind_task_policy

            llm = bind_task_policy(llm, "generate", source=llm, no_think=True)
        return prompt | llm | StrOutputParser()

    def _comparison_answer(self, context, question, prepared, *, sync=False):
        """Reuse a complete plan while retaining the ordinary deep check pipeline."""
        identity = model_identity(self._llm)
        if not rag_enabled("DEEP_COMPARISON_PLAN_ENABLED", **identity):
            return None
        try:
            from core.retrieval.comparison_plan import (
                build_comparison_plan,
                comparison_profile_supported,
                render_comparison_plan,
            )

            if sync and identity and not identity["model"]:
                from models.inference_engine import local_inference_engine
                from utils.env_utils import OPENAI_BASE_URL

                # 匿名同步客户端无法证明使用独立 SDK；旧显式配置须与实际引擎一致。
                engine = local_inference_engine(identity["endpoint"])
                if engine is None or engine != local_inference_engine(OPENAI_BASE_URL):
                    return None
            original = context.shared_state.get("retrieval_evidence", [])
            kept = prepared.get("evidence", [])
            if (
                not comparison_profile_supported(get_active_profile())
                or not self._generation_prompt()[1]
                or prepared.get("truncated")
                or prepared.get("degraded")
                or self._inject_history("", context)
                or context.shared_state.get("tool_evidence")
                or len(original) != len(kept)
                or any(a["content"] != b["content"] for a, b in zip(original, kept))
            ):
                return None
            work.check_active()
            plan = build_comparison_plan(question, kept)
            return render_comparison_plan(plan) if plan is not None else None
        except work.BudgetExceeded:
            raise
        except Exception as exc:
            log.warning("Deep comparison delivery unavailable: {}", type(exc).__name__)
            return None

    def _prepare_generation(self, context: SkillContext, *, streaming: bool):
        messages = context.messages
        shared_state = getattr(context, "shared_state", {}) or {}
        shared_state.update(_cleared_generation_state())
        if not streaming:
            log.info("GenerateSkill: generating final answer")

        question = self._extract_question(messages)
        terminal = self._workflow_terminal_result(context)
        if terminal is not None:
            return terminal
        prepared = self._prepare_retrieval_evidence(context, question)
        terminal = self._workflow_terminal_result(context)
        if terminal is not None:
            return terminal
        ctx = prepared["context"]

        shunt = self._should_fallback_or_refuse(context)
        if shunt == "fallback_general_chat":
            log.info(
                "GenerateSkill (async): shunting to general_chat (misrouted)"
                if streaming
                else "GenerateSkill: shunting to general_chat (misrouted general question)"
            )
            return SkillResult(
                status=SkillStatus.SUCCESS,
                messages=[AIMessage(content="")],
                state_updates={
                    "shared_state": _cleared_generation_state(fallback_general_chat=True)
                },
            )
        if shunt == "refuse":
            log.info(
                "GenerateSkill (async): refusing — high-confidence but KB missing"
                if streaming
                else "GenerateSkill: refusing — high-confidence query but KB missing"
            )
            return _partial_answer(REFUSAL_MESSAGE, refused=True)
        if not ctx or not ctx.strip():
            message = (
                "已找到相关资料，但超出本次上下文预算，请缩小问题范围后重试。"
                if prepared.get("truncated")
                else get_active_profile().empty_context_message
            )
            return _partial_answer(message, refused=False)
        if self._should_refuse_prepared(prepared, messages):
            log.info(
                "GenerateSkill (async): refusing — relevance below threshold"
                if streaming
                else "GenerateSkill: refusing — retrieval relevance below threshold"
            )
            return _partial_answer(
                REFUSAL_MESSAGE,
                refused=True,
                relevance_scores=self._extract_relevance_scores(messages),
            )

        from core.prompts.evidence_answer import correction_prompt_options

        prepared["prompt_options"] = correction_prompt_options(
            record.get("metadata") or {} for record in prepared["evidence"]
        )
        shared_state["relevance_scores"] = prepared["scores"]
        shared_state["fallback_general_chat"] = False
        grounding_contexts = self._grounding_contexts(prepared)
        grounding_sources = prepared["sources"]
        shared_state["generation_evidence"] = prepared["evidence"]
        shared_state["retrieved_contexts"] = grounding_contexts
        shared_state["sources"] = grounding_sources
        return question, prepared, shared_state

    def execute(self, context: SkillContext) -> SkillResult:
        """Execute the generate skill synchronously."""
        start = time.perf_counter()
        inputs = self._prepare_generation(context, streaming=False)
        if isinstance(inputs, SkillResult):
            return inputs
        question, prepared, shared_state = inputs
        ctx = prepared["context"]
        grounding_contexts = shared_state["retrieved_contexts"]

        # Generate with retry
        for attempt in range(self._skill_config.max_retries + 1):
            try:
                planned = self._comparison_answer(context, question, prepared, sync=True)
                answer, reasoning = (
                    (planned, "")
                    if planned is not None
                    else self._invoke_with_reasoning(question, ctx, **prepared["prompt_options"])
                )
                answer = strip_think_tags(answer)
                from core.retrieval.corrections import add_conflict_notice

                answer = add_conflict_notice(answer, prepared["evidence"])

                # Grounding faithfulness (best-effort; None when judge down).
                faith = self._grounding_faithfulness(answer, grounding_contexts, shared_state)
                return self._generation_result(answer, reasoning, shared_state, faith, start)

            except work.BudgetExceeded:
                return budget_failure()
            except Exception as exc:
                log.warning("Generate attempt {} failed: {}", attempt + 1, type(exc).__name__)
                if attempt < self._skill_config.max_retries:
                    time.sleep(self._skill_config.retry_delay * (attempt + 1))
                else:
                    return SkillResult(
                        status=SkillStatus.FAILURE,
                        skill_name=self.name,
                        error="generation_failed",
                        messages=[AIMessage(content="抱歉，生成回答时遇到问题，请稍后重试。")],
                        state_updates={"shared_state": _cleared_generation_state()},
                    )

        return SkillResult(
            status=SkillStatus.FAILURE,
            messages=[AIMessage(content="生成回答失败。")],
            state_updates={"shared_state": _cleared_generation_state()},
        )

    def _generation_result(self, answer, reasoning, shared_state, faith, start, *, streamed=False):
        """Publish the checked answer with the same confidence and evidence on both transports."""
        shared_state["grounding_faithfulness"] = faith
        confidence, degraded = self._compute_confidence(shared_state, faith)
        extra = {"confidence": confidence}
        if reasoning:
            extra["reasoning"] = reasoning
            try:
                from agent.skills.generate.self_reflection import reflect_on_reasoning

                reflection = reflect_on_reasoning(answer, reasoning, faith)
                if not reflection.confident and reflection.caveat:
                    answer += reflection.caveat
            except Exception as exc:
                log.debug("self-reflection skipped: {}", type(exc).__name__)
        elapsed = (time.perf_counter() - start) * 1000
        log.info(
            "GenerateSkill: {} chars, {:.0f}ms, confidence={:.2f}", len(answer), elapsed, confidence
        )
        metadata = {
            "answer_length": len(answer),
            "has_reasoning": bool(reasoning),
            "elapsed_ms": elapsed,
            "confidence": confidence,
            "confidence_degraded": degraded,
            "grounding_faithfulness": faith,
            "refused": False,
        }
        if streamed:
            metadata["streamed"] = True
        work.check_active()
        return SkillResult(
            status=SkillStatus.SUCCESS,
            messages=[AIMessage(content=answer, additional_kwargs=extra)],
            state_updates=_generation_updates(shared_state),
            metadata=metadata,
        )

    @staticmethod
    def _effective_grounding(result, shared_state: dict | None) -> float | None:
        from core.retrieval.scoring import probability

        raw = probability(result.faithfulness)
        degraded = bool(result.degraded or getattr(result, "unknown", 0))
        if shared_state is not None:
            shared_state["grounding_assessment"] = {
                "raw_score": raw,
                "total": result.total,
                "judged": getattr(result, "judged", result.total if raw is not None else 0),
                "unknown": getattr(result, "unknown", 0),
                "coverage": getattr(result, "coverage", None),
                "degraded": degraded,
            }
        return None if degraded else raw

    @staticmethod
    def _grounding_contexts(prepared: dict[str, Any]) -> list[str]:
        """Use retained evidence identities without adding conversation history."""
        if not rag_enabled("GROUNDING_SOURCE_CONTEXT_ENABLED") or not prepared.get("evidence"):
            return prepared["contexts"]
        try:
            from core.retrieval.evidence import render_untrusted_evidence

            return [render_untrusted_evidence(prepared["evidence"])]
        except Exception as exc:
            log.warning("Grounding source context unavailable: {}", type(exc).__name__)
            return []

    @staticmethod
    def _grounding_options(shared_state):
        if rag_enabled("GROUNDING_SOURCE_MAPPING_ENABLED"):
            return {"evidence": (shared_state or {}).get("generation_evidence")}
        return {}

    @staticmethod
    def _missing_grounding(exc, shared_state):
        log.debug("Grounding unavailable: {}", type(exc).__name__)
        if shared_state is not None:
            shared_state["grounding_assessment"] = {
                "raw_score": None,
                "total": 0,
                "judged": 0,
                "unknown": 0,
                "coverage": None,
                "degraded": True,
            }

    def _grounding_faithfulness(
        self, answer: str, contexts: list[str], shared_state: dict | None = None
    ) -> float | None:
        try:
            from agent.guardrails.grounding_guardrail import check_grounding

            result = check_grounding(answer, contexts, **self._grounding_options(shared_state))
            return self._effective_grounding(result, shared_state)
        except Exception as exc:
            self._missing_grounding(exc, shared_state)
            return None

    async def _agrounding_faithfulness(
        self, answer: str, contexts: list[str], shared_state: dict | None = None
    ) -> float | None:
        try:
            from agent.guardrails.grounding_guardrail import acheck_grounding

            result = await acheck_grounding(
                answer, contexts, **self._grounding_options(shared_state)
            )
            return self._effective_grounding(result, shared_state)
        except Exception as exc:
            self._missing_grounding(exc, shared_state)
            return None

    @staticmethod
    def _contexts_list(messages: list[BaseMessage]) -> list[str]:
        """Flatten retrieved chunks from the last message into plain strings."""
        last_message = messages[-1] if messages else None
        if last_message is None:
            return []
        content = last_message.content
        out: list[str] = []
        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict):
                    text = str(item.get("text", "")).strip()
                elif isinstance(item, str):
                    text = item.strip()
                else:
                    text = ""
                if text:
                    out.append(text)
        elif isinstance(content, str) and content.strip():
            out.append(content.strip())
        return out

    @staticmethod
    def _extract_sources_list(messages: list[BaseMessage]) -> list[str]:
        """
        Collect source names from the retrieved chunks in the last message.

        Used to populate ``shared_state["sources"]`` so the output guardrail's
        legacy regex hallucination check has the actual source list to compare
        cited references against.
        """
        last_message = messages[-1] if messages else None
        if last_message is None:
            return []
        content = last_message.content
        sources: list[str] = []
        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict):
                    metadata = item.get("metadata", {})
                    if not isinstance(metadata, dict):
                        metadata = {}
                    src = item.get("source") or metadata.get("source")
                    if src and str(src).strip() and str(src) not in sources:
                        sources.append(str(src))
        return sources

    @staticmethod
    def _workflow_terminal_result(context: SkillContext) -> SkillResult | None:
        if context.shared_state.get("rewrite_route") == "budget":
            return budget_failure()
        from agent.mcp.tool_calls import RETRIEVAL_TOOL_NAMES, current_tool_calls

        shared_state = getattr(context, "shared_state", {}) or {}
        calls = current_tool_calls(context.messages)
        if calls and not any(call["name"] in RETRIEVAL_TOOL_NAMES for call in calls):
            if shared_state.get("tool_evidence"):
                return None
            return SkillResult(
                status=SkillStatus.PARTIAL,
                messages=[AIMessage(content="工具未能完成本次请求，请稍后重试。")],
                state_updates={"shared_state": _cleared_generation_state()},
            )
        diagnostics = shared_state.get("generation_coverage") or shared_state.get(
            "retrieval_diagnostics"
        )
        if not isinstance(diagnostics, dict) or diagnostics.get("should_generate") is not False:
            return None
        state = str(diagnostics.get("state", "empty"))
        unavailable = (diagnostics.get("publication") or {}).get("available") is False
        confidence = None if unavailable else 0.0
        if unavailable:
            content = "文档可用状态暂时无法核验，请稍后重试。"
        elif state == "conflict":
            content = "检索到的资料存在无法自动消解的版本冲突，请指定适用版本或权威来源后重试。"
        elif state == "weak":
            content = "现有资料不足以可靠回答该问题，请补充更具体的范围或相关文档。"
        else:
            content = REFUSAL_MESSAGE
        return SkillResult(
            status=SkillStatus.PARTIAL,
            messages=[
                AIMessage(
                    content=content,
                    additional_kwargs={
                        "confidence": confidence,
                        "refused": True,
                        "retrieval_state": state,
                        "degraded": unavailable,
                    },
                )
            ],
            next_action=None,
            state_updates={
                "shared_state": {
                    **_cleared_generation_state(),
                    "generation_coverage": shared_state.get("generation_coverage"),
                }
            },
            metadata={
                "confidence": confidence,
                "refused": True,
                "retrieval_state": state,
                "degraded": unavailable,
            },
        )

    def _prepare_retrieval_evidence(self, context: SkillContext, question: str) -> dict[str, Any]:
        from agent.mcp.tool_calls import RETRIEVAL_TOOL_NAMES, current_tool_calls
        from core.retrieval.coverage import recheck_coverage
        from core.retrieval.evidence import evidence_to_document

        prepared = self._prepare_evidence_unchecked(context, question)
        calls = current_tool_calls(context.messages)
        if calls and not any(call["name"] in RETRIEVAL_TOOL_NAMES for call in calls):
            return prepared
        checked = recheck_coverage(
            [
                evidence_to_document(item)
                for item in prepared["evidence"]
                if not item.get("metadata", {}).get("tool_call_id")
            ],
            context.shared_state.get("retrieval_diagnostics"),
        )
        publication = prepared.get("publication")
        if publication and publication.get("reason"):
            checked = {
                **(checked or {}),
                "state": "weak" if prepared["evidence"] else "empty",
                "should_generate": False,
                "degraded": True,
                "publication": publication,
            }
        if checked and (
            "facet_coverage" in checked or "coverage_reason" in checked or "publication" in checked
        ):
            context.shared_state["generation_coverage"] = {
                key: checked.get(key)
                for key in (
                    "state",
                    "should_generate",
                    "degraded",
                    "facet_coverage",
                    "coverage_reason",
                    "publication",
                )
            }
        return prepared

    def _prepare_evidence_unchecked(self, context: SkillContext, question: str) -> dict[str, Any]:
        from agent.mcp.tool_calls import RETRIEVAL_TOOL_NAMES, current_tool_calls
        from core.context.token_budget import estimate_tokens
        from core.retrieval.evidence import normalize_evidence_list, prepare_evidence

        shared = getattr(context, "shared_state", {}) or {}
        calls = current_tool_calls(context.messages)
        pure_tools = bool(calls) and not any(call["name"] in RETRIEVAL_TOOL_NAMES for call in calls)
        if "retrieval_evidence" in shared or calls:
            evidence, normalization_degraded = normalize_evidence_list(
                [] if pure_tools else shared.get("retrieval_evidence", [])
            )
            if evidence is not None and calls:
                tool_evidence, tool_degraded = normalize_evidence_list(
                    shared.get("tool_evidence", [])
                )
                ids = {call["id"] for call in calls if call["name"] not in RETRIEVAL_TOOL_NAMES}
                evidence += [
                    item
                    for item in tool_evidence or []
                    if item.get("metadata", {}).get("tool_call_id") in ids
                ]
                normalization_degraded |= tool_degraded
            if evidence is not None:
                if not evidence:
                    return {
                        "context": "",
                        "evidence": [],
                        "contexts": [],
                        "sources": [],
                        "scores": [],
                        "truncated": False,
                        "degraded": normalization_degraded,
                    }
                history = self._inject_history("", context)
                history_cost = estimate_tokens(history)
                budget = max(256, self._skill_config.max_context_tokens - history_cost)
                prepared = prepare_evidence(evidence, token_budget=budget)
                prepared["degraded"] = bool(prepared.get("degraded") or normalization_degraded)
                if history:
                    prepared["context"] = (
                        prepared["context"] + "\n" + history if prepared["context"] else history
                    )
                return prepared

        legacy_context = self._inject_history(self._extract_context(context.messages), context)
        legacy_context = self._apply_context_budget(legacy_context, question)
        return {
            "context": legacy_context,
            "evidence": [],
            "contexts": self._contexts_list(context.messages),
            "sources": self._extract_sources_list(context.messages),
            "scores": self._extract_relevance_scores(context.messages),
            "truncated": False,
            "degraded": True,
        }

    def _should_refuse_prepared(
        self, prepared: dict[str, Any], messages: list[BaseMessage]
    ) -> bool:
        if prepared.get("evidence"):
            return False
        if prepared.get("context"):
            return self._should_refuse(messages, has_context=True)
        return False

    async def aexecute(self, context: SkillContext) -> SkillResult:
        """Generate a draft and emit progress; the harness publishes checked text."""
        import asyncio

        from langgraph.config import get_stream_writer

        start = time.perf_counter()
        inputs = self._prepare_generation(context, streaming=True)
        if isinstance(inputs, SkillResult):
            return inputs
        question, prepared, shared_state = inputs
        ctx = prepared["context"]
        grounding_contexts = shared_state["retrieved_contexts"]

        writer = get_stream_writer()
        writer({"type": "status", "message": "正在生成并核验回答...", "node": self.name})
        for attempt in range(self._skill_config.max_retries + 1):
            try:
                answer = self._comparison_answer(context, question, prepared)
                if answer is None:
                    parser = IncrementalThinkFilter()
                    chunks: list[str] = []
                    async for chunk in work.stream_run(
                        "generate",
                        lambda: self.chain.astream(
                            {"question": question, "context": ctx, **prepared["prompt_options"]}
                        ),
                    ):
                        text = str(chunk)
                        if not text:
                            continue
                        public = parser.push(text)
                        if public:
                            chunks.append(public)
                    tail = parser.finish()
                    if tail:
                        chunks.append(tail)

                    answer = "".join(chunks).strip()
                if not answer:
                    raise ValueError("empty public generation")
                from core.retrieval.corrections import add_conflict_notice

                answer = add_conflict_notice(answer, prepared["evidence"])
                # Grounding + confidence (best-effort). Async path fans out
                # per-claim entailment concurrently instead of blocking the
                # event loop with N sequential judge round-trips.
                faith = await self._agrounding_faithfulness(
                    answer, grounding_contexts, shared_state
                )
                return self._generation_result(
                    answer, "", shared_state, faith, start, streamed=True
                )
            except work.BudgetExceeded:
                return budget_failure()
            except Exception as exc:
                log.warning(
                    "Async generate attempt {} failed: {}",
                    attempt + 1,
                    type(exc).__name__,
                )
                # 草稿尚未发布，重试不会在用户回答中混入上一次的残片。
                if attempt < self._skill_config.max_retries:
                    await asyncio.sleep(self._skill_config.retry_delay * (attempt + 1))
                    continue
                elapsed = (time.perf_counter() - start) * 1000
                log.error(
                    "GenerateSkill async failed ({:.0f}ms): {}",
                    elapsed,
                    type(exc).__name__,
                )
                return SkillResult(
                    status=SkillStatus.FAILURE,
                    skill_name=self.name,
                    error="generation_failed",
                    messages=[
                        AIMessage(
                            content="",
                            additional_kwargs={"generation_failed": True},
                        )
                    ],
                    state_updates={"shared_state": _cleared_generation_state()},
                )

    # ------------------------------------------------------------------
    # Qwen3 reasoning capture (from GenerateNode._invoke_with_reasoning)
    # ------------------------------------------------------------------

    def _invoke_with_reasoning(self, question: str, context: str, **prompt_options) -> tuple:
        """
        Invoke LLM via OpenAI SDK to capture Qwen3 reasoning field.

        Returns (content, reasoning) tuple.
        """
        from openai import BadRequestError

        from utils.env_utils import LLM_TEMPERATURE, LLM_TIMEOUT

        llm = self.llm
        model = getattr(llm, "model_name", None)
        client = getattr(llm, "client", None)
        values = {"question": question, "context": context, **prompt_options}
        if not isinstance(model, str) or not callable(getattr(client, "create", None)):
            return work.run("generate", self.chain.invoke, values), ""
        shared = False
        try:
            system_msg = self._skill_config.system_prompt
            human_msg = self._skill_config.human_prompt.format(**values)
            prompt, shared = self._generation_prompt()
            if shared:
                rendered = prompt.invoke(values).to_messages()
                system_msg, human_msg = rendered[0].content, rendered[-1].content
            options = {"reasoning_effort": "none"} if shared else {}

            def complete(human):
                return work.run(
                    "generate",
                    client.create,
                    model=model,
                    messages=[
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": human},
                    ],
                    temperature=llm.temperature if llm.temperature is not None else LLM_TEMPERATURE,
                    max_tokens=self._skill_config.max_generation_tokens,
                    timeout=LLM_TIMEOUT,
                    **options,
                )

            resp = complete(human_msg)
            msg = resp.choices[0].message
            content = msg.content or ""
            reasoning = getattr(msg, "reasoning", "") or ""

            # Truncation detection (Stage C, REQ-RC-006): if the model hit the
            # token limit, the six-section answer is likely cut mid-structure.
            # Regenerate once with /no_think so the full budget goes to content.
            finish_reason = resp.choices[0].finish_reason if resp.choices else None
            if finish_reason == "length" and content:
                log.warning(
                    "Generation truncated (finish_reason=length); "
                    "regenerating with /no_think for full content budget"
                )
                no_think_human = human_msg.rstrip() + "\n\n/no_think"
                resp2 = complete(no_think_human)
                msg2 = resp2.choices[0].message
                new_content = (msg2.content or "").strip()
                if new_content and len(new_content) > len(content):
                    content = new_content
                    reasoning = ""  # /no_think produces no reasoning

            # Record token usage as an OTel span attribute (P3.5) when OTel
            # is enabled; falls back to a no-op span otherwise.
            try:
                from core.tracing.opentelemetry import trace_llm_call

                usage = getattr(resp, "usage", None)
                usage_attrs = {}
                if usage:
                    usage_attrs = {
                        "gen_ai.usage.prompt_tokens": getattr(usage, "prompt_tokens", 0),
                        "gen_ai.usage.completion_tokens": getattr(usage, "completion_tokens", 0),
                        "gen_ai.usage.total_tokens": getattr(usage, "total_tokens", 0),
                    }
                with trace_llm_call(model, len(human_msg)):
                    pass  # attributes recorded; usage logged below for observability
                if usage_attrs:
                    log.debug(f"LLM usage: {usage_attrs}")
            except Exception:  # noqa: BLE001
                pass

            return content, reasoning

        except work.BudgetExceeded:
            raise
        except Exception as exc:
            log.warning(
                "Direct OpenAI call failed, falling back to LangChain: {}",
                type(exc).__name__,
            )
            chain = (
                self._build_generation_chain(no_think=False)
                if shared and isinstance(exc, BadRequestError)
                else self.chain
            )
            answer = work.run("generate", chain.invoke, values)
            return answer, ""

    async def _ainvoke_with_reasoning(self, question: str, context: str) -> tuple:
        """
        Async version of reasoning capture.

        Uses the sync version in a thread executor since the OpenAI
        sync client doesn't have native async.
        """
        import asyncio

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._invoke_with_reasoning, question, context)

    # ------------------------------------------------------------------
    # Context/question extraction (from GenerateNode)
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_question(messages: list[BaseMessage]) -> str:
        """Extract the user's question from messages."""
        try:
            human_message = get_last_human_message(messages)
            return human_message.content
        except Exception:
            return messages[-1].content if messages else ""

    @staticmethod
    def _inject_history(ctx: str, context: SkillContext) -> str:
        """Append compressed conversation history to the context (REQ-CR-005).

        Gives the generator multi-turn coherence without changing the prompt
        template. The history is already compressed (rolling summary) by the
        router before reaching here. Degrades to ctx unchanged when no history.
        """
        history = (context.shared_state or {}).get("conversation_history") or []
        if not history:
            return ctx
        try:
            lines: list[str] = []
            for msg in history[-6:]:  # bound to recent 6
                role = "用户" if msg.type == "human" else ("助手" if msg.type == "ai" else None)
                if role and msg.content:
                    lines.append(f"{role}: {str(msg.content)[:200]}")
            if lines:
                history_block = "\n[对话历史]\n" + "\n".join(lines)
                return (ctx + "\n" + history_block) if ctx else history_block
            return ctx
        except Exception:  # noqa: BLE001
            return ctx

    @staticmethod
    def _extract_context(messages: list[BaseMessage]) -> str:
        """
        Extract context from messages.

        The context is in the last message (from the retriever / ToolNode).
        Handles both string and list (tool result) formats. The list branch
        delegates to the shared formatting layer so the evidence-line format
        is defined once.
        """
        last_message = messages[-1] if messages else None
        if last_message is None:
            return ""

        content = last_message.content

        # If content is a list (tool result format), format via shared layer.
        if isinstance(content, list):
            from core.retrieval.formatting import FormattedDoc

            # Build FormattedDocs straight from the list items (they already
            # carry text/source/title/score) and render with the shared format.
            parts: list[str] = []
            idx = 0
            for item in content:
                if isinstance(item, dict) and "text" in item:
                    text = str(item.get("text", "")).strip()
                    if not text:
                        continue
                    metadata = item.get("metadata", {})
                    if not isinstance(metadata, dict):
                        metadata = {}
                    idx += 1
                    source = item.get("source") or metadata.get("source", "unknown")
                    title = item.get("title") or metadata.get("title", "unknown")
                    raw_score = item.get("score") or metadata.get("score")
                    score = raw_score if isinstance(raw_score, int | float) else None
                    fd = FormattedDoc(
                        index=idx, source=source, title=title, score=score, content=text
                    )
                    parts.append(f"{fd.to_evidence_line()}\n{text}")
                elif isinstance(item, str):
                    parts.append(item)
            return "\n\n".join(parts)

        return str(content)

    # ------------------------------------------------------------------
    # Confidence & refusal helpers
    # ------------------------------------------------------------------

    def _apply_context_budget(self, ctx: str, question: str) -> str:
        """
        Truncate the context string to fit the token budget.

        Truncates at chunk boundaries (``\\n\\n``) rather than mid-character,
        so individual evidence chunks are never cut in half and the per-character
        walk is avoided. When ``max_context_tokens > 0`` the budget is measured
        in estimated tokens; otherwise the legacy character cap applies.

        Greedy: keeps chunks in order until adding the next would exceed the
        budget, then appends a truncation marker.
        """
        from core.context.token_budget import estimate_tokens

        # Split into evidence chunks on the blank-line separator the formatter
        # emits between chunks.
        chunks = ctx.split("\n\n")

        budget_tokens = self._skill_config.max_context_tokens
        budget_chars = self._skill_config.max_context_length
        use_tokens = bool(budget_tokens and budget_tokens > 0)

        if use_tokens and estimate_tokens(ctx) <= budget_tokens:
            return ctx
        if not use_tokens and len(ctx) <= budget_chars:
            return ctx

        kept: list[str] = []
        used_tokens = 0
        used_chars = 0
        for chunk in chunks:
            if use_tokens:
                cost = estimate_tokens(chunk) + 2  # +2 for the separator
                if used_tokens + cost > budget_tokens and kept:
                    break
                used_tokens += cost
            else:
                cost = len(chunk) + 2
                if used_chars + cost > budget_chars and kept:
                    break
                used_chars += cost
            kept.append(chunk)

        if not kept:
            # Budget too small for even one chunk: keep the first chunk's head.
            if chunks:
                head = chunks[0]
                if use_tokens:
                    return head[: budget_tokens * 2] + "\n...[内容已按 token 预算截断]"
                return head[:budget_chars] + "\n...[内容已截断]"
            return ""
        marker = "...[内容已按 token 预算截断]" if use_tokens else "...[内容已截断]"
        return "\n\n".join(kept) + "\n" + marker

    @staticmethod
    def _extract_relevance_scores(messages: list[BaseMessage]) -> list[float]:
        """
        Extract retrieval relevance scores from the last tool/retriever message.

        The string branch uses the shared parser
        (:func:`core.retrieval.formatting.parse_relevance_scores`) — the single
        authoritative reader for the ``相关度=X`` markers emitted by the shared
        formatter. The list branch reads score metadata directly.
        """
        from core.retrieval.formatting import parse_relevance_scores

        last_message = messages[-1] if messages else None
        if last_message is None:
            return []

        scores: list[float] = []
        content = last_message.content

        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict):
                    s = item.get("score") or (item.get("metadata") or {}).get("score")
                    if isinstance(s, int | float):
                        scores.append(float(s))
        elif isinstance(content, str):
            scores = parse_relevance_scores(content)
        return scores

    def _should_refuse(self, messages: list[BaseMessage], has_context: bool) -> bool:
        """
        Decide whether to refuse answering due to weak/absent retrieval evidence.

        Refuses when:
        - no context at all (handled by the empty-knowledge branch upstream);
        - OR there IS context but no parseable relevance scores (cannot judge ->
          refuse; Stage C REQ-RC-008: was a silent pass-through).

        When scores ARE present, generation proceeds — document relevance is the
        grade node's job (Stage C fixed its yes-default), and raw retrieval
        scores have no universal magnitude (RRF ~0.01 vs reranker logits), so an
        absolute threshold here would either always-refuse (RRF) or be arbitrary.
        """
        if not has_context:
            return False
        scores = self._extract_relevance_scores(messages)
        if not scores:
            # No parseable scores over a non-empty context: don't generate over
            # unchecked evidence. (Stage C REQ-RC-008: was `return False`.)
            return True
        # Scores present: trust the grade node's relevance judgement.
        return False

    def _should_fallback_or_refuse(self, context: SkillContext) -> str | None:
        """Bug2 Layer ⑤ — A/B shunt decision (v2: prob-gated).

        Evaluates on EVERY generate entry (decoupled from rewrite_count —
        critic F-02: the real misroute trajectory is first-pass grade=yes with
        rewrite_count=0, so a rewrite-exhausted gate never fires). Uses
        ``max_rerank_prob`` (the shared sigmoid ruler with Layer ④, critic F-01:
        has_context was always True after min-max) to judge absolute usability.

        Returns:
          - None: proceed with normal generation (degraded, or usable context)
          - "refuse": high-confidence RAG query but KB genuinely missing
          - "fallback_general_chat": low-confidence (misrouted general question)

        Hot-path discipline (AGENTS.md §0.3): max_rerank_prob=None (reranker
        degraded) -> no shunt (prefer recall over refuse; unavailable != 0).
        intent_confidence=None -> conservative refuse (don't fabricate).
        """
        from agent.mcp.tool_calls import RETRIEVAL_TOOL_NAMES, current_tool_calls
        from utils.env_utils import LOW_INTENT_THRESHOLD

        calls = current_tool_calls(context.messages)
        if calls and not any(call["name"] in RETRIEVAL_TOOL_NAMES for call in calls):
            return None

        max_rerank_prob = context.shared_state.get("max_rerank_prob")
        if max_rerank_prob is None:
            return None  # reranker degraded: no credible score, no shunt
        if max_rerank_prob >= self._skill_config.min_relevance_threshold:
            return None  # absolutely usable -> normal generation
        # Context absolutely unusable: distinguish two failures.
        intent_conf = context.shared_state.get("intent_confidence")
        if intent_conf is not None and intent_conf < LOW_INTENT_THRESHOLD:
            return "fallback_general_chat"  # misrouted general question
        return "refuse"  # high-confidence but KB genuinely missing

    def _compute_confidence(
        self,
        shared_state: dict,
        grounding_faithfulness: float | None,
    ) -> tuple[float, bool]:
        """
        Composite confidence in [0, 1] and a 'degraded' flag.

        Blend: retrieval relevance, grounding faithfulness, intent confidence.
        When grounding is unavailable (judge down), its weight is redistributed
        to retrieval and the result is flagged degraded.
        """
        cfg = self._skill_config
        w_r = cfg.confidence_w_retrieval
        w_g = cfg.confidence_w_grounding
        w_i = cfg.confidence_w_intent

        from core.retrieval.scoring import probability

        if "relevance_scores" in shared_state:
            scores = [
                score
                for value in (shared_state.get("relevance_scores") or [])
                if (score := probability(value)) is not None
            ]
            retrieval = (sum(scores) / len(scores)) if scores else None
        else:
            retrieval = probability(shared_state.get("retrieval_relevance"))

        intent = probability(shared_state.get("intent_confidence"))

        faith = probability(grounding_faithfulness)
        degraded = faith is None
        if degraded:
            # Redistribute grounding weight to retrieval (the most reliable
            # remaining signal).
            w_r = w_r + w_g
            w_g = 0.0

        components = []
        if retrieval is not None:
            components.append((w_r, max(0.0, min(1.0, float(retrieval)))))
        if faith is not None:
            components.append((w_g, max(0.0, min(1.0, float(faith)))))
        if intent is not None:
            components.append((w_i, max(0.0, min(1.0, float(intent)))))

        if not components:
            return 0.0, True

        total_w = sum(w for w, _ in components) or 1.0
        confidence = sum(w * v for w, v in components) / total_w
        return max(0.0, min(1.0, confidence)), degraded
