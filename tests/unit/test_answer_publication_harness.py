"""Graph boundary, concurrency and lifecycle ordering without external services."""

import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage
from langgraph.graph import END, START, StateGraph

from agent.context.state import AgentState
from agent.guardrails.manager import GuardrailBlockError
from agent.harness.orchestrator import AgentHarness, HarnessConfig
from agent.skills.base import BaseSkill, SkillResult


def build_harness():
    executed = []
    harness = AgentHarness(config=HarnessConfig(use_memory=False, session_id="static-session"))

    class Stub(BaseSkill):
        def __init__(self, name):
            super().__init__()
            self.name = name

        def execute(self, context):
            executed.append((self.name, context.session_id, context.thread_id))
            if self.name == "generate":
                return SkillResult(
                    messages=[
                        AIMessage(
                            content=f"{context.question} 联系 user@example.com。",
                            id=context.thread_id,
                            additional_kwargs={"confidence": 0.4},
                        )
                    ],
                    state_updates={
                        "shared_state": {
                            "grounding_assessment": {
                                "raw_score": 0.0,
                                "total": 1,
                                "judged": 1,
                                "unknown": 0,
                                "coverage": 1.0,
                                "degraded": False,
                            }
                        }
                    },
                )
            return SkillResult(next_action="generate")

        async def aexecute(self, context):
            return self.execute(context)

    graph = StateGraph(AgentState)
    graph.add_node("retrieve", harness._skill_to_node("retrieve", Stub("retrieve")))
    graph.add_node("generate", harness._skill_to_node("generate", Stub("generate")))
    graph.add_edge(START, "retrieve")
    graph.add_conditional_edges(
        "retrieve", harness._skill_to_conditional("grade", Stub("grade")), {"generate": "generate"}
    )
    graph.add_edge("generate", END)
    harness._graph = graph.compile()
    return harness, executed


@pytest.mark.parametrize("stage", ["retrieve", "grade", "generate"])
@pytest.mark.parametrize("mode", ["values", "updates", "custom", ["updates", "custom"]])
def test_sync_policy_block_stops_successor_and_preserves_stream_shape(stage, mode):
    harness, executed = build_harness()

    def block(name, _context):
        if name == stage:
            raise GuardrailBlockError("synthetic policy")

    harness.lifecycle.on_before_skill(block, name="block", priority=0)
    result = harness.invoke("查询资料", mode="thinking")
    assert "安全策略拦截" in result["messages"][-1].content
    assert not any(name == "generate" for name, *_ in executed)
    events = list(harness.stream("查询资料", stream_mode=mode))
    assert "安全策略拦截" in str(events)
    assert "user@example.com" not in str(events)
    if isinstance(mode, list):
        assert all(isinstance(event, tuple) and event[0] in mode for event in events)
    else:
        assert all(isinstance(event, dict) for event in events)
    assert "raw_score" not in str(events[-1])
    harness.close()


@pytest.mark.parametrize("mode", ["messages", "debug", ["updates", "messages"]])
@pytest.mark.parametrize("asynchronous", [False, True])
def test_public_stream_rejects_internal_modes_before_model_runs(mode, asynchronous):
    harness, executed = build_harness()

    async def collect():
        return [event async for event in harness.astream("查询资料", stream_mode=mode)]

    with pytest.raises(ValueError, match="Public streams"):
        asyncio.run(collect()) if asynchronous else list(
            harness.stream("查询资料", stream_mode=mode)
        )
    assert not executed
    harness.close()


def test_missing_receipt_is_replaced_before_persistence(monkeypatch):
    harness, _ = build_harness()
    monkeypatch.setattr(harness._guardrails, "create_after_hook", lambda: lambda *_args: None)
    persisted = []
    harness.lifecycle.on_after_skill(
        lambda name, _ctx, result: persisted.append(result.messages[-1].content)
        if name == "generate"
        else None,
        name="persist",
    )
    result = harness.invoke("查询资料", mode="thinking")
    assert persisted == [result["messages"][-1].content]
    assert "user@example.com" not in str(result) + str(persisted)
    assert result["shared_state"]["answer_validation"]["degraded"] is True
    assert result["messages"][-1].additional_kwargs["confidence"] is None
    harness.close()


def test_concurrent_escalations_use_runtime_session_and_preserve_fields(monkeypatch):
    from agent.feedback.lifecycle import create_escalation_hook
    from agent.feedback.types import EscalationLevel

    harness, executed = build_harness()
    store = Mock()
    monkeypatch.setattr(
        "agent.feedback.lifecycle.get_escalation_manager",
        lambda: SimpleNamespace(
            assess_confidence=lambda _meta: EscalationLevel.CRITICAL, create_escalation=store
        ),
    )
    harness.lifecycle.on_after_skill(create_escalation_hook(), name="escalation")
    forbidden = Mock(side_effect=AssertionError("result assessment must prevent second judge"))
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.check_grounding", forbidden)

    async def run():
        return await asyncio.wait_for(
            asyncio.gather(
                harness.ainvoke("查询甲资料", thread_id="request-a", mode="thinking"),
                harness.ainvoke("查询乙资料", thread_id="request-b", mode="thinking"),
            ),
            timeout=5,
        )

    results = asyncio.run(run())
    assert {call.kwargs["session_id"] for call in store.call_args_list} == {
        "request-a",
        "request-b",
    }
    for suffix, result in zip(("a", "b"), results, strict=True):
        message = result["messages"][-1]
        assert message.id == f"request-{suffix}"
        assert message.additional_kwargs["confidence"] == 0.4
        assert result["shared_state"]["answer_validation"]["grounding"]["raw_score"] == 0.0
        assert "user@example.com" not in message.content
    assert all(
        session == thread and session.startswith("request-") for _name, session, thread in executed
    )
    assert harness._config.session_id == "static-session"
    forbidden.assert_not_called()
    harness.close()


def test_guardrail_construction_failure_blocks_before_model_or_tools(monkeypatch):
    monkeypatch.setattr(
        "agent.guardrails.manager.InputGuardrail.__init__",
        Mock(side_effect=ValueError("private initialization")),
    )
    harness, executed = build_harness()
    result = harness.invoke("查询资料", mode="thinking")
    assert "安全策略拦截" in result["messages"][-1].content
    assert result["shared_state"]["answer_validation"]["degraded"] is True
    assert "private initialization" not in str(result)
    assert not executed
    harness.close()


@pytest.mark.parametrize("asynchronous", [False, True])
def test_generate_wrapper_without_graph_runtime_returns_checked_answer(asynchronous):
    class Draft(BaseSkill):
        def execute(self, context):
            return SkillResult(messages=[AIMessage(content="联系 user@example.com。")])

        async def aexecute(self, context):
            return self.execute(context)

    harness = AgentHarness(config=HarnessConfig(use_memory=False))
    node = harness._skill_to_node("generate", Draft())
    state = {"messages": [], "shared_state": {}}
    try:
        result = asyncio.run(node.ainvoke(state)) if asynchronous else node.invoke(state)
        assert "user@example.com" not in result["messages"][-1].content
        assert result["shared_state"]["answer_validation"]["action"] == "sanitize"
    finally:
        harness.close()
