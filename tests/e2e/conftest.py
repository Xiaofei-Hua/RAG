"""Shared HTTP fixtures that use the real graph and isolated model responses."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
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
    yield SimpleNamespace(
        client=client, harness=harness, calls=calls, contexts=contexts, documents=documents
    )
    harness.close()
