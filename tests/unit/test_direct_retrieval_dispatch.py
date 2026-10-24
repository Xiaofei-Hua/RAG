import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agent.skills.agent.skill import AgentSkill, AgentSkillConfig
from agent.skills.base import SkillContext


def context(query="查询甲设备维护周期"):
    return SkillContext(
        messages=[HumanMessage(content=query)],
        shared_state={"intent": "rag_query", "intent_confidence": 0.9},
    )


def skill(names=("rag_retrieve", "rag_search_dense", "rag_search_sparse")):
    result = AgentSkill(tools=[SimpleNamespace(name=name) for name in names])
    response = AIMessage(
        content="",
        tool_calls=[{"id": "model-call", "name": "rag_retrieve", "args": {"query": "model"}}],
    )
    result._invoke_model = Mock(return_value=response)
    result._ainvoke_model = AsyncMock(return_value=response)
    return result


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "names", [("rag_retrieve", "rag_search_dense", "rag_search_sparse"), ("rag_retriever",)]
)
def test_direct_dispatch_preserves_query_without_model(monkeypatch, asynchronous, names):
    monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", "true")
    agent, ctx = skill(names), context()
    result = asyncio.run(agent.aexecute(ctx)) if asynchronous else agent.execute(ctx)
    call = result.messages[0].tool_calls[0]
    assert call["args"] == {"query": ctx.question}
    assert call["name"] == names[0]
    assert result.metadata["direct_retrieval"] is True
    agent._invoke_model.assert_not_called()
    agent._ainvoke_model.assert_not_called()


@pytest.mark.parametrize(
    "boundary",
    [
        "off",
        "history",
        "messages",
        "rewrite",
        "intent",
        "prompt",
        "extra_tool",
        "dense_only",
        None,
        0.0,
        float("nan"),
        float("inf"),
        True,
    ],
)
@pytest.mark.parametrize("asynchronous", [False, True])
def test_uncertain_or_nonstandard_requests_keep_model(monkeypatch, boundary, asynchronous):
    monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", "true")
    agent, ctx = skill(), context()
    if boundary == "off":
        monkeypatch.delenv("RAG_DIRECT_RETRIEVAL_ENABLED")
    elif boundary == "history":
        ctx.shared_state["conversation_history"] = [{"role": "user", "content": "前一轮"}]
    elif boundary == "messages":
        ctx.messages.insert(0, AIMessage(content="已有历史"))
    elif boundary == "rewrite":
        ctx.rewrite_count = 1
    elif boundary == "intent":
        ctx.shared_state["intent"] = "system_cmd"
    elif boundary == "prompt":
        agent._skill_config = AgentSkillConfig(system_prompt="自定义工具策略")
    elif boundary == "extra_tool":
        agent._tools.append(SimpleNamespace(name="weather_lookup"))
    elif boundary == "dense_only":
        agent._tools = [SimpleNamespace(name="rag_search_dense")]
    else:
        ctx.shared_state["intent_confidence"] = boundary
    result = asyncio.run(agent.aexecute(ctx)) if asynchronous else agent.execute(ctx)
    assert result.messages[0].tool_calls[0]["id"] == "model-call"


def test_tool_discovery_failure_falls_back(monkeypatch):
    monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", "true")
    agent = skill()
    monkeypatch.setattr(
        AgentSkill, "tools", property(lambda _: (_ for _ in ()).throw(ValueError()))
    )
    assert agent.execute(context()).messages[0].tool_calls[0]["id"] == "model-call"


def test_concurrent_direct_calls_are_request_local(monkeypatch):
    monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", "true")
    agent = skill()

    async def run():
        return await asyncio.wait_for(
            asyncio.gather(agent.aexecute(context("甲")), agent.aexecute(context("乙"))), 5
        )

    calls = [r.messages[0].tool_calls[0] for r in asyncio.run(run())]
    assert [c["args"]["query"] for c in calls] == ["甲", "乙"]
    assert len({c["id"] for c in calls}) == 2


@pytest.mark.parametrize("decision", [True, False, None, "true", "false", 1])
def test_default_utilities_require_explicit_retrieval_only(monkeypatch, decision):
    monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", "true")
    agent = skill(
        ("rag_retrieve", "rag_search_dense", "rag_search_sparse", "calculator", "unit_convert")
    )
    ctx = context()
    ctx.shared_state["intent_retrieval_only"] = decision
    result = agent.execute(ctx)
    assert (result.metadata.get("direct_retrieval") is True) is (decision is True)
    assert agent._invoke_model.call_count == (0 if decision is True else 1)
