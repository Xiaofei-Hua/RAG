"""Execute ordinary tools and publish bounded, untrusted evidence."""

from __future__ import annotations

import asyncio

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from agent.mcp.tool_calls import MAX_TOOL_CALLS, needs_document_tool, selected_tool_calls
from agent.skills.base import BaseSkill, SkillContext, SkillResult
from core.model_steps import amodel_step, model_step
from core.retrieval.evidence import documents_to_evidence, evidence_to_document, prepare_evidence
from core.workflow_steps import adrive, drive
from utils.log_utils import log


class ToolsSkill(BaseSkill):
    name = "tools"
    description = "Execute non-retrieval tools with paired results"

    def __init__(self, tools, *, planner=None):
        super().__init__()
        self._tools = {tool.name: tool for tool in tools}
        self._planner = planner

    def _call(self, call: dict, position: int, unique: bool) -> ToolMessage:
        try:
            if position >= MAX_TOOL_CALLS or not unique:
                raise ValueError("tool budget exceeded")
            tool = self._tools[call["name"]]
            result = tool.invoke({**call, "type": "tool_call"})
            if not isinstance(result, ToolMessage):
                result = ToolMessage(
                    content=str(result), tool_call_id=call["id"], name=call["name"]
                )
            prefixes = {
                "calculator": ("错误：", "计算错误："),
                "unit_convert": ("错误：", "换算错误："),
                "http_get": ("错误：", "请求失败："),
            }.get(call["name"], ())
            if isinstance(result.content, str) and result.content.startswith(prefixes):
                result = result.model_copy(update={"status": "error"})
            return result
        except Exception:
            return ToolMessage(
                content="工具执行失败或超出本轮调用预算，请稍后重试。",
                tool_call_id=call["id"],
                name=call["name"],
                status="error",
            )

    @staticmethod
    def _result(messages: list[ToolMessage]) -> SkillResult:
        documents = []
        for message in messages:
            content = message.content if isinstance(message.content, str) else str(message.content)
            if message.status == "error" or not content.strip():
                continue
            documents.append(
                Document(
                    page_content=content,
                    metadata={
                        "source": f"tool:{message.name}",
                        "title": message.name or "tool",
                        "tool_call_id": message.tool_call_id,
                    },
                )
            )
        return SkillResult(
            messages=messages,
            state_updates={
                "shared_state": {
                    "tool_evidence": documents_to_evidence(documents),
                }
            },
        )

    def _planning_inputs(self, context):
        from core.prompts.domain_profile import get_active_profile
        from core.retrieval.coverage import recheck_coverage

        if not needs_document_tool(context):
            return None
        shared = context.shared_state
        action = shared["document_action"]
        tool = self._tools.get(action["tool"])
        if tool is None:
            return None
        prepared = prepare_evidence(
            [
                item
                for item in shared["retrieval_evidence"]
                if not item["metadata"].get("is_memory")
            ],
            token_budget=2048,
        )
        if not prepared["evidence"] or prepared["publication"]["reason"]:
            return None
        documents = [evidence_to_document(item) for item in prepared["evidence"]]
        if (
            recheck_coverage(documents, shared["retrieval_diagnostics"])["should_generate"]
            is not True
        ):
            return None
        question = shared.get("correction_original_question") or context.question
        return self._planner.document_tool_model(tool), [
            SystemMessage(content=get_active_profile().prompts["document_tool_plan"]),
            HumanMessage(content=question + "\n\n" + prepared["context"]),
        ]

    def _steps(self, context):
        decision = None
        calls = selected_tool_calls(context.messages, retrieval=False)
        if self._planner is not None:
            try:
                inputs = yield self._planning_inputs, context
                if inputs is None:
                    return self._result([])
                model, messages = inputs
                response = yield "agent", model, messages
                calls = response.tool_calls
                action = context.shared_state["document_action"]
                if (
                    len(calls) != 1
                    or calls[0]["name"] != action["tool"]
                    or not calls[0]["id"]
                    or calls[0]["id"] == action["retrieval_id"]
                ):
                    return self._result([])
                decision = AIMessage(content="", tool_calls=calls)
                calls = [(calls[0], 0, True)]
            except Exception as exc:
                log.warning("Document tool planning unavailable: {}", type(exc).__name__)
                return self._result([])
        replies = []
        for arguments in calls:
            replies.append((yield self._call, *arguments))
        result = self._result(replies)
        if decision:
            result.messages.insert(0, decision)
        return result

    @staticmethod
    def _perform(step):
        operation, *args = step
        return operation(*args) if callable(operation) else model_step(step)

    @staticmethod
    async def _aperform(step):
        operation, *args = step
        if callable(operation):
            return await asyncio.to_thread(operation, *args)
        return await amodel_step(step)

    def execute(self, context: SkillContext) -> SkillResult:
        return drive(self._steps(context), self._perform)

    async def aexecute(self, context: SkillContext) -> SkillResult:
        return await adrive(self._steps(context), self._aperform)
