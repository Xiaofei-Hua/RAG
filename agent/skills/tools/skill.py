"""Execute ordinary tools and publish bounded, untrusted evidence."""

from __future__ import annotations

import asyncio
from collections import Counter

from langchain_core.documents import Document
from langchain_core.messages import ToolMessage

from agent.mcp.tool_calls import MAX_TOOL_CALLS, RETRIEVAL_TOOL_NAMES, current_tool_calls
from agent.skills.base import BaseSkill, SkillContext, SkillResult
from core.retrieval.evidence import documents_to_evidence


class ToolsSkill(BaseSkill):
    name = "tools"
    description = "Execute non-retrieval tools with paired results"

    def __init__(self, tools):
        super().__init__()
        self._tools = {tool.name: tool for tool in tools}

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
            if message.status == "error":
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

    def execute(self, context: SkillContext) -> SkillResult:
        calls = current_tool_calls(context.messages)
        counts = Counter(c["id"] for c in calls)
        return self._result(
            [
                self._call(call, position, counts[call["id"]] == 1)
                for position, call in enumerate(calls)
                if call["name"] not in RETRIEVAL_TOOL_NAMES
            ]
        )

    async def aexecute(self, context: SkillContext) -> SkillResult:
        calls = current_tool_calls(context.messages)
        counts = Counter(c["id"] for c in calls)
        messages = []
        for position, call in enumerate(calls):
            if call["name"] not in RETRIEVAL_TOOL_NAMES:
                messages.append(
                    await asyncio.to_thread(self._call, call, position, counts[call["id"]] == 1)
                )
        return self._result(messages)
