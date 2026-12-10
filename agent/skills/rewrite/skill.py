"""
Rewrite Skill

Rewrites the user's question for better retrieval results,
with bounded retries and request-budget handling.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from agent.context.state import latest_question
from agent.skills.base import BaseSkill, SkillContext, SkillResult, SkillStatus, budget_failure
from agent.skills.rewrite.prompts import REWRITE_PROMPT
from core import request_budget as work
from core.model_steps import amodel_step, model_attempts, model_step
from core.workflow_steps import adrive, drive
from models.local_model_queue import ModelBusyError
from utils.log_utils import log
from utils.think_tag_utils import strip_think_tags

__all__ = ["RewriteSkill", "RewriteSkillConfig"]


@dataclass
class RewriteSkillConfig:
    """Configuration for RewriteSkill."""

    max_retries: int = 2
    retry_delay: float = 1.0
    rewrite_prompt: str = REWRITE_PROMPT
    preserve_original_on_failure: bool = True


class RewriteSkill(BaseSkill):
    """
    Skill that rewrites the user's question for better retrieval.

    1. Extracts the original question from messages
    2. Uses the LLM to rewrite it for better search
    3. Returns the rewritten question and increments rewrite_count

    The orchestrator routes successful rewrites back to the agent;
    rewrite-limit and budget terminal paths proceed to generation.
    """

    name = "rewrite"
    description = "Rewrite the user's question for better retrieval"

    def __init__(
        self,
        config: RewriteSkillConfig | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._skill_config = config or RewriteSkillConfig()
        self._chain = None

    @property
    def chain(self):
        """Get the rewrite chain (lazy, cached)."""
        if self._chain is None:
            prompt = ChatPromptTemplate.from_template(self._skill_config.rewrite_prompt)
            from models.llm_models import bind_task_policy

            self._chain = (
                prompt | bind_task_policy(self.llm, "rewrite", source=self.llm) | StrOutputParser()
            )
        return self._chain

    def _rewrite_steps(self, context, *, use_history):
        start = time.perf_counter()
        count = context.rewrite_count
        if count >= context.max_rewrites:
            return SkillResult(
                status=SkillStatus.SKIPPED,
                next_action="generate",
                state_updates={"rewrite_count": count},
            )
        question = self._extract_question(context.messages)
        history = context.shared_state.get("conversation_history") if use_history else None
        if history:
            try:
                from core.retrieval.query_transform import condense_query

                question = condense_query(question, history)
            except ModelBusyError:
                raise
            except Exception as exc:
                log.debug("History condensation unavailable: {}", type(exc).__name__)
        try:
            rewritten = yield from model_attempts(
                "rewrite", lambda: self.chain, {"original_question": question}, self._skill_config
            )
            result = (
                self._failed(question, count)
                if self._skill_config.max_retries < 0
                else self._success(question, rewritten, count, start)
            )
        except work.BudgetExceeded:
            return budget_failure()
        except ModelBusyError:
            raise
        except Exception as exc:
            result = self._failed(question, count, exc)
        if result.next_action == "agent":
            from core.generation import source_before_rewrite

            if (context.shared_state.get("retrieval_diagnostics") or {}).get("thinking_progress"):
                result.state_updates["shared_state"] = {
                    "thinking_rewrite_round": count + 1
                    if result.status == SkillStatus.SUCCESS and result.metadata["rewritten"].strip()
                    else None
                }
            source = source_before_rewrite(context)
            if source:
                result.state_updates.setdefault("shared_state", {})["retrieval_checked_source"] = (
                    source
                )
        return result

    def execute(self, context: SkillContext) -> SkillResult:
        return drive(self._rewrite_steps(context, use_history=True), model_step)

    async def aexecute(self, context: SkillContext) -> SkillResult:
        return await adrive(self._rewrite_steps(context, use_history=False), amodel_step)

    @staticmethod
    def _success(question, rewritten, count, started):
        rewritten = strip_think_tags(rewritten)
        elapsed = (time.perf_counter() - started) * 1000
        log.info("RewriteSkill completed in {:.0f}ms", elapsed)
        return SkillResult(
            status=SkillStatus.SUCCESS,
            messages=[HumanMessage(content=rewritten)],
            state_updates={"rewrite_count": count + 1},
            next_action="agent",
            metadata={"original": question, "rewritten": rewritten, "elapsed_ms": elapsed},
        )

    def _failed(self, question, count, exc=None):
        recover = exc is None or self._skill_config.preserve_original_on_failure
        return SkillResult(
            status=SkillStatus.PARTIAL if recover else SkillStatus.FAILURE,
            messages=[
                HumanMessage(content=question)
                if recover
                else AIMessage(content="查询重写失败，请重新提问。")
            ],
            state_updates={"rewrite_count": count + 1},
            next_action="agent" if recover else "generate",
            error=str(exc) if exc is not None else None,
        )

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    _extract_question = staticmethod(latest_question)
