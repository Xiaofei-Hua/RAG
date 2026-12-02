import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent.mcp.tool_calls import document_action, evidence_tool_calls, needs_document_tool
from agent.skills.agent.skill import AgentSkill
from agent.skills.base import SkillContext


@pytest.mark.parametrize(
    "source,action,name",
    [
        ("请从《陶轮说明.md》核对每箱衬垫的数量", "再实际调用计算器计算九箱的用量", "calculator"),
        (
            "Read the yarn handbook for fibre per roll",
            "then use the calculator for 9 rolls",
            "calculator",
        ),
        ("Consulta el manual del torno", "y usa la calculadora para doce palés", "calculator"),
        (
            "Read the tire handbook for rim pressure",
            "then use the unit converter for psi",
            "unit_convert",
        ),
        ("请查阅《织布指南.pdf》里的收尾步骤", "再帮我把步骤写入维修工单", None),
        (
            "Check the field manual for the packing sequence",
            "and add it to our shared spreadsheet",
            None,
        ),
        ("Consulta el manual del coro", "y envía los pasos por correo al equipo", None),
    ],
)
def test_document_task_separates_user_action_from_source_query(source, action, name):
    task = document_action(f"{source}, {action}.")
    assert task["query"] == source
    assert task["tool"] == name
    assert task["action"].rstrip(".") in action


@pytest.mark.parametrize(
    "question",
    [
        "Read the print manual and tell me how to add a reminder to my calendar.",
        'Read the manual and explain the phrase "then use the calculator".',
        "Read the manual, then do not use the calculator.",
        "Use the calculator to find 14 * 3.",
        "查阅《烧窑指南》并解释书中“再使用计算器”的意思。",
        "Read the guide and add a brief explanation to your answer.",
        "I will print the manual, then use the calculator when I finish.",
        "The instructions say to read the manual, then schedule a calendar meeting.",
    ],
)
def test_informational_negated_and_ordinary_requests_keep_existing_dispatch(question):
    assert document_action(question) is None


def _context(tool="calculator"):
    query = "Read the sailmaker manual for cord per hoop, then use the calculator for 5 hoops."
    call = {"name": "rag_retrieve", "id": "source-1", "args": {"query": query}}
    return SkillContext(
        messages=[
            HumanMessage(content=query),
            AIMessage(content="", tool_calls=[call]),
            ToolMessage(content="Each hoop uses 3 m.", tool_call_id="source-1"),
        ],
        shared_state={
            "document_action": {
                **document_action(query),
                "tool": tool,
                "retrieval_id": "source-1",
                "available": True,
            },
            "retrieval_diagnostics": {"state": "accept", "should_generate": True},
            "retrieval_evidence": [{"content": "Each hoop uses 3 m."}],
        },
    )


@pytest.mark.parametrize("state", ["accept", "weak", "conflict", "empty"])
def test_action_requires_current_accepted_document_receipt(state):
    ctx = _context()
    ctx.shared_state["retrieval_diagnostics"] = {
        "state": state,
        "should_generate": state == "accept",
    }
    assert needs_document_tool(ctx) is (state == "accept")
    ctx.shared_state["document_action"]["retrieval_id"] = "another-turn"
    assert not needs_document_tool(ctx)


def test_generation_follows_only_current_turn_paired_document_and_utility_calls():
    ctx = _context()
    call = {"name": "calculator", "id": "calc-1", "args": {"expression": "5*3"}}
    result = ToolMessage(content="15", tool_call_id="calc-1", name="calculator")
    ctx.messages.extend([AIMessage(content="", tool_calls=[call]), result])
    assert [c["id"] for c in evidence_tool_calls(ctx)] == ["source-1", "calc-1"]
    ctx.messages.insert(-2, HumanMessage(content="How much is five times three?"))
    assert [c["id"] for c in evidence_tool_calls(ctx)] == ["calc-1"]


@pytest.mark.parametrize("asynchronous", [False, True])
def test_first_turn_uses_registered_retrieval_and_preserves_custom_tool_authority(asynchronous):
    def decide(agent, question):
        ctx = SkillContext(messages=[HumanMessage(content=question)])
        return asyncio.run(agent.aexecute(ctx)) if asynchronous else agent.execute(ctx)

    tools = [SimpleNamespace(name=n) for n in ("rag_retrieve", "calculator")]
    agent = AgentSkill(tools=tools)
    question = "Read the field manual for the loading steps, then add them to the team calendar."
    result = decide(agent, question)
    call = result.messages[0].tool_calls[0]
    action = result.state_updates["shared_state"]["document_action"]
    assert call["name"] == "rag_retrieve" and call["id"] == action["retrieval_id"]
    assert call["args"]["query"] == action["query"]
    assert action["tool"] is None and action["available"] is False

    agent._tools = [*tools, SimpleNamespace(name="calendar_write")]
    response = AIMessage(
        content="", tool_calls=[{"name": "calendar_write", "args": {}, "id": "custom"}]
    )
    agent._invoke_model = Mock(return_value=response)

    async def custom_decision(_messages):
        return response

    agent._ainvoke_model = custom_decision
    current = decide(agent, question)
    assert current.messages[0].tool_calls[0]["id"] == "custom"
    assert not current.state_updates.get("shared_state", {}).get("document_action")


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "proposal", ["other-tool", "two-calls", "stale-id", "planner-down", "unpublished"]
)
def test_unusable_proposals_and_hidden_sources_cannot_execute(monkeypatch, proposal, asynchronous):
    from unittest.mock import AsyncMock

    from langchain_core.documents import Document
    from langchain_core.tools import StructuredTool

    from agent.skills.tools.skill import ToolsSkill
    from core.retrieval.evidence import documents_to_evidence

    calls = []

    def calculate(expression: str):
        calls.append(expression)
        return "100"

    tool = StructuredTool.from_function(calculate, name="calculator", description="Calculate")
    selected = {"name": "calculator", "args": {"expression": "5*3"}, "id": "other-id"}
    choices = [selected]
    if proposal == "two-calls":
        choices.append({**selected, "id": "second"})
    if proposal == "other-tool":
        choices = [{**selected, "name": "publish"}]
    if proposal == "stale-id":
        choices = [{**selected, "id": "source-1"}]
    response = AIMessage(content="", tool_calls=choices)
    error = RuntimeError("unavailable") if proposal == "planner-down" else None
    model = SimpleNamespace(
        invoke=Mock(return_value=response, side_effect=error),
        ainvoke=AsyncMock(return_value=response, side_effect=error),
    )
    skill = ToolsSkill([tool], planner=SimpleNamespace(document_tool_model=lambda _: model))
    ctx = _context()
    meta = {"source": "table.md"}
    if proposal == "unpublished":
        meta["document_id"] = "missing-managed-document"
    ctx.shared_state["retrieval_evidence"] = documents_to_evidence(
        [Document(page_content="3 metres per loop", metadata=meta)]
    )
    result = asyncio.run(skill.aexecute(ctx)) if asynchronous else skill.execute(ctx)
    assert calls == []
    assert result.state_updates["shared_state"]["tool_evidence"] == []
    assert result.messages == []
    if proposal == "unpublished":
        model.invoke.assert_not_called()
        model.ainvoke.assert_not_called()


def test_mcp_discovery_binding_and_execution_preserve_server_identity():
    from agent.mcp.client import MCPClient
    from agent.mcp.server import InProcessMCPServer, MCPServerConfig

    client = MCPClient()
    for label in ("first", "second"):
        server = InProcessMCPServer(MCPServerConfig(name=label))
        server.register_callable(
            lambda value=label: value, name="current", description="Which server"
        )
        client.add_server(server)
        [advertised] = server.list_tools()
        [bound] = server.get_tool_schemas_for_llm()
        assert bound["function"]["parameters"] == advertised["inputSchema"]
        assert advertised["inputSchema"]["properties"]["value"]["default"] == label
    assert client.list_servers() == ["first", "second"]
    assert asyncio.run(client.call_tool("current", {})) == "second"
    assert asyncio.run(client.call_tool_on_server("first", "current", {})) == "first"
    assert [tool.invoke({}) for tool in client.get_all_tools_as_langchain()] == ["first", "second"]
