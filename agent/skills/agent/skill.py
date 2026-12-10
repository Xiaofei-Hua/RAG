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

from agent.mcp.tool_calls import RETRIEVAL_TOOL_NAMES, UTILITY_TOOLS, document_action
from agent.skills.agent.prompts import AGENT_SYSTEM_PROMPT
from agent.skills.base import BaseSkill, SkillContext, SkillResult, SkillStatus, budget_failure
from core import request_budget as work
from core.rag_architecture import enabled as rag_enabled
from core.rag_architecture import model_identity
from core.workflow_steps import adrive, drive
from models.local_model_queue import ModelBusyError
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

    def document_tool_model(self, tool):
        """Bind only the user-requested utility while filling arguments from source evidence."""
        from models.llm_models import bind_task_policy

        return bind_task_policy(self.llm.bind_tools([tool]), "agent", source=self.llm)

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

    def _decisions(self, context, *, asynchronous):
        started = time.perf_counter()
        messages = self._decision_messages(context)
        if not messages or messages[-1] is None:
            return self._failure("请输入您的问题。", "No messages in context")
        nudged = False
        attempts = 2 if asynchronous else self._skill_config.max_retries + 1
        for attempt in range(attempts):
            try:
                if attempt == 0:
                    direct = self._direct_retrieval(context)
                    if direct is not None:
                        return direct
                response = yield messages
                direct_answer = self._direct_answer(response)
                if direct_answer and not nudged:
                    nudged = True
                    messages = self._nudge(messages, response)
                    continue
                unrecovered = (
                    not getattr(response, "tool_calls", None)
                    if asynchronous and nudged
                    else direct_answer
                )
                return self._decision_result(
                    response,
                    (time.perf_counter() - started) * 1000,
                    nudged if asynchronous else int(nudged),
                    attempt=None if asynchronous else attempt,
                    unrecovered=unrecovered,
                )
            except work.BudgetExceeded:
                return budget_failure()
            except ModelBusyError:
                raise
            except Exception as exc:
                log.warning(
                    "Agent decision failed on attempt {}: {}", attempt + 1, type(exc).__name__
                )
                error = str(exc)
                if not asynchronous and ("429" in error or "rate limit" in error.lower()):
                    wait = re.search(r"wait[:\s]+(\d+)\s*seconds", error, re.IGNORECASE)
                    seconds = int(wait[1]) if wait else 60
                    if attempt + 1 == attempts:
                        return self._failure(
                            f"API请求频率受限，请等待约 {seconds} 秒后再试。",
                            f"Rate limited: wait {seconds}s",
                        )
                    time.sleep(min(seconds, 30))
                elif not asynchronous and attempt + 1 < attempts:
                    time.sleep(self._skill_config.retry_delay * (attempt + 1))
                else:
                    return self._failure("抱歉，处理您的请求时遇到问题，请稍后重试。", error)
        return self._failure("处理请求失败。")

    def execute(self, context: SkillContext) -> SkillResult:
        return drive(self._decisions(context, asynchronous=False), self._invoke_model)

    async def aexecute(self, context: SkillContext) -> SkillResult:
        return await adrive(self._decisions(context, asynchronous=True), self._ainvoke_model)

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

        question = context.question
        if self._skill_config.system_prompt is not None or not isinstance(question, str):
            return None
        plan = (
            context.shared_state.get("document_action")
            if context.rewrite_count
            else document_action(question)
        )
        if plan and isinstance(context.last_message, HumanMessage):
            try:
                names = {tool.name for tool in self.tools}
                name = "rag_retrieve" if "rag_retrieve" in names else "rag_retriever"
                if name in names and names <= RETRIEVAL_TOOL_NAMES | UTILITY_TOOLS | {"http_get"}:
                    return self._retrieval_result(
                        name,
                        question
                        if context.rewrite_count or plan["tool"] in names
                        else plan["query"],
                        plan={**plan, "available": plan["tool"] in names},
                    )
            except Exception as exc:
                log.warning("Document tool routing unavailable: {}", type(exc).__name__)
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
            return self._retrieval_result(
                name, query.strip() if planning else query, planning=planning
            )
        except Exception as exc:
            log.warning(
                "Direct retrieval unavailable; using model decision: {}", type(exc).__name__
            )
            return None

    @staticmethod
    def _retrieval_result(name, query, *, plan=None, planning=False):
        call = {"id": "retrieval-" + uuid.uuid4().hex, "name": name, "args": {"query": query}}
        return SkillResult(
            messages=[AIMessage(content="", tool_calls=[call])],
            state_updates={
                "shared_state": {"document_action": {**plan, "retrieval_id": call["id"]}}
            }
            if plan
            else {},
            metadata={"direct_retrieval": True, "query_plan_applied": planning},
        )

    def _prompt_messages(self, messages):
        window = self._skill_config.message_window
        recent = messages[-window:] if len(messages) > window else messages
        return [
            SystemMessage(content=self._skill_config.system_prompt or AGENT_SYSTEM_PROMPT),
            *recent,
        ]

    def _invoke_model(self, messages: list[BaseMessage]) -> AIMessage:
        return work.run("agent", self.bound_model.invoke, self._prompt_messages(messages))

    async def _ainvoke_model(self, messages: list[BaseMessage]) -> AIMessage:
        return await work.await_run(
            "agent", self.bound_model.ainvoke, self._prompt_messages(messages)
        )
