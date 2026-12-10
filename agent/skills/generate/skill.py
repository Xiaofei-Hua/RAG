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

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from agent.context.state import latest_question
from agent.skills.base import BaseSkill, SkillContext, SkillResult, SkillStatus, budget_failure
from agent.skills.generate.prompts import (
    GENERATE_HUMAN_PROMPT,
    GENERATE_SYSTEM_PROMPT,
)
from agent.skills.retrieve.progress import stalled_question
from agent.skills.rewritten_attribute import rewritten_attributes
from core import request_budget as work
from core.local_rag_generation import (
    UNAVAILABLE_ANSWER,
    attribute_pair,
    bounded_inputs,
    complete_draft,
    generation_chain,
)
from core.prompts.domain_profile import get_active_profile
from core.rag_architecture import enabled as rag_enabled
from core.rag_architecture import model_identity
from core.segmented_generation import generation_outcome
from core.workflow_steps import adrive, drive
from models.local_model_queue import ModelBusyError
from models.local_rag_policy import bounded_local_rag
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
        "generation_outcome": None,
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


def _plain_attribute_lookup(context: SkillContext, question: str) -> bool:
    """Only the original question and a single retrieval call can select one field."""
    from agent.mcp.tool_calls import RETRIEVAL_TOOL_NAMES, current_tool_calls

    shared = context.shared_state
    calls = current_tool_calls(context.messages)
    return (
        context.mode == "thinking"
        and context.rewrite_count == 0
        and question == shared.get("correction_original_question")
        and not shared.get("document_action")
        and not shared.get("relevant_memories")
        and len(calls) == 1
        and calls[0].get("name") in RETRIEVAL_TOOL_NAMES
        and sum(isinstance(m, HumanMessage) for m in context.messages) == 1
    )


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

    @staticmethod
    def _action_note(context, evidence):
        from agent.mcp.tool_calls import evidence_tool_calls
        from core.generation import action_language

        plan = context.shared_state.get("document_action") or {}
        if not plan.get("retrieval_id"):
            return ""
        tool = plan.get("tool")
        ids = {call["id"] for call in evidence_tool_calls(context) if call["name"] == tool}
        if any(item["metadata"].get("tool_call_id") in ids for item in evidence):
            return ""
        question = (
            context.shared_state.get("correction_original_question")
            or context.question
            or GenerateSkill._extract_question(context.messages)
        )
        action = " ".join(plan["action"].split())[:320]
        language = action_language(question)
        if language == "西班牙语":
            return (
                f"No pude completar la operación con {tool}."
                if tool
                else f"No hay una herramienta configurada para «{action}». No se realizó esa acción."
            )
        if language == "英语":
            return (
                f"I could not complete the requested operation with {tool}."
                if tool
                else f"No tool is configured for “{action}”. That action was not performed."
            )
        return (
            f"本次未能通过 {tool} 完成所请求的操作。"
            if tool
            else f"当前没有可执行“{action}”的工具，该操作尚未执行。"
        )

    def _prepare_generation(self, context: SkillContext):
        messages = context.messages
        shared_state = context.shared_state
        shared_state.update(_cleared_generation_state())

        question = stalled_question(context) or self._extract_question(messages)
        terminal = self._workflow_terminal_result(
            context, token_budget=self._skill_config.max_context_tokens
        )
        if terminal is not None:
            return terminal
        prepared = self._prepare_retrieval_evidence(context, question)
        terminal = self._workflow_terminal_result(
            context, prepared["evidence"], token_budget=self._skill_config.max_context_tokens
        )
        if terminal is not None:
            return terminal
        ctx = prepared["context"]

        shunt = self._should_fallback_or_refuse(context)
        if shunt == "fallback_general_chat":
            return SkillResult(
                status=SkillStatus.SUCCESS,
                messages=[AIMessage(content="")],
                state_updates={
                    "shared_state": _cleared_generation_state(fallback_general_chat=True)
                },
            )
        if shunt == "refuse":
            return _partial_answer(REFUSAL_MESSAGE, refused=True)
        if not ctx or not ctx.strip():
            message = (
                "已找到相关资料，但超出本次上下文预算，请缩小问题范围后重试。"
                if prepared.get("truncated")
                else get_active_profile().empty_context_message
            )
            return _partial_answer(message, refused=False)
        if not prepared["evidence"] and not prepared["scores"]:
            return _partial_answer(
                REFUSAL_MESSAGE,
                refused=True,
                relevance_scores=prepared["scores"],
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
        from agent.mcp.tool_calls import retained_calculation
        from core.generation import action_language
        from core.prompts.domain_profile import personal_rag_enabled
        from core.retrieval.evidence import render_untrusted_evidence

        evidence = prepared["evidence"]
        note = self._action_note(context, evidence)
        receipt = retained_calculation(context, evidence)
        if receipt and (
            prepared.get("truncated")
            or prepared.get("degraded")
            or context.shared_state.get("conversation_history")
            or self._skill_config.system_prompt != GENERATE_SYSTEM_PROMPT
            or self._skill_config.human_prompt != GENERATE_HUMAN_PROMPT
            or not personal_rag_enabled(
                "PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", **model_identity(self._llm)
            )
        ):
            receipt = None
        if note or receipt:
            language = action_language(
                context.shared_state.get("correction_original_question") or question
            )
            question = context.shared_state["document_action"]["query"]
            if receipt:
                expression, value, subject = receipt
                note = {
                    "英语": f"The calculator evaluated `{expression}` and returned {value}",
                    "西班牙语": f"La calculadora evaluó `{expression}` y devolvió {value}",
                }.get(language, f"计算器实际执行 `{expression}`，返回 {value}")
                prepared["calculation_receipt"] = f"{note} [证据{len(evidence)}]"
                prepared["context"] = render_untrusted_evidence(evidence[:-1])
                question += "\n" + get_active_profile().prompts["document_source_facts"].format(
                    subject=subject
                )
                note = ""
            if language:
                question += {
                    "英语": "\nPlease answer in English.",
                    "西班牙语": "\nPlease respond in Spanish.",
                    "中文": "\n请用中文回答。",
                }[language]
        return question, prepared, note

    def _generate_steps(self, context, *, streaming):
        from core.retrieval.corrections import add_conflict_notice

        start = time.perf_counter()
        inputs = self._prepare_generation(context)
        if isinstance(inputs, SkillResult):
            if inputs.messages and inputs.messages[0].content:
                note = self._action_note(context, [])
                if note:
                    message = inputs.messages[0]
                    inputs.messages[0] = message.model_copy(
                        update={"content": message.content + "\n\n" + note}
                    )
            return inputs
        question, prepared, note = inputs
        shared = context.shared_state
        bounded = bool(prepared["evidence"]) and bounded_local_rag(self._llm)
        if streaming:
            from langgraph.config import get_stream_writer

            get_stream_writer()(
                {"type": "status", "message": "正在生成并核验回答...", "node": self.name}
            )
        for attempt in range(self._skill_config.max_retries + 1):
            try:
                answer = self._comparison_answer(context, question, prepared, sync=not streaming)
                reasoning = ""
                if answer is None and bounded:
                    original = shared.get("retrieval_evidence") or []
                    can_quote = (
                        isinstance(original, list)
                        and len(original) == 1
                        and isinstance(original[0], dict)
                        and not note
                        and not shared.get("conversation_history")
                        and not shared.get("tool_evidence")
                        and not prepared.get("calculation_receipt")
                        and not prepared.get("truncated")
                        and not prepared.get("degraded")
                    )
                    values = bounded_inputs(
                        question,
                        prepared["context"],
                        prepared["evidence"],
                        context.rewrite_count,
                        diagnostics=shared.get("retrieval_diagnostics"),
                        original_text=original[0].get("content") if can_quote else None,
                    )
                    if can_quote and context.rewrite_count:
                        values["attribute_pair"] = rewritten_attributes(context, self.llm, values)
                    elif can_quote and _plain_attribute_lookup(context, question):
                        values["attribute_pair"] = attribute_pair(self.llm, values)
                    draft = yield "bounded", (generation_chain(self.llm), values)
                    answer, shared["generation_outcome"] = complete_draft(draft, values)
                elif answer is None:
                    answer, reasoning = yield "draft", (question, prepared)
                elif bounded:
                    shared["generation_outcome"] = generation_outcome()
                answer = add_conflict_notice(answer, prepared["evidence"])
                if receipt := prepared.get("calculation_receipt"):
                    answer += "\n\n" + receipt
                faith = yield "ground", (answer, shared["retrieved_contexts"], shared)
                if note:
                    answer += "\n\n" + note
                return self._generation_result(
                    answer, reasoning, shared, faith, start, streamed=streaming
                )
            except work.BudgetExceeded:
                return budget_failure()
            except ModelBusyError:
                raise
            except Exception as exc:
                if bounded:
                    log.warning("Bounded generation failed: {}", type(exc).__name__)
                    shared["generation_outcome"] = generation_outcome(False, "generation_failed")
                    return SkillResult(
                        status=SkillStatus.PARTIAL,
                        messages=[AIMessage(content=UNAVAILABLE_ANSWER)],
                        state_updates=_generation_updates(shared),
                        metadata={"confidence": None, "confidence_degraded": True},
                    )
                log.warning("Generate attempt {} failed: {}", attempt + 1, type(exc).__name__)
                if attempt < self._skill_config.max_retries:
                    yield "pause", (self._skill_config.retry_delay * (attempt + 1),)
        failure = (
            AIMessage(content="", additional_kwargs={"generation_failed": True})
            if streaming
            else AIMessage(content="抱歉，生成回答时遇到问题，请稍后重试。")
        )
        return SkillResult(
            status=SkillStatus.FAILURE,
            skill_name=self.name,
            error="generation_failed",
            messages=[failure],
            state_updates={"shared_state": _cleared_generation_state()},
        )

    def execute(self, context: SkillContext) -> SkillResult:
        def perform(step):
            kind, args = step
            if kind == "ground":
                return self._grounding_faithfulness(*args)
            if kind == "bounded":
                return work.run("generate", args[0].invoke, args[1])
            if kind == "pause":
                return time.sleep(*args)
            question, prepared = args
            answer, reasoning = self._invoke_with_reasoning(
                question, prepared["context"], **prepared["prompt_options"]
            )
            return strip_think_tags(answer), reasoning

        return drive(self._generate_steps(context, streaming=False), perform)

    def _generation_result(self, answer, reasoning, shared_state, faith, start, *, streamed=False):
        """Publish the checked answer with the same confidence and evidence on both transports."""
        shared_state["grounding_faithfulness"] = faith
        confidence, degraded = self._compute_confidence(shared_state, faith)
        refused = bool((shared_state.get("generation_outcome") or {}).get("refused"))
        extra = {"confidence": None if refused else confidence}
        if refused:
            extra["refused"] = True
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
            "refused": refused,
        }
        if refused:
            metadata.update(confidence=None, confidence_degraded=True)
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
    def _legacy_evidence(messages):
        from core.retrieval.formatting import FormattedDoc, parse_relevance_scores

        content = messages[-1].content if messages and messages[-1] is not None else ""
        if not isinstance(content, list):
            text = content.strip() if isinstance(content, str) else ""
            return {
                "context": str(content),
                "contexts": [text] if text else [],
                "sources": [],
                "scores": parse_relevance_scores(text),
            }

        blocks, contexts, sources, scores = [], [], [], []
        number = 0
        for item in content:
            if isinstance(item, str):
                blocks.append(item)
                if item.strip():
                    contexts.append(item.strip())
                continue
            if not isinstance(item, dict):
                continue
            meta = item.get("metadata")
            meta = meta if isinstance(meta, dict) else {}
            source = item.get("source") or meta.get("source")
            if source and str(source).strip() and str(source) not in sources:
                sources.append(str(source))
            value = item.get("score") or meta.get("score")
            score = value if isinstance(value, int | float) else None
            if score is not None:
                scores.append(float(score))
            text = str(item.get("text", "")).strip()
            if text:
                number += 1
                contexts.append(text)
                doc = FormattedDoc(
                    index=number,
                    source=item.get("source") or meta.get("source", "unknown"),
                    title=item.get("title") or meta.get("title", "unknown"),
                    score=score,
                    content=text,
                )
                blocks.append(f"{doc.to_evidence_line()}\n{text}")
        return {
            "context": "\n\n".join(blocks),
            "contexts": contexts,
            "sources": sources,
            "scores": scores,
        }

    @staticmethod
    def _contexts_list(messages):
        return GenerateSkill._legacy_evidence(messages)["contexts"]

    @staticmethod
    def _extract_sources_list(messages):
        return GenerateSkill._legacy_evidence(messages)["sources"]

    @staticmethod
    def _extract_relevance_scores(messages):
        return GenerateSkill._legacy_evidence(messages)["scores"]

    @staticmethod
    def _workflow_terminal_result(
        context: SkillContext, packed=None, *, token_budget=2048
    ) -> SkillResult | None:
        if context.shared_state.get("rewrite_route") == "budget":
            return budget_failure()
        from agent.mcp.tool_calls import RETRIEVAL_TOOL_NAMES, evidence_tool_calls

        shared_state = getattr(context, "shared_state", {}) or {}
        calls = evidence_tool_calls(context)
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
        from core.generation import terminal_notice, unfiltered_read

        records = shared_state.get("retrieval_evidence", []) if packed is None else packed
        previous = shared_state.get("retrieval_checked_source")
        if (
            packed is None
            and state == "weak"
            and context.rewrite_count
            and previous
            and unfiltered_read(diagnostics, shared_state)
        ):
            records = [*records, previous]
        content, cited, unavailable = terminal_notice(
            shared_state.get("correction_original_question")
            or context.question
            or GenerateSkill._extract_question(context.messages),
            state,
            diagnostics,
            records,
            empty=REFUSAL_MESSAGE,
            weak="现有资料不足以可靠回答该问题，请补充更具体的范围或相关文档。",
            token_budget=token_budget,
        )
        flags = {
            "confidence": None if unavailable else 0.0,
            "refused": True,
            "retrieval_state": state,
            "degraded": unavailable,
        }
        updates = _cleared_generation_state()
        updates.update(
            generation_coverage=shared_state.get("generation_coverage"),
            generation_evidence=cited or [],
            sources=[item["source"] for item in cited or []],
        )
        return SkillResult(
            status=SkillStatus.PARTIAL,
            messages=[AIMessage(content=content, additional_kwargs=flags)],
            state_updates={"shared_state": updates},
            metadata=flags,
        )

    def _prepare_retrieval_evidence(self, context: SkillContext, question: str) -> dict[str, Any]:
        from agent.mcp.tool_calls import RETRIEVAL_TOOL_NAMES, evidence_tool_calls
        from core.generation import coverage_after_packing
        from core.retrieval.evidence import evidence_to_document

        prepared = self._prepare_evidence_unchecked(context, question)
        calls = evidence_tool_calls(context)
        if calls and not any(call["name"] in RETRIEVAL_TOOL_NAMES for call in calls):
            return prepared
        checked = coverage_after_packing(
            [
                evidence_to_document(item)
                for item in prepared["evidence"]
                if not item.get("metadata", {}).get("tool_call_id")
            ],
            context.shared_state.get("retrieval_diagnostics"),
            prepared.get("publication"),
        )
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
        from agent.mcp.tool_calls import RETRIEVAL_TOOL_NAMES, evidence_tool_calls
        from core.context.token_budget import estimate_tokens
        from core.retrieval.evidence import normalize_evidence_list, prepare_evidence

        shared = getattr(context, "shared_state", {}) or {}
        calls = evidence_tool_calls(context)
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
                from core.segmented_generation import segmented_enabled

                if segmented_enabled(self._llm, question, context.rewrite_count):
                    from core.procedure_generation import select_procedure_evidence

                    evidence = select_procedure_evidence(evidence, question)
                prepared = prepare_evidence(evidence, token_budget=budget)
                prepared["degraded"] = bool(prepared.get("degraded") or normalization_degraded)
                if history:
                    prepared["context"] = (
                        prepared["context"] + "\n" + history if prepared["context"] else history
                    )
                return prepared

        legacy = self._legacy_evidence(context.messages)
        history_context = self._inject_history(legacy["context"], context)
        return {
            **legacy,
            "context": self._apply_context_budget(history_context, question),
            "evidence": [],
            "truncated": False,
            "degraded": True,
        }

    async def aexecute(self, context: SkillContext) -> SkillResult:
        import asyncio

        async def perform(step):
            kind, args = step
            if kind == "ground":
                return await self._agrounding_faithfulness(*args)
            if kind == "bounded":
                return await work.await_run("generate", args[0].ainvoke, args[1])
            if kind == "pause":
                return await asyncio.sleep(*args)
            question, prepared = args
            values = {
                "question": question,
                "context": prepared["context"],
                **prepared["prompt_options"],
            }
            parser = IncrementalThinkFilter()
            chunks = [
                parser.push(str(chunk))
                async for chunk in work.stream_run("generate", lambda: self.chain.astream(values))
                if str(chunk)
            ]
            chunks.append(parser.finish())
            answer = "".join(chunks).strip()
            if not answer:
                raise ValueError("empty public generation")
            return answer, ""

        return await adrive(self._generate_steps(context, streaming=True), perform)

    def _invoke_with_reasoning(self, question: str, context: str, **prompt_options) -> tuple:
        """
        Invoke LLM via OpenAI SDK to capture Qwen3 reasoning field.

        Returns (content, reasoning) tuple.
        """
        from openai import BadRequestError

        from models.llm_models import llm_reasoning_kwargs
        from utils.env_utils import LLM_REASONING_EFFORT, LLM_TEMPERATURE, LLM_TIMEOUT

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
            options = (
                {"reasoning_effort": "none"}
                if shared
                else llm_reasoning_kwargs(LLM_REASONING_EFFORT)
            )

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

    # ------------------------------------------------------------------
    # Context/question extraction (from GenerateNode)
    # ------------------------------------------------------------------

    _extract_question = staticmethod(latest_question)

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
    def _extract_context(messages):
        return GenerateSkill._legacy_evidence(messages)["context"]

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

        token_limit = self._skill_config.max_context_tokens
        if token_limit and token_limit > 0:
            measure, limit, marker = estimate_tokens, token_limit, "...[内容已按 token 预算截断]"
        else:
            measure, limit, marker = len, self._skill_config.max_context_length, "...[内容已截断]"
        if measure(ctx) <= limit:
            return ctx

        kept = []
        used = 0
        for chunk in ctx.split("\n\n"):
            cost = measure(chunk) + 2
            # 旧接口保留完整的首块，即使它自身超过预算。
            if used + cost > limit and kept:
                break
            kept.append(chunk)
            used += cost
        return "\n\n".join(kept) + "\n" + marker

    def _should_refuse(self, messages, has_context):
        """Legacy retrieval needs at least one numeric score for a nonempty context."""
        return bool(has_context and not self._extract_relevance_scores(messages))

    def _should_fallback_or_refuse(self, context: SkillContext) -> str | None:
        """Shunt when absolute rerank probability is known and below the threshold."""
        from agent.mcp.tool_calls import RETRIEVAL_TOOL_NAMES, evidence_tool_calls
        from utils.env_utils import LOW_INTENT_THRESHOLD

        calls = evidence_tool_calls(context)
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

        signals = [
            (w, v) for w, v in ((w_r, retrieval), (w_g, faith), (w_i, intent)) if v is not None
        ]
        if not signals:
            return 0.0, True
        weight = sum(w for w, _ in signals) or 1.0
        return max(0.0, min(1.0, sum(w * v for w, v in signals) / weight)), degraded
