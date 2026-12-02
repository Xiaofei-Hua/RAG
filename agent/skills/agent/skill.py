"""
Agent Skill

Plans tool calls and supplies bounded fallback messages.
Uses MCPClient for tool binding when available, falls back to
the existing get_retriever_tool().
"""

from __future__ import annotations

import math
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.tools import BaseTool

from agent.skills.agent.prompts import AGENT_SYSTEM_PROMPT
from agent.skills.base import BaseSkill, SkillContext, SkillResult, SkillStatus, budget_failure
from core import request_budget as work
from core.rag_architecture import enabled as rag_enabled
from core.rag_architecture import model_identity
from utils.log_utils import log

__all__ = ["AgentSkill", "AgentSkillConfig"]


@dataclass
class AgentSkillConfig:
    """Configuration for AgentSkill."""

    max_retries: int = 2
    retry_delay: float = 1.0
    system_prompt: str | None = None
    message_window: int = 10


class AgentSkill(BaseSkill):
    """
    Skill that wraps the agent decision node.

    Binds available tools to the LLM and validates its decision through
    bounded retrieval nudges or an explicitly enabled direct retrieval plan.
    """

    name = "agent"
    description = "Agent decision node: decides tool usage vs direct response"

    def __init__(
        self,
        config: AgentSkillConfig | None = None,
        tools: list[BaseTool] | None = None,
        mcp_client: Any | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._skill_config = config or AgentSkillConfig()
        self._tools = tools
        self._mcp_client = mcp_client
        self._bound_model = None

    @property
    def tools(self) -> list[BaseTool]:
        """Get tools (lazy initialization)."""
        if self._tools is None:
            if self._mcp_client is not None:
                self._tools = self._mcp_client.get_all_tools_as_langchain()
            if not self._tools:
                # Fallback to existing retriever tool
                from agent.mcp.retriever_tools import get_retriever_tool

                self._tools = [get_retriever_tool()]
        return self._tools

    @property
    def bound_model(self):
        """Get model with tools bound (lazy, cached)."""
        if self._bound_model is None:
            from models.llm_models import bind_task_policy

            self._bound_model = bind_task_policy(
                self.llm.bind_tools(self.tools), "agent", source=self.llm
            )
        return self._bound_model

    def _failure(self, message: str, error: str | None = None) -> SkillResult:
        return SkillResult(
            status=SkillStatus.FAILURE,
            skill_name=self.name,
            error=error,
            messages=[AIMessage(content=message)],
        )

    @staticmethod
    def _direct_answer(response) -> bool:
        calls = getattr(response, "tool_calls", None) or []
        content = (getattr(response, "content", "") or "").strip()
        return not calls and bool(content)

    @staticmethod
    def _nudge(messages, response):
        return [
            *messages,
            response,
            HumanMessage(content="请使用检索工具(rag_retriever)查询相关文档后再回答。"),
        ]

    @staticmethod
    def _decision_result(response, elapsed, nudged, *, attempt=None, unrecovered=False):
        metadata = {} if attempt is None else {"attempt": attempt}
        metadata.update(elapsed_ms=elapsed, no_tool_call_nudged=nudged)
        if unrecovered:
            response = AIMessage(
                content="我需要先检索相关文档才能准确回答您的问题。请稍候，正在为您检索知识库中的相关内容。"
            )
            metadata["no_tool_call_unrecovered"] = True
        return SkillResult(status=SkillStatus.SUCCESS, messages=[response], metadata=metadata)

    def execute(self, context: SkillContext) -> SkillResult:
        """Execute the agent skill synchronously."""
        start = time.perf_counter()
        messages = self._decision_messages(context)

        rewrite_count = context.rewrite_count
        max_rewrites = context.max_rewrites

        if not messages or messages[-1] is None:
            return self._failure("请输入您的问题。", "No messages in context")

        log.info(f"AgentSkill: messages={len(messages)}, rewrites={rewrite_count}/{max_rewrites}")

        direct = self._direct_retrieval(context)
        if direct is not None:
            return direct

        # Invoke with retry
        no_tool_call_retries = 0
        for attempt in range(self._skill_config.max_retries + 1):
            try:
                response = self._invoke_model(messages)
                elapsed = (time.perf_counter() - start) * 1000

                # 无检索的直接回答缺少核验。只提示一次，之后返回安全消息。
                direct_answer = self._direct_answer(response)
                if direct_answer:
                    if not no_tool_call_retries:
                        no_tool_call_retries += 1
                        log.warning(
                            "AgentSkill: LLM returned no tool_calls (direct answer); "
                            "nudging to retrieve (attempt %d)",
                            no_tool_call_retries,
                        )
                        messages = self._nudge(messages, response)
                        continue
                    log.warning(
                        "AgentSkill: no tool_calls after %d nudge(s); returning safe "
                        "nudge instead of an unverified direct answer",
                        no_tool_call_retries,
                    )
                return self._decision_result(
                    response,
                    elapsed,
                    no_tool_call_retries,
                    attempt=attempt,
                    unrecovered=direct_answer,
                )

            except work.BudgetExceeded:
                return budget_failure()
            except Exception as e:
                error_str = str(e)
                log.warning(f"AgentSkill attempt {attempt + 1} failed: {e}")

                # Handle rate limiting (429)
                if "429" in error_str or "rate limit" in error_str.lower():
                    wait_match = re.search(r"wait[:\s]+(\d+)\s*seconds", error_str, re.IGNORECASE)
                    wait_time = int(wait_match.group(1)) if wait_match else 60

                    if attempt < self._skill_config.max_retries:
                        time.sleep(min(wait_time, 30))
                    else:
                        return self._failure(
                            f"API请求频率受限，请等待约 {wait_time} 秒后再试。",
                            f"Rate limited: wait {wait_time}s",
                        )
                elif attempt < self._skill_config.max_retries:
                    time.sleep(self._skill_config.retry_delay * (attempt + 1))
                else:
                    return self._failure("抱歉，处理您的请求时遇到问题，请稍后重试。", str(e))

        return self._failure("处理请求失败。")

    async def aexecute(self, context: SkillContext) -> SkillResult:
        """Execute the agent skill asynchronously."""
        start = time.perf_counter()
        messages = self._decision_messages(context)

        if not messages or messages[-1] is None:
            return self._failure("请输入您的问题。", "No messages in context")

        try:
            direct = self._direct_retrieval(context)
            if direct is not None:
                return direct
            response = await self._ainvoke_model(messages)
            elapsed = (time.perf_counter() - start) * 1000

            nudged = self._direct_answer(response)
            unrecovered = False
            if nudged:
                log.warning("AgentSkill async: no tool_calls; nudging to retrieve")
                response = await self._ainvoke_model(self._nudge(messages, response))
                elapsed = (time.perf_counter() - start) * 1000
                unrecovered = not (getattr(response, "tool_calls", None) or [])
                if unrecovered:
                    log.warning("AgentSkill async: no tool_calls after nudge; safe nudge")
            return self._decision_result(response, elapsed, nudged, unrecovered=unrecovered)

        except work.BudgetExceeded:
            return budget_failure()
        except Exception as e:
            elapsed = (time.perf_counter() - start) * 1000
            log.error(f"AgentSkill async failed ({elapsed:.0f}ms): {e}")
            return self._failure("抱歉，处理您的请求时遇到问题，请稍后重试。", str(e))

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _decision_messages(self, context: SkillContext) -> list[BaseMessage]:
        """Resolve current-turn references only in the first ordinary tool decision."""
        messages = context.messages
        history = context.shared_state.get("conversation_history") or []
        if (
            history
            and not context.rewrite_count
            and self._skill_config.system_prompt is None
            and messages
            and isinstance(messages[-1], HumanMessage)
            and messages[-1].content == context.question
        ):
            from core.retrieval.query_transform import personal_followup_text

            scoped = personal_followup_text(context.question, history)
            if scoped != context.question:
                return [*messages[:-1], HumanMessage(content=scoped)]
        return messages

    def _direct_retrieval(self, context: SkillContext) -> SkillResult | None:
        """Reuse a confirmed first-turn retrieval decision without another model call."""
        from utils.env_utils import LOW_INTENT_THRESHOLD

        identity = model_identity(self._llm)
        planning = rag_enabled("RAG_QUERY_PLANNING_ENABLED", **identity)
        query = context.shared_state.get("intent_retrieval_query") if planning else context.question
        if planning and (
            context.shared_state.get("intent_retrieval_only") is not True
            or context.shared_state.get("relevant_memories")
            or not isinstance(query, str)
            or not 0 < len(query.strip()) <= 2000
        ):
            return None
        confidence = context.shared_state.get("intent_confidence")
        if (
            (not planning and not rag_enabled("RAG_DIRECT_RETRIEVAL_ENABLED", **identity))
            or context.shared_state.get("intent") != "rag_query"
            or type(confidence) not in (int, float)
            or not math.isfinite(confidence)
            or confidence < LOW_INTENT_THRESHOLD
            or context.rewrite_count != 0
            or context.shared_state.get("conversation_history")
            or len(context.messages) != 1
            or not isinstance(context.messages[0], HumanMessage)
            or not isinstance(context.question, str)
            or not context.question.strip()
            or self._skill_config.system_prompt is not None
        ):
            return None
        try:
            names = {tool.name for tool in self.tools}
            allowed = {
                "rag_retrieve",
                "rag_search_dense",
                "rag_search_sparse",
            }
            if context.shared_state.get("intent_retrieval_only") is True:
                allowed |= {"calculator", "unit_convert"}
            if "rag_retrieve" in names and names <= allowed:
                name = "rag_retrieve"
            elif names == {"rag_retriever"}:
                name = "rag_retriever"
            else:
                return None
            if planning:
                log.info("Query plan applied: first retrieval uses intent plan")
            return SkillResult(
                status=SkillStatus.SUCCESS,
                messages=[
                    AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "id": "retrieval-" + uuid.uuid4().hex,
                                "name": name,
                                "args": {"query": query.strip() if planning else query},
                            }
                        ],
                    )
                ],
                metadata={"direct_retrieval": True, "query_plan_applied": planning},
            )
        except Exception as exc:
            log.warning(
                "Direct retrieval unavailable; using model decision: {}", type(exc).__name__
            )
            return None

    def _invoke_model(self, messages: list[BaseMessage]) -> AIMessage:
        """Invoke the model with system prompt and message window."""
        window = self._skill_config.message_window
        recent = messages[-window:] if len(messages) > window else messages

        system_prompt = self._skill_config.system_prompt or AGENT_SYSTEM_PROMPT
        system_msg = SystemMessage(content=system_prompt)
        recent_with_system = [system_msg] + recent

        response = work.run("agent", self.bound_model.invoke, recent_with_system)
        log.debug(f"AgentSkill response type: {type(response).__name__}")
        return response

    async def _ainvoke_model(self, messages: list[BaseMessage]) -> AIMessage:
        """Async model invocation."""
        window = self._skill_config.message_window
        recent = messages[-window:] if len(messages) > window else messages

        system_prompt = self._skill_config.system_prompt or AGENT_SYSTEM_PROMPT
        system_msg = SystemMessage(content=system_prompt)
        recent_with_system = [system_msg] + recent

        response = await work.await_run("agent", self.bound_model.ainvoke, recent_with_system)
        return response
