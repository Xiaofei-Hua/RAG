"""Regression contracts for audited HTTP, evidence, and tool boundaries."""

from __future__ import annotations

import io
import json
import socket
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent.mcp.tools_registry import ExternalAPIToolsServer
from agent.skills.base import SkillContext
from agent.skills.generate.skill import GenerateSkill
from agent.skills.retrieve.skill import RetrieveSkill
from core.retrieval.evidence import documents_to_evidence, prepare_evidence


def _http_socket(monkeypatch, *, peer="93.184.216.34", body=b"PUBLIC", status=200):
    events = []

    class FakeSocket:
        def setsockopt(self, *_args):
            pass

        def getpeername(self):
            events.append("peer")
            if peer is None:
                raise OSError("no peer")
            return (peer, 80, 0, 0) if ":" in peer else (peer, 80)

        def sendall(self, _data):
            events.append("request")

        def makefile(self, *_args):
            return io.BytesIO(
                f"HTTP/1.0 {status} OK\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body
            )

        def close(self):
            events.append("close")

    monkeypatch.setattr(socket, "create_connection", lambda *_args, **_kwargs: FakeSocket())
    monkeypatch.setattr(ExternalAPIToolsServer, "_ssf_blocked", lambda _url: None)
    monkeypatch.setattr(
        ExternalAPIToolsServer,
        "_resolve_public_ips",
        lambda _host: ({"93.184.216.34", "2606:4700:4700::1111"}, None),
    )
    return events


@pytest.mark.parametrize("peer", ["127.0.0.1", "10.0.0.1", None])
def test_http_rejects_unverified_peer_before_sending(monkeypatch, peer):
    events = _http_socket(monkeypatch, peer=peer, body=b"INTERNAL_FIXTURE")
    result = ExternalAPIToolsServer.http_get("http://public.example/document")
    assert "INTERNAL_FIXTURE" not in result
    assert "request" not in events
    assert "peer" in events
    assert "close" in events


@pytest.mark.parametrize("peer", ["93.184.216.34", "2606:4700:4700::1111"])
def test_http_validates_before_http10_closes_socket(monkeypatch, peer):
    events = _http_socket(monkeypatch, peer=peer)
    assert ExternalAPIToolsServer.http_get("http://public.example/document") == "PUBLIC"
    assert events.index("peer") < events.index("request") < events.index("close")


def test_http_rejects_oversized_body(monkeypatch):
    _http_socket(monkeypatch, body=b"x" * (1024 * 1024 + 1))
    result = ExternalAPIToolsServer.http_get("http://public.example/document")
    assert result.startswith("错误")
    assert "上限" in result


def test_http_does_not_follow_redirect(monkeypatch):
    events = _http_socket(monkeypatch, status=302)
    result = ExternalAPIToolsServer.http_get("http://public.example/document")
    assert "重定向" in result
    assert events.count("request") == 1


def _expanded(monkeypatch):
    from documents import parent_store

    child = Document(
        page_content="压力限制为99 MPa。",
        metadata={
            "source": "manual.md",
            "title": "Limits",
            "chunk_id": "child-1",
            "parent_id": "parent-1",
            "rerank_score": 5.0,
            "rerank_applied": True,
        },
    )
    monkeypatch.setattr(
        parent_store,
        "get_parent_store",
        lambda: SimpleNamespace(get_many=lambda _ids: {"parent-1": {"content": "长" * 3500}}),
    )
    return RetrieveSkill._maybe_expand_parents(SkillContext(), [child])


def test_parent_over_budget_keeps_child_with_original_identity(monkeypatch):
    evidence = documents_to_evidence(_expanded(monkeypatch))
    prepared = prepare_evidence(evidence, token_budget=2048)
    golden = json.loads((Path(__file__).parents[1] / "fixtures/audit_evidence.json").read_text())
    assert prepared["contexts"] == golden["contexts"]
    assert prepared["sources"] == golden["sources"]
    assert prepared["evidence"][0]["metadata"]["chunk_id"] == golden["chunk_id"]
    assert prepared["truncated"] is True
    assert prepared["scores"][0] > 0.99


def test_parent_generation_uses_same_child_kept_set(monkeypatch):
    evidence = documents_to_evidence(_expanded(monkeypatch))
    skill = GenerateSkill(llm=MagicMock())
    seen = []
    monkeypatch.setattr(
        skill, "_invoke_with_reasoning", lambda q, c: (seen.append(c) or "99 MPa", "")
    )
    monkeypatch.setattr(skill, "_grounding_faithfulness", lambda *_args: None)
    result = skill.execute(
        SkillContext(
            messages=[HumanMessage(content="压力限制是多少？")],
            shared_state={"retrieval_evidence": evidence},
        )
    )
    assert len(seen) == 1
    kept = result.state_updates["shared_state"]["generation_evidence"]
    assert kept[0]["content"] == "压力限制为99 MPa。"
    assert kept[0]["content"] in seen[0]


def test_budget_empty_is_not_reported_as_empty_knowledge():
    evidence = documents_to_evidence([Document(page_content="长" * 4000)])
    result = GenerateSkill(llm=MagicMock()).execute(
        SkillContext(
            messages=[HumanMessage(content="summarize")],
            shared_state={"retrieval_evidence": evidence},
        )
    )
    assert "预算" in result.messages[0].content
    assert "暂无" not in result.messages[0].content
    assert result.state_updates["shared_state"]["generation_evidence"] == []


@pytest.mark.parametrize("asynchronous", [False, True])
def test_grade_reads_all_structured_evidence(monkeypatch, asynchronous):
    import asyncio

    from agent.skills.grade.skill import GradeSkill

    grade = GradeSkill(llm=MagicMock())
    seen = []

    def check(_q, text):
        seen.append(text)
        return True

    monkeypatch.setattr(grade, "_grade", check)
    monkeypatch.setattr(grade, "_agrade", AsyncMock(side_effect=check))
    context = SkillContext(
        messages=[
            HumanMessage(content="both"),
            ToolMessage(content="Only second", tool_call_id="b"),
        ],
        shared_state={
            "retrieval_evidence": documents_to_evidence(
                [
                    Document(page_content="First evidence"),
                    Document(page_content="Second evidence"),
                ]
            )
        },
    )
    asyncio.run(grade.aexecute(context)) if asynchronous else grade.execute(context)
    assert "First evidence" in seen[0] and "Second evidence" in seen[0]


def test_mcp_roundtrip_preserves_only_evidence_metadata():
    from agent.mcp.retrieval_server import MCPRetrievalServer

    doc = Document(
        page_content="Known",
        metadata={
            "source": "manual.md",
            "chunk_id": "chunk-1",
            "parent_id": "parent-1",
            "rerank_applied": True,
            "rerank_score": 5.0,
            "embedding": [1, 2],
            "private_extension": "must not leave this process",
        },
    )
    payload = MCPRetrievalServer._format_documents([doc])
    restored = RetrieveSkill._raw_to_documents(payload)
    assert documents_to_evidence(restored)[0]["score"] == documents_to_evidence([doc])[0]["score"]
    assert restored[0].metadata["chunk_id"] == "chunk-1"
    assert "embedding" not in json.dumps(payload)
    assert "private_extension" not in json.dumps(payload)
    unknown = RetrieveSkill._raw_to_documents([{"content": "Unknown", "score": None}])
    assert documents_to_evidence(unknown)[0]["score"] is None


def _tool_harness(monkeypatch, calls, *, retrieval_state="accept"):
    from agent.harness.orchestrator import AgentHarness, HarnessConfig

    harness = AgentHarness(llm=MagicMock(), config=HarnessConfig(use_memory=False))
    harness.register_defaults()
    agent = harness.registry.get("agent")
    agent._bound_model = SimpleNamespace(
        invoke=lambda *_args, **_kwargs: AIMessage(content="", tool_calls=calls),
        ainvoke=AsyncMock(return_value=AIMessage(content="", tool_calls=calls)),
    )
    queries = []

    def retrieve(query, **kwargs):
        queries.append((query, kwargs))
        return SimpleNamespace(
            documents=[
                Document(
                    page_content=f"Known {query}",
                    metadata={"source": "manual.md", "rerank_score": 5.0},
                )
            ],
            diagnostics={"state": retrieval_state, "should_generate": retrieval_state == "accept"},
        )

    harness.registry.get("retrieve")._workflow = SimpleNamespace(
        retrieve=retrieve,
        aretrieve=AsyncMock(side_effect=retrieve),
    )
    grade = harness.registry.get("grade")
    monkeypatch.setattr(grade, "_grade", lambda *_args: True)
    monkeypatch.setattr(grade, "_agrade", AsyncMock(return_value=True))
    generate = harness.registry.get("generate")
    generated_contexts = []
    monkeypatch.setattr(
        generate, "_invoke_with_reasoning", lambda q, c: (generated_contexts.append(c) or "4", "")
    )
    monkeypatch.setattr(generate, "_grounding_faithfulness", lambda *_args: None)
    monkeypatch.setattr(generate, "_agrounding_faithfulness", AsyncMock(return_value=None))

    async def astream(values):
        generated_contexts.append(values["context"])
        yield "4"

    generate._chain = SimpleNamespace(astream=astream)
    return harness, queries, generated_contexts


@pytest.mark.parametrize("asynchronous", [False, True])
def test_default_graph_executes_calculator_and_generates(monkeypatch, asynchronous):
    import asyncio

    calls = [{"name": "calculator", "args": {"expression": "2+2"}, "id": "calc-1"}]
    harness, queries, contexts = _tool_harness(monkeypatch, calls)
    state = {
        "messages": [HumanMessage(content="2+2")],
        "shared_state": {"retrieval_diagnostics": {"state": "weak", "should_generate": False}},
    }
    result = (
        asyncio.run(harness.graph.ainvoke(state)) if asynchronous else harness.graph.invoke(state)
    )
    messages = [m for m in result["messages"] if isinstance(m, ToolMessage)]
    assert [(m.tool_call_id, m.content) for m in messages] == [("calc-1", "4")]
    assert not queries
    assert contexts and "4" in contexts[0]
    assert result["messages"][-1].content.splitlines()[0] == "4"
    assert "仅供参考" in result["messages"][-1].content
    assert result["shared_state"]["answer_validation"]["action"] == "sanitize"
    assert result["shared_state"]["generation_evidence"][0]["score"] is None


def test_mixed_tools_pair_every_call_and_keep_each_query(monkeypatch):
    calls = [
        {"name": "calculator", "args": {"expression": "2+2"}, "id": "calc-1"},
        {"name": "rag_retrieve", "args": {"query": "first", "top_k": 100}, "id": "rag-1"},
        {"name": "rag_retrieve", "args": {"query": "second", "top_k": 1}, "id": "rag-2"},
    ]
    harness, queries, contexts = _tool_harness(monkeypatch, calls)
    result = harness.graph.invoke({"messages": [HumanMessage(content="mixed")], "shared_state": {}})
    tools = [m for m in result["messages"] if isinstance(m, ToolMessage)]
    assert {m.tool_call_id for m in tools} == {"calc-1", "rag-1", "rag-2"}
    assert [q for q, _ in queries] == ["first", "second"]
    assert [kw["final_k"] for _, kw in queries] == [4, 1]
    assert "Known first" in contexts[0] and "Known second" in contexts[0]
    assert "calculator" in contexts[0] and "4" in contexts[0]


def test_tool_filter_cannot_remove_request_scope(monkeypatch):
    calls = [
        {
            "name": "rag_retrieve",
            "args": {"query": "first", "filter_expr": 'source == "B"'},
            "id": "rag-1",
        }
    ]
    harness, queries, contexts = _tool_harness(monkeypatch, calls)
    result = harness.graph.invoke(
        {
            "messages": [HumanMessage(content="scope")],
            "shared_state": {"filter_expr": 'source == "A"'},
            "rewrite_count": 3,
            "max_rewrites": 3,
        }
    )
    assert not queries
    assert not contexts
    assert len([m for m in result["messages"] if isinstance(m, ToolMessage)]) == 1


def test_successful_tool_does_not_override_weak_retrieval(monkeypatch):
    calls = [
        {"name": "calculator", "args": {"expression": "2+2"}, "id": "calc-1"},
        {"name": "rag_retrieve", "args": {"query": "unknown"}, "id": "rag-1"},
    ]
    harness, _, contexts = _tool_harness(monkeypatch, calls, retrieval_state="weak")
    result = harness.graph.invoke({"messages": [HumanMessage(content="mixed")], "shared_state": {}})
    assert not contexts
    assert result["messages"][-1].additional_kwargs["refused"] is True


def test_calculator_failure_is_not_generation_evidence(monkeypatch):
    calls = [{"name": "calculator", "args": {"expression": "1/0"}, "id": "bad-calc"}]
    harness, queries, contexts = _tool_harness(monkeypatch, calls)
    result = harness.graph.invoke({"messages": [HumanMessage(content="1/0")], "shared_state": {}})
    assert not contexts and not queries
    assert result["shared_state"]["tool_evidence"] == []
    tool = next(m for m in result["messages"] if isinstance(m, ToolMessage))
    assert tool.status == "error"


def test_custom_tool_content_is_not_classified_by_error_keyword():
    from langchain_core.tools import StructuredTool

    from agent.skills.tools.skill import ToolsSkill

    tool = StructuredTool.from_function(
        lambda: "错误处理文档中的合法事实", name="read_document", description="Read"
    )
    result = ToolsSkill([tool]).execute(
        SkillContext(
            messages=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {"name": "read_document", "args": {}, "id": "doc-1"},
                    ],
                )
            ]
        )
    )
    assert (
        result.state_updates["shared_state"]["tool_evidence"][0]["content"]
        == "错误处理文档中的合法事实"
    )


def test_duplicate_tool_ids_are_rejected_without_retrieval(monkeypatch):
    call = {"name": "rag_retrieve", "args": {"query": "repeat"}, "id": "duplicate"}
    harness, queries, contexts = _tool_harness(monkeypatch, [dict(call) for _ in range(10)])
    result = harness.graph.invoke(
        {"messages": [HumanMessage(content="repeat")], "shared_state": {}}
    )
    assert not queries and not contexts
    assert result["shared_state"]["retrieval_evidence"] == []


@pytest.mark.parametrize("name", ["rag_search_dense", "rag_search_sparse"])
def test_filtered_special_tool_cannot_backfill_memories(monkeypatch, name):
    calls = [{"name": name, "args": {"query": "scoped"}, "id": "scope-1"}]
    harness, _, contexts = _tool_harness(monkeypatch, calls)
    result = harness.graph.invoke(
        {
            "messages": [HumanMessage(content="scope")],
            "shared_state": {
                "filter_expr": 'source == "allowed.md"',
                "relevant_memories": [{"content": "unscoped memory"}],
            },
        }
    )
    assert not contexts
    assert result["shared_state"]["retrieval_evidence"] == []
    assert next(m for m in result["messages"] if isinstance(m, ToolMessage)).status == "error"


def test_single_harness_keeps_concurrent_tool_evidence_separate(monkeypatch):
    import asyncio

    harness, _, _ = _tool_harness(monkeypatch, [])

    async def decide(messages):
        question = next(m.content for m in reversed(messages) if isinstance(m, HumanMessage))
        expression = "2+2" if "first" in question else "3+3"
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "calculator",
                    "args": {"expression": expression},
                    "id": question,
                }
            ],
        )

    harness.registry.get("agent")._bound_model.ainvoke = decide

    async def run():
        return await asyncio.wait_for(
            asyncio.gather(
                harness.ainvoke("first", mode="thinking", thread_id="first"),
                harness.ainvoke("second", mode="thinking", thread_id="second"),
            ),
            timeout=5,
        )

    results = asyncio.run(run())
    assert [r["shared_state"]["generation_evidence"][0]["content"] for r in results] == ["4", "6"]
    assert [
        r["shared_state"]["generation_evidence"][0]["metadata"]["tool_call_id"] for r in results
    ] == ["first", "second"]


def test_fresh_request_clears_producer_owned_retrieval_diagnostics():
    from agent.harness.orchestrator import _build_request_shared_state

    fresh = _build_request_shared_state(
        {
            "retrieval_diagnostics": {
                "state": "weak",
                "should_generate": False,
            }
        }
    )
    assert fresh["retrieval_diagnostics"] is None


@pytest.mark.parametrize("asynchronous", [False, True])
def test_legacy_retrieval_clears_previous_workflow_diagnostics(monkeypatch, asynchronous):
    import asyncio

    calls = [{"name": "rag_search_dense", "args": {"query": "current"}, "id": "dense-2"}]
    harness, _, contexts = _tool_harness(monkeypatch, calls)
    monkeypatch.setattr(
        RetrieveSkill,
        "_special_retrieval",
        lambda *_args: [
            Document(
                page_content="Current evidence",
                metadata={"source": "current.md", "rerank_score": 5.0},
            )
        ],
    )
    state = {
        "messages": [HumanMessage(content="current")],
        "shared_state": {
            "retrieval_diagnostics": {"state": "weak", "should_generate": False},
        },
    }
    result = (
        asyncio.run(harness.graph.ainvoke(state)) if asynchronous else harness.graph.invoke(state)
    )
    assert contexts and "Current evidence" in contexts[0]
    assert result["shared_state"]["retrieval_diagnostics"] is None


@pytest.mark.parametrize("asynchronous", [False, True])
def test_combined_retrieval_calls_cannot_hide_version_conflicts(monkeypatch, asynchronous):
    import asyncio

    calls = [
        {"name": "rag_retrieve", "args": {"query": revision}, "id": revision}
        for revision in ("v1", "v2")
    ]
    harness, _, contexts = _tool_harness(monkeypatch, calls)

    def retrieve(query, **_kwargs):
        return SimpleNamespace(
            documents=[
                Document(
                    page_content=f"Limit {query}",
                    metadata={
                        "source": f"manual-{query}.md",
                        "document_family": "limits",
                        "status": "active",
                        "revision": query,
                        "applicability": "same-model",
                        "authority": "official",
                    },
                )
            ],
            diagnostics={"state": "accept", "should_generate": True},
        )

    harness.registry.get("retrieve")._workflow = SimpleNamespace(
        retrieve=retrieve,
        aretrieve=AsyncMock(side_effect=retrieve),
    )
    state = {"messages": [HumanMessage(content="limits")], "shared_state": {}}
    result = (
        asyncio.run(harness.graph.ainvoke(state)) if asynchronous else harness.graph.invoke(state)
    )
    assert not contexts
    assert result["shared_state"]["retrieval_diagnostics"]["state"] == "conflict"
    assert result["shared_state"]["retrieval_diagnostics"]["should_generate"] is False


def test_mcp_roundtrip_preserves_fields_used_by_version_conflict_gate():
    from agent.mcp.retrieval_server import MCPRetrievalServer
    from core.retrieval.authority import structured_version_conflict

    documents = [
        Document(
            page_content=f"Limit {revision}",
            metadata={
                "source": f"manual-{revision}.md",
                "document_family": "limits",
                "status": "active",
                "revision": revision,
                "applicability": "same-model",
                "authority": "official",
                "rerank_probability": 0.9,
            },
        )
        for revision in ("v1", "v2")
    ]
    restored = RetrieveSkill._raw_to_documents(MCPRetrievalServer._format_documents(documents))
    assert structured_version_conflict(restored)
    assert restored[0].metadata["rerank_probability"] == 0.9


def test_registered_tool_schemas_resolve_postponed_numeric_annotations():
    external = {tool["name"]: tool for tool in ExternalAPIToolsServer().list_tools()}
    assert external["http_get"]["inputSchema"]["properties"]["timeout"]["type"] == "integer"


def test_langchain_http_tool_accepts_explicit_numeric_timeout(monkeypatch):
    events = _http_socket(monkeypatch)
    tool = ExternalAPIToolsServer().get_tools_as_langchain()[0]
    result = tool.invoke({"url": "http://public.example/document", "timeout": 1})
    assert result == "PUBLIC"
    assert "request" in events
