"""
Grade Skill

Evaluates whether retrieved documents are relevant to the user's question.

This skill acts as a conditional router in the graph:
- Relevant -> next_action = "generate"
- Not relevant -> next_action = "rewrite"
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from itertools import islice

from langchain_core.messages import HumanMessage
from langchain_core.prompts import ChatPromptTemplate

from agent.context.state import Grade, get_last_human_message, latest_question
from agent.skills.base import BaseSkill, SkillContext, SkillResult, SkillStatus
from agent.skills.grade.prompts import GRADE_HUMAN_PROMPT, GRADE_SYSTEM_PROMPT
from agent.skills.retrieve.progress import stalled_question
from agent.skills.rewritten_attribute import repeated_source_check
from core import request_budget as work
from core.model_steps import amodel_step, model_attempts, model_step
from core.rag_architecture import enabled as rag_enabled
from core.workflow_steps import adrive, drive
from models.local_model_queue import ModelBusyError
from utils.log_utils import log

__all__ = ["GradeSkill", "GradeSkillConfig"]


@dataclass
class GradeSkillConfig:
    """Configuration for GradeSkill."""

    grade_system_prompt: str = GRADE_SYSTEM_PROMPT
    grade_human_prompt: str = GRADE_HUMAN_PROMPT
    max_retries: int = 2
    retry_delay: float = 1.0


class GradeSkill(BaseSkill):
    """
    Skill that grades retrieved documents for relevance.

    1. Extracts the question and prefers shared structured retrieval evidence,
       with message context as a compatibility fallback
    2. Uses structured LLM output (Grade pydantic model) to classify
    3. Returns next_action: "generate" or "rewrite"

    This skill produces no new messages -- it only sets next_action
    for the orchestrator to route to the correct next node.
    """

    name = "grade"
    description = "Grade retrieved documents for relevance to the question"

    def __init__(
        self,
        config: GradeSkillConfig | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._skill_config = config or GradeSkillConfig()
        self._chain = None

    @property
    def chain(self):
        """Get the grading chain (lazy, cached)."""
        if self._chain is None:
            llm_with_structured = self.llm.with_structured_output(method="json_mode")
            from models.llm_models import bind_task_policy

            llm_with_structured = bind_task_policy(llm_with_structured, "grade", source=self.llm)
            prompt = ChatPromptTemplate.from_messages(
                [
                    ("system", self._skill_config.grade_system_prompt),
                    ("human", self._skill_config.grade_human_prompt),
                ]
            )
            self._chain = prompt | llm_with_structured
        return self._chain

    @staticmethod
    def _finished_rewrites(context):
        budget = work.current_budget()
        rounds = context.rewrite_count
        if budget is None or not budget.rewrite_rounds_complete(rounds):
            return False
        # 改写返回纯思考标签也会完成模型调用，需确认各轮实际有检索文本。
        turns = (m.content for m in reversed(context.messages) if isinstance(m, HumanMessage))
        rewrites = list(islice(turns, rounds))
        return len(rewrites) == rounds and all(isinstance(q, str) and q.strip() for q in rewrites)

    def _prepare_grade(self, context):
        for check, flag in (
            (self._terminal, "retrieval_terminal"),
            (self._approved_exact, "human_exact_match"),
            (self._supported_comparison, "comparison_supported"),
            (self._complete_named_source, "complete_named_source"),
        ):
            if check(context):
                return SkillResult(next_action="generate", metadata={flag: True})
        if context.is_rewrite_limit_reached or (
            context.rewrite_count and self._finished_rewrites(context)
        ):
            return SkillResult(next_action="generate", metadata={"forced": True})
        question, text = self._extract_inputs(context.messages)
        if isinstance(context.shared_state.get("retrieval_evidence"), list):
            from core.retrieval.evidence import render_untrusted_evidence

            text = render_untrusted_evidence(context.shared_state["retrieval_evidence"])
        question = (context.shared_state.get("document_action") or {}).get("query", question)
        return stalled_question(context) or question, text

    @staticmethod
    def _graded(relevant, started, context, *, complete=False):
        elapsed = (time.perf_counter() - started) * 1000
        stop = relevant is False and (complete or bool(stalled_question(context)))
        return SkillResult(
            status=SkillStatus.PARTIAL if relevant is None else SkillStatus.SUCCESS,
            next_action="generate" if relevant or stop else "rewrite",
            metadata={
                "is_relevant": relevant,
                "degraded": relevant is None,
                "elapsed_ms": elapsed,
                **({"early_stop": True} if stop else {}),
            },
        )

    @staticmethod
    def _unavailable(context, started, exc, *, synchronous):
        if isinstance(exc, work.BudgetExceeded):
            return SkillResult(
                status=SkillStatus.PARTIAL,
                next_action="generate",
                metadata={"budget_exhausted": True},
            )
        meta = {
            "elapsed_ms": (time.perf_counter() - started) * 1000,
            "is_relevant": None,
            "degraded": True,
        }
        if synchronous:
            meta["fallback"] = True
        log.error("GradeSkill failed: {}", type(exc).__name__)
        return SkillResult(
            status=SkillStatus.PARTIAL,
            next_action="generate" if context.is_rewrite_limit_reached else "rewrite",
            error=str(exc),
            metadata=meta,
        )

    def execute(self, context: SkillContext) -> SkillResult:
        started = time.perf_counter()
        try:
            inputs = self._prepare_grade(context)
            if isinstance(inputs, SkillResult):
                return inputs
            relevant = self._grade(*inputs)
            read = repeated_source_check(context, self._llm, relevant)
            return self._graded(relevant, started, context, complete=read() if read else False)
        except ModelBusyError:
            raise
        except Exception as exc:
            return self._unavailable(context, started, exc, synchronous=True)

    async def aexecute(self, context: SkillContext) -> SkillResult:
        started = time.perf_counter()
        try:
            from core.async_work import await_owned
            from core.intent.document_request import explicit_document_query

            inputs = (
                await await_owned(self._prepare_grade, context)
                if explicit_document_query(context.question)
                else self._prepare_grade(context)
            )
            if isinstance(inputs, SkillResult):
                return inputs
            relevant = await self._agrade(*inputs)
            read = repeated_source_check(context, self._llm, relevant)
            complete = await await_owned(read) if read else False
            return self._graded(relevant, started, context, complete=complete)
        except ModelBusyError:
            raise
        except Exception as exc:
            return self._unavailable(context, started, exc, synchronous=False)

    def _extract_inputs(self, messages: list) -> tuple:
        """Extract question and context from messages."""
        question = latest_question(messages)

        # Context is in the last message (from retriever / ToolNode)
        last_message = messages[-1] if messages else None
        context_text = ""
        if last_message is not None:
            content = last_message.content
            if isinstance(content, list):
                # Tool result format
                parts = []
                for item in content:
                    if isinstance(item, dict) and "text" in item:
                        parts.append(item["text"])
                    elif isinstance(item, str):
                        parts.append(item)
                context_text = "\n\n".join(parts)
            else:
                context_text = str(content)

        return question, context_text

    def _grade_steps(self, question, context):
        from core.retrieval.evidence import render_untrusted_text

        try:
            return (
                yield from model_attempts(
                    "grade",
                    lambda: self.chain,
                    {
                        "question": question,
                        "context": render_untrusted_text(context),
                    },
                    self._skill_config,
                    decode=self._parse_relevance,
                )
            )
        except (work.BudgetExceeded, ModelBusyError):
            raise
        except Exception:
            return None

    def _grade(self, question, context):
        return drive(self._grade_steps(question, context), model_step)

    async def _agrade(self, question, context):
        return await adrive(self._grade_steps(question, context), amodel_step)

    @staticmethod
    def _parse_relevance(result) -> bool | None:
        """Parse complete, consistent verdicts without inventing an unavailable score."""
        if isinstance(result, Grade):
            result = result.model_dump()
        if isinstance(result, str):
            try:
                parsed = json.loads(result)
            except (TypeError, ValueError):
                parsed = None
            result = parsed if isinstance(parsed, dict) else {"binary_score": result}
        if not isinstance(result, dict):
            return None

        verdicts = set()
        for key in ("binary_score", "score", "answer", "relevant", "relevance"):
            value = result.get(key)
            if value is None:
                continue
            if isinstance(value, bool):
                verdict = value
            elif isinstance(value, str):
                value = value.strip().lower()
                if value in ("no", "false", "not relevant", "irrelevant", "0"):
                    verdict = False
                elif value in ("yes", "true", "relevant", "1"):
                    verdict = True
                else:
                    return None
            else:
                return None
            verdicts.add(verdict)
        return verdicts.pop() if len(verdicts) == 1 else None

    def _complete_named_source(self, context):
        from agent.mcp.tool_calls import RETRIEVAL_TOOL_NAMES, current_tool_calls
        from core.intent.document_request import complete_named_source, explicit_document_query
        from core.prompts.domain_profile import personal_rag_enabled
        from core.rag_architecture import model_identity

        shared = context.shared_state
        diagnostics = shared.get("retrieval_diagnostics") or {}
        if (
            context.rewrite_count
            or not explicit_document_query(context.question)
            or sum(isinstance(m, HumanMessage) for m in context.messages) != 1
            or diagnostics.get("state") != "accept"
            or diagnostics.get("degraded") is not False
            or diagnostics.get("should_generate") is not True
            or (diagnostics.get("corrections") or {}).get("matched")
            or any(
                shared.get(key)
                for key in (
                    "document_action",
                    "conversation_history",
                    "relevant_memories",
                    "tool_evidence",
                )
            )
            or any(
                call["name"] not in RETRIEVAL_TOOL_NAMES
                for call in current_tool_calls(context.messages)
            )
            or not personal_rag_enabled("PERSONAL_RAG_CONTROL_ENABLED", **model_identity(self._llm))
        ):
            return False
        try:
            return complete_named_source(context.question, shared.get("retrieval_evidence"))
        except Exception as exc:
            log.debug("Named source completeness unavailable: {}", type(exc).__name__)
            return False

    @staticmethod
    def _supported_comparison(context: SkillContext) -> bool:
        if not rag_enabled("GRADE_SUPPORTED_COMPARISON_ENABLED"):
            return False
        try:
            from core.retrieval.comparison_selection import comparison_is_supported
            from core.retrieval.evidence import evidence_to_document

            diagnostics = context.shared_state.get("retrieval_diagnostics")
            evidence = context.shared_state.get("retrieval_evidence")
            if (
                not isinstance(diagnostics, dict)
                or diagnostics.get("state") != "accept"
                or diagnostics.get("should_generate") is not True
                or diagnostics.get("degraded") is not False
                or not isinstance(evidence, list)
                or not evidence
            ):
                return False
            question = get_last_human_message(context.messages).content
            return comparison_is_supported(question, [evidence_to_document(e) for e in evidence])
        except Exception as exc:
            log.warning("Supported comparison grade unavailable: {}", type(exc).__name__)
            return False

    @staticmethod
    def _terminal(context: SkillContext) -> bool:
        diagnostics = context.shared_state.get("retrieval_diagnostics")
        return isinstance(diagnostics, dict) and diagnostics.get("should_generate") is False

    @staticmethod
    def _approved_exact(context: SkillContext) -> bool:
        diagnostics = context.shared_state.get("retrieval_diagnostics") or {}
        return bool(
            diagnostics.get("corrections", {}).get("standalone")
            and any(
                item.get("metadata", {}).get("correction_standalone")
                for item in context.shared_state.get("retrieval_evidence", [])
            )
        )
