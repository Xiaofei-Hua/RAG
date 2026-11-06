"""
Grade Skill

Wraps the grading logic from graph/graph.py create_grade_function().
Evaluates whether retrieved documents are relevant to the user's question.

This skill acts as a conditional router in the graph:
- Relevant -> next_action = "generate"
- Not relevant -> next_action = "rewrite"
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass

from langchain_core.prompts import ChatPromptTemplate

from agent.context.state import Grade, get_last_human_message
from agent.skills.base import BaseSkill, SkillContext, SkillResult, SkillStatus
from agent.skills.grade.prompts import GRADE_HUMAN_PROMPT, GRADE_SYSTEM_PROMPT
from core import request_budget as work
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

    Wraps the grading logic from graph/graph.py:
    1. Extracts the question and retrieved context from messages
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

    def execute(self, context: SkillContext) -> SkillResult:
        """Grade documents synchronously."""
        start = time.perf_counter()
        messages = context.messages
        if self._terminal(context):
            return SkillResult(next_action="generate", metadata={"retrieval_terminal": True})
        if self._approved_exact(context):
            return SkillResult(
                status=SkillStatus.SUCCESS,
                next_action="generate",
                metadata={"human_exact_match": True},
            )
        if self._supported_comparison(context):
            return SkillResult(next_action="generate", metadata={"comparison_supported": True})

        # Check rewrite limit first
        if context.is_rewrite_limit_reached:
            log.warning(
                f"GradeSkill: rewrite limit reached "
                f"({context.rewrite_count}/{context.max_rewrites}), forcing generate"
            )
            return SkillResult(
                status=SkillStatus.SUCCESS,
                next_action="generate",
                metadata={"forced": True},
            )

        try:
            question, context_text = self._extract_inputs(messages)
            if isinstance(context.shared_state.get("retrieval_evidence"), list):
                from core.retrieval.evidence import render_untrusted_evidence

                context_text = render_untrusted_evidence(context.shared_state["retrieval_evidence"])
            is_relevant = self._grade(question, context_text)

            elapsed = (time.perf_counter() - start) * 1000
            next_action = "generate" if is_relevant else "rewrite"

            log.info(f"GradeSkill: relevant={is_relevant}, next={next_action}, {elapsed:.0f}ms")

            return SkillResult(
                status=SkillStatus.PARTIAL if is_relevant is None else SkillStatus.SUCCESS,
                next_action=next_action,
                metadata={
                    "is_relevant": is_relevant,
                    "degraded": is_relevant is None,
                    "elapsed_ms": elapsed,
                },
            )

        except work.BudgetExceeded:
            return SkillResult(
                status=SkillStatus.PARTIAL,
                next_action="generate",
                metadata={"budget_exhausted": True},
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000
            log.error(f"GradeSkill failed ({elapsed:.0f}ms): {e}")

            # On failure, default to rewrite (unless limit reached)
            if context.is_rewrite_limit_reached:
                next_action = "generate"
            else:
                next_action = "rewrite"

            return SkillResult(
                status=SkillStatus.PARTIAL,
                next_action=next_action,
                error=str(e),
                metadata={
                    "elapsed_ms": elapsed,
                    "fallback": True,
                    "is_relevant": None,
                    "degraded": True,
                },
            )

    async def aexecute(self, context: SkillContext) -> SkillResult:
        """Grade documents asynchronously."""
        start = time.perf_counter()
        messages = context.messages
        if self._terminal(context):
            return SkillResult(next_action="generate", metadata={"retrieval_terminal": True})
        if self._approved_exact(context):
            return SkillResult(
                status=SkillStatus.SUCCESS,
                next_action="generate",
                metadata={"human_exact_match": True},
            )
        if self._supported_comparison(context):
            return SkillResult(next_action="generate", metadata={"comparison_supported": True})

        # Check rewrite limit
        if context.is_rewrite_limit_reached:
            return SkillResult(
                status=SkillStatus.SUCCESS,
                next_action="generate",
                metadata={"forced": True},
            )

        try:
            question, context_text = self._extract_inputs(messages)
            if isinstance(context.shared_state.get("retrieval_evidence"), list):
                from core.retrieval.evidence import render_untrusted_evidence

                context_text = render_untrusted_evidence(context.shared_state["retrieval_evidence"])
            is_relevant = await self._agrade(question, context_text)

            elapsed = (time.perf_counter() - start) * 1000
            next_action = "generate" if is_relevant else "rewrite"

            log.info(
                f"GradeSkill (async): relevant={is_relevant}, next={next_action}, {elapsed:.0f}ms"
            )

            return SkillResult(
                status=SkillStatus.PARTIAL if is_relevant is None else SkillStatus.SUCCESS,
                next_action=next_action,
                metadata={
                    "is_relevant": is_relevant,
                    "degraded": is_relevant is None,
                    "elapsed_ms": elapsed,
                },
            )

        except work.BudgetExceeded:
            return SkillResult(
                status=SkillStatus.PARTIAL,
                next_action="generate",
                metadata={"budget_exhausted": True},
            )
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000
            log.error(f"GradeSkill async failed ({elapsed:.0f}ms): {e}")

            if context.is_rewrite_limit_reached:
                next_action = "generate"
            else:
                next_action = "rewrite"

            return SkillResult(
                status=SkillStatus.PARTIAL,
                next_action=next_action,
                error=str(e),
                metadata={"elapsed_ms": elapsed, "is_relevant": None, "degraded": True},
            )

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _extract_inputs(self, messages: list) -> tuple:
        """Extract question and context from messages."""
        try:
            question = get_last_human_message(messages).content
        except Exception:
            question = messages[-1].content if messages else ""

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

    def _grade(self, question: str, context: str) -> bool | None:
        """
        Grade documents for relevance.

        Return a relevance verdict, or None when grading is unavailable.
        """
        for attempt in range(self._skill_config.max_retries + 1):
            try:
                from core.retrieval.evidence import render_untrusted_text

                result = work.run(
                    "grade",
                    self.chain.invoke,
                    {
                        "question": question,
                        "context": render_untrusted_text(context),
                    },
                )

                return self._parse_relevance(result)

            except work.BudgetExceeded:
                raise
            except Exception as e:
                log.warning(f"Grade attempt {attempt + 1} failed: {e}")
                if attempt < self._skill_config.max_retries:
                    time.sleep(self._skill_config.retry_delay * (attempt + 1))

        return None

    async def _agrade(self, question: str, context: str) -> bool | None:
        """Grade documents asynchronously."""
        import asyncio

        for attempt in range(self._skill_config.max_retries + 1):
            try:
                from core.retrieval.evidence import render_untrusted_text

                result = await work.await_run(
                    "grade",
                    self.chain.ainvoke,
                    {
                        "question": question,
                        "context": render_untrusted_text(context),
                    },
                )
                return self._parse_relevance(result)

            except work.BudgetExceeded:
                raise
            except Exception as e:
                log.warning(f"Async grade attempt {attempt + 1} failed: {e}")
                if attempt < self._skill_config.max_retries:
                    await asyncio.sleep(self._skill_config.retry_delay * (attempt + 1))

        return None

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

    @staticmethod
    def _supported_comparison(context: SkillContext) -> bool:
        if os.getenv("GRADE_SUPPORTED_COMPARISON_ENABLED", "false").lower() != "true":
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
