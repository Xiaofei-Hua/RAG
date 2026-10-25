import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableLambda

from agent.skills.agent.skill import AgentSkill
from agent.skills.base import SkillContext
from core.intent.classifier import IntentClassifier, IntentClassifierConfig, IntentResult


def make_agent():
    agent = AgentSkill(
        tools=[
            SimpleNamespace(name=name) for name in ("rag_retrieve", "calculator", "unit_convert")
        ]
    )
    response = AIMessage(
        content="",
        tool_calls=[{"id": "legacy", "name": "rag_retrieve", "args": {"query": "legacy"}}],
    )
    agent._invoke_model = Mock(return_value=response)
    agent._ainvoke_model = AsyncMock(return_value=response)
    return agent


def context(query="甲设备的保养周期是多少？", plan="甲设备 保养周期"):
    return SkillContext(
        messages=[HumanMessage(content=query)],
        shared_state={
            "intent": "rag_query",
            "intent_confidence": 0.9,
            "intent_retrieval_only": True,
            "intent_retrieval_query": plan,
        },
    )


@pytest.mark.parametrize("asynchronous", [False, True])
def test_joint_plan_keeps_retrieval_query_and_original_question(monkeypatch, asynchronous):
    monkeypatch.setenv("RAG_QUERY_PLANNING_ENABLED", "true")
    agent, ctx = make_agent(), context()
    result = asyncio.run(agent.aexecute(ctx)) if asynchronous else agent.execute(ctx)
    assert result.messages[0].tool_calls[0]["args"] == {"query": "甲设备 保养周期"}
    assert ctx.question == "甲设备的保养周期是多少？"
    assert result.metadata["query_plan_applied"] is True
    agent._invoke_model.assert_not_called()
    agent._ainvoke_model.assert_not_called()


@pytest.mark.parametrize(
    "boundary",
    [
        "missing",
        "empty",
        "malformed",
        "oversized",
        "uncertain",
        "memory",
        "history",
        "rewrite",
        "off",
    ],
)
@pytest.mark.parametrize("asynchronous", [False, True])
def test_ineligible_joint_plan_falls_back_even_with_old_shortcut(
    monkeypatch, boundary, asynchronous
):
    monkeypatch.setenv("RAG_QUERY_PLANNING_ENABLED", "true")
    monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", "true")
    agent, ctx = make_agent(), context()
    if boundary in {"missing", "empty", "malformed", "oversized"}:
        ctx.shared_state["intent_retrieval_query"] = {
            "missing": None,
            "empty": " ",
            "malformed": {"query": "x"},
            "oversized": "x" * 2001,
        }[boundary]
    elif boundary == "uncertain":
        ctx.shared_state["intent_retrieval_only"] = None
    elif boundary == "memory":
        ctx.shared_state["relevant_memories"] = [{"content": "已有相关记忆"}]
    elif boundary == "history":
        ctx.shared_state["conversation_history"] = [{"role": "user", "content": "上一轮"}]
    elif boundary == "rewrite":
        ctx.rewrite_count = 1
    else:
        monkeypatch.setenv("RAG_QUERY_PLANNING_ENABLED", "false")
        monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", "false")
    result = asyncio.run(agent.aexecute(ctx)) if asynchronous else agent.execute(ctx)
    assert result.messages[0].tool_calls[0]["id"] == "legacy"


def test_query_plan_is_request_local_and_cleared(monkeypatch):
    from agent.harness.orchestrator import _build_request_shared_state

    monkeypatch.setenv("RAG_QUERY_PLANNING_ENABLED", "true")
    agent = make_agent()

    async def run():
        return await asyncio.wait_for(
            asyncio.gather(
                agent.aexecute(context("甲", "甲计划")), agent.aexecute(context("乙", "乙计划"))
            ),
            5,
        )

    calls = [item.messages[0].tool_calls[0] for item in asyncio.run(run())]
    assert [item["args"]["query"] for item in calls] == ["甲计划", "乙计划"]
    assert calls[0]["id"] != calls[1]["id"]
    assert _build_request_shared_state()["intent_retrieval_query"] is None
    assert (
        _build_request_shared_state({"intent_retrieval_query": "本轮"})["intent_retrieval_query"]
        == "本轮"
    )


def test_query_plan_prompt_and_optional_output_golden(monkeypatch):
    from core.prompts.domain_profile import DomainProfile

    golden = json.loads((Path(__file__).parents[1] / "fixtures/intent_query_plan.json").read_text())
    assert DomainProfile.general().prompts["intent_query_plan"] == golden["instruction"]
    for row in golden["outputs"]:
        result = IntentResult(intent="rag_query", retrieval_query=row["value"])
        assert result.retrieval_query == row["expected"]
    seen = []

    def invoke(prompt):
        seen.append(prompt.to_string())
        return IntentResult(
            intent="rag_query", retrieval_only=True, retrieval_query="甲设备 保养周期"
        )

    model = SimpleNamespace(with_structured_output=lambda *a, **kw: RunnableLambda(invoke))
    monkeypatch.setenv("RAG_QUERY_PLANNING_ENABLED", "true")
    result = IntentClassifier(model).classify("甲设备的保养周期是多少？")
    assert result.retrieval_query == "甲设备 保养周期"
    assert len(seen) == 1
    assert "retrieval_query" in seen[0]
    assert "不得编造" in seen[0]


@pytest.mark.parametrize("asynchronous", [False, True])
def test_classifier_unavailability_is_not_zero_or_general_chat(asynchronous):
    classifier = IntentClassifier(None, IntentClassifierConfig(max_retries=0))
    classifier._chain = SimpleNamespace(
        invoke=Mock(side_effect=ValueError("invalid output")),
        ainvoke=AsyncMock(side_effect=ValueError("invalid output")),
    )
    result = (
        asyncio.run(classifier.aclassify("甲设备的保养周期是多少？"))
        if asynchronous
        else classifier.classify("甲设备的保养周期是多少？")
    )
    assert result.confidence is None
    assert result.force_rag is True


def test_joint_planning_remains_opt_in_after_quality_regression(monkeypatch):
    monkeypatch.delenv("RAG_QUERY_PLANNING_ENABLED", raising=False)
    monkeypatch.delenv("RAG_DIRECT_RETRIEVAL_ENABLED", raising=False)
    result = make_agent().execute(context())
    assert result.messages[0].tool_calls[0]["id"] == "legacy"
