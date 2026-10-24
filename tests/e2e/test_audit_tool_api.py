"""Real chat routing exercises tool execution and bounded evidence without models."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage


@pytest.fixture
def tool_chat(client, monkeypatch):
    import agent.harness as harness_module
    from agent.harness.orchestrator import AgentHarness, HarnessConfig
    from agent.mcp.tools_registry import ExternalAPIToolsServer, UtilityToolsServer

    monkeypatch.setattr(
        "agent.mcp.tools_registry.get_extra_servers",
        lambda: [
            UtilityToolsServer(),
            ExternalAPIToolsServer(),
        ],
    )
    harness = AgentHarness(llm=MagicMock(), config=HarnessConfig(use_memory=False))
    harness.register_defaults()
    calls, contexts, documents = [], [], []
    harness.registry.get("agent")._bound_model = SimpleNamespace(
        ainvoke=AsyncMock(
            side_effect=lambda *_args, **_kwargs: AIMessage(
                content="",
                tool_calls=list(calls),
            )
        ),
    )
    harness.registry.get("retrieve")._workflow = SimpleNamespace(
        aretrieve=AsyncMock(
            side_effect=lambda *_args, **_kwargs: SimpleNamespace(
                documents=documents,
                diagnostics={"state": "accept", "should_generate": True},
            )
        ),
    )
    grade = harness.registry.get("grade")
    monkeypatch.setattr(grade, "_agrade", AsyncMock(return_value=True))
    generate = harness.registry.get("generate")
    monkeypatch.setattr(generate, "_agrounding_faithfulness", AsyncMock(return_value=None))

    async def astream(values):
        contexts.append(values["context"])
        yield "已依据本次证据回答。"

    generate._chain = SimpleNamespace(astream=astream)
    monkeypatch.setattr(harness_module, "get_agent_harness", lambda: harness)
    yield SimpleNamespace(client=client, calls=calls, contexts=contexts, documents=documents)
    harness.close()


@pytest.mark.parametrize("expression,successful", [("2+2", True), ("1/0", False)])
def test_chat_api_exposes_only_successful_tool_evidence(tool_chat, expression, successful):
    tool_chat.calls.append({"name": "calculator", "args": {"expression": expression}, "id": "calc"})
    response = tool_chat.client.post(
        "/api/chat", json={"message": "查询计算结果", "mode": "thinking"}
    )
    assert response.status_code == 200
    data = response.json()
    assert bool(tool_chat.contexts) is successful
    if successful:
        assert data["sources"][0]["source"] == "tool:calculator"
        assert data["sources"][0]["score"] is None
    else:
        assert data["sources"] == []
        assert "计算错误" not in data["response"]


def test_chat_api_http_rebinding_never_sends_a_request(tool_chat, monkeypatch):
    import socket

    from agent.mcp.tools_registry import ExternalAPIToolsServer

    events = []

    class Socket:
        def setsockopt(self, *_args):
            pass

        def getpeername(self):
            return ("127.0.0.1", 80)

        def sendall(self, _data):
            events.append("request")

        def close(self):
            events.append("close")

    monkeypatch.setattr(ExternalAPIToolsServer, "_ssf_blocked", lambda _url: None)
    monkeypatch.setattr(
        ExternalAPIToolsServer, "_resolve_public_ips", lambda _host: ({"93.184.216.34"}, None)
    )
    monkeypatch.setattr(socket, "create_connection", lambda *_args, **_kwargs: Socket())
    tool_chat.calls.append(
        {"name": "http_get", "args": {"url": "http://public.example/", "timeout": 1}, "id": "http"}
    )
    response = tool_chat.client.post(
        "/api/chat", json={"message": "查询 HTTP 资料", "mode": "thinking"}
    )
    assert response.status_code == 200
    assert "request" not in events and "close" in events
    assert response.json()["sources"] == []
    assert not tool_chat.contexts


def test_chat_api_oversized_parent_falls_back_to_child(tool_chat, monkeypatch):
    monkeypatch.setattr(
        "documents.parent_store.get_parent_store",
        lambda: SimpleNamespace(
            get_many=lambda _ids: {"parent": {"content": "长" * 3500}},
        ),
    )
    tool_chat.documents.append(
        Document(
            page_content="压力限制为99 MPa。",
            metadata={
                "source": "manual.md",
                "title": "Limits",
                "chunk_id": "child",
                "parent_id": "parent",
                "rerank_applied": True,
                "rerank_score": 5.0,
            },
        )
    )
    tool_chat.calls.append({"name": "rag_retrieve", "args": {"query": "压力限制"}, "id": "rag"})
    response = tool_chat.client.post(
        "/api/chat", json={"message": "查询压力限制", "mode": "thinking"}
    )
    assert response.status_code == 200
    assert tool_chat.contexts and "压力限制为99 MPa。" in tool_chat.contexts[0]
    assert "长" * 3500 not in tool_chat.contexts[0]
    assert response.json()["sources"][0]["source"] == "manual.md"
