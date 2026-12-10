"""Policy cancellation leaves resumable conversations with paired tool calls."""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from agent.context.state import AgentState
from agent.guardrails.manager import GuardrailBlockError
from agent.harness.orchestrator import AgentHarness, HarnessConfig
from agent.skills.base import BaseSkill, SkillResult


def checkpoint_harness(stage, checkpointer=None):
    control = {"blocked": True, "model_calls": 0}
    harness = AgentHarness(config=HarnessConfig(use_memory=False))

    class Stub(BaseSkill):
        def __init__(self, name):
            super().__init__()
            self.name = name

        def execute(self, context):
            if self.name == "agent":
                control["model_calls"] += 1
                pending = set()
                for message in context.messages:
                    if isinstance(message, HumanMessage):
                        assert not pending, "provider rejects unpaired calls"
                    if isinstance(message, AIMessage):
                        pending.update(call["id"] for call in message.tool_calls)
                    if isinstance(message, ToolMessage):
                        pending.discard(message.tool_call_id)
                return SkillResult(
                    messages=[
                        AIMessage(
                            content="",
                            tool_calls=[
                                {
                                    "name": "retrieve",
                                    "args": {},
                                    "id": f"call-{control['model_calls']}",
                                }
                            ],
                        )
                    ]
                )
            if self.name == "retrieve":
                return SkillResult(
                    messages=[
                        ToolMessage(
                            content="检索结果",
                            tool_call_id=context.messages[-1].tool_calls[0]["id"],
                        )
                    ]
                )
            if self.name == "grade":
                return SkillResult(next_action="generate")
            return SkillResult(messages=[AIMessage(content="查询成功。")])

        async def aexecute(self, context):
            return self.execute(context)

    def block(name, _context):
        if control["blocked"] and name == stage:
            raise GuardrailBlockError("policy")

    harness.lifecycle.on_before_skill(block, name="policy", priority=0)
    graph = StateGraph(AgentState)
    for name in ("agent", "retrieve", "generate"):
        graph.add_node(name, harness._skill_to_node(name, Stub(name)))
    graph.add_edge(START, "agent")
    graph.add_edge("agent", "retrieve")
    graph.add_conditional_edges(
        "retrieve", harness._skill_to_conditional("grade", Stub("grade")), {"generate": "generate"}
    )
    graph.add_edge("generate", END)
    harness._graph = graph.compile(checkpointer=checkpointer or MemorySaver())
    return harness, control


@pytest.mark.parametrize("stage", ["retrieve", "grade"])
@pytest.mark.parametrize("method", ["invoke", "stream", "ainvoke", "astream"])
def test_blocked_checkpoint_is_terminal_and_next_turn_is_valid(stage, method):
    harness, control = checkpoint_harness(stage)
    config = {"configurable": {"thread_id": "conversation"}}

    async def invoke(question):
        kwargs = {"thread_id": "conversation"}
        if method == "invoke":
            return harness.invoke(question, mode="thinking", **kwargs)
        if method == "ainvoke":
            return await harness.ainvoke(question, mode="thinking", **kwargs)
        if method == "stream":
            return list(harness.stream(question, **kwargs))
        return [event async for event in harness.astream(question, **kwargs)]

    async def run():
        first = await invoke("查询第一份资料")
        assert "安全策略拦截" in str(first)
        state = await harness.graph.aget_state(config)
        assert state.next == () and state.tasks == ()
        assert len([msg for msg in state.values["messages"] if isinstance(msg, HumanMessage)]) == 1
        cancelled = [msg for msg in state.values["messages"] if isinstance(msg, ToolMessage)]
        assert cancelled and cancelled[-1].status == ("error" if stage == "retrieve" else "success")
        assert state.values["shared_state"]["generation_evidence"] == []
        control["blocked"] = False
        second = await invoke("查询第二份资料")
        assert "查询成功" in str(second)
        assert control["model_calls"] == 2

    asyncio.run(asyncio.wait_for(run(), timeout=10))
    harness.close()


@pytest.mark.parametrize("asynchronous", [False, True])
def test_failed_checkpoint_cleanup_never_replays_unpaired_history(monkeypatch, asynchronous):
    harness, control = checkpoint_harness("retrieve")
    name = "aupdate_state" if asynchronous else "update_state"
    original = getattr(harness.graph, name)
    failing = (
        AsyncMock(side_effect=OSError("private checkpoint failure"))
        if asynchronous
        else Mock(side_effect=OSError("private checkpoint failure"))
    )
    monkeypatch.setattr(harness.graph, name, failing)

    async def invoke():
        if asynchronous:
            return await harness.ainvoke("查询资料", thread_id="recovery", mode="thinking")
        return harness.invoke("查询资料", thread_id="recovery", mode="thinking")

    async def run():
        first = await invoke()
        assert first["shared_state"]["answer_validation"]["degraded"] is True
        control["blocked"] = False
        second = await invoke()
        assert second["shared_state"]["answer_validation"]["degraded"] is True
        assert control["model_calls"] == 1
        monkeypatch.setattr(harness.graph, name, original)
        third = await invoke()
        assert "查询成功" in str(third)
        assert control["model_calls"] == 2

    asyncio.run(asyncio.wait_for(run(), timeout=10))
    harness.close()


@pytest.mark.parametrize("method", ["invoke", "stream", "ainvoke", "astream"])
def test_sqlite_checkpoint_continues_after_block(tmp_path, method):
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    async def exercise(saver):
        harness, control = checkpoint_harness("grade", saver)

        async def invoke():
            if method == "invoke":
                return harness.invoke("查询资料", thread_id="sqlite", mode="thinking")
            if method == "stream":
                return list(harness.stream("查询资料", thread_id="sqlite"))
            if method == "ainvoke":
                return await harness.ainvoke("查询资料", thread_id="sqlite", mode="thinking")
            return [event async for event in harness.astream("查询资料", thread_id="sqlite")]

        assert "安全策略拦截" in str(await invoke())
        control["blocked"] = False
        assert "查询成功" in str(await invoke())
        assert control["model_calls"] == 2
        harness.close()

    async def run():
        path = str(tmp_path / "checkpoints.db")
        if method.startswith("a"):
            async with AsyncSqliteSaver.from_conn_string(path) as saver:
                await exercise(saver)
        else:
            with SqliteSaver.from_conn_string(path) as saver:
                await exercise(saver)

    asyncio.run(asyncio.wait_for(run(), timeout=10))


def test_same_thread_concurrency_preserves_both_turns_and_tool_protocol():
    harness, control = checkpoint_harness("retrieve")
    control["blocked"] = False

    def block_first(name, context):
        if name == "retrieve" and context.question == "查询第一份资料":
            raise GuardrailBlockError("policy")

    harness.lifecycle.on_before_skill(block_first, name="block-first", priority=0)

    async def second():
        return [event async for event in harness.astream("查询第二份资料", thread_id="shared")]

    async def run():
        first, last = await asyncio.gather(
            harness.ainvoke("查询第一份资料", thread_id="shared", mode="thinking"), second()
        )
        assert "安全策略拦截" in str(first)
        assert "查询成功" in str(last)
        state = await harness.graph.aget_state({"configurable": {"thread_id": "shared"}})
        assert state.next == ()
        assert (
            len(
                [
                    message
                    for message in state.values["messages"]
                    if isinstance(message, HumanMessage)
                ]
            )
            == 2
        )
        assert control["model_calls"] == 2

    asyncio.run(asyncio.wait_for(run(), timeout=10))
    harness.close()
