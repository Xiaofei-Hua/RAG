"""Exercise the public retrieval entry point with a batch of separately scoped calls."""

import asyncio
from collections import Counter
from types import SimpleNamespace

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage

from agent.skills.base import SkillContext
from agent.skills.retrieve.skill import RetrieveSkill
from core.retrieval import evidence


class Workflow:
    def __init__(self):
        self.calls = []

    def retrieve(self, query, *, filter_expr, final_k, include_corrections):
        self.calls.append((query, filter_expr, final_k, include_corrections))
        return SimpleNamespace(
            documents=[
                Document(
                    page_content=f"{query} {index}",
                    metadata={"source": query, "grade_score": 0.75} if index else {"score": 64},
                )
                for index in range(final_k)
            ],
            diagnostics={"state": "accept", "should_generate": True},
        )

    async def aretrieve(self, *args, **kwargs):
        return self.retrieve(*args, **kwargs)


def batch():
    calls = [
        {"name": "rag_retrieve", "args": {"query": query, "top_k": k}, "id": query}
        for query, k in [("lemma", 1), ("定理", 3)]
    ]
    return SkillContext(
        messages=[HumanMessage(content="查两份资料"), AIMessage(content="", tool_calls=calls)],
        shared_state={"filter_expr": 'source == "math"'},
    )


@pytest.mark.parametrize("asynchronous", [False, True])
def test_per_call_limits_receipts_and_materialization(monkeypatch, asynchronous):
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    monkeypatch.setenv("FEEDBACK_CORRECTIONS_ENABLED", "false")
    context = batch()
    skill = RetrieveSkill()
    skill._workflow = workflow = Workflow()
    counts = Counter()

    def count(cls, name):
        original = getattr(cls, name)

        def counted(*args, **kwargs):
            counts[name] += 1
            return original(*args, **kwargs)

        monkeypatch.setattr(cls, name, counted)

    count(RetrieveSkill, "__init__")
    count(AIMessage, "model_copy")
    count(evidence, "document_to_evidence")
    count(evidence, "evidence_to_document")
    result = asyncio.run(skill.aexecute(context)) if asynchronous else skill.execute(context)
    assert workflow.calls == [
        ("lemma", 'source == "math"', 1, False),
        ("定理", 'source == "math"', 3, False),
    ]
    assert [message.tool_call_id for message in result.messages] == ["lemma", "定理"]
    shared = result.state_updates["shared_state"]
    assert [row["score"] for row in shared["retrieval_evidence"]] == [None, None, 0.75, 0.75]
    assert shared["retrieval_diagnostics"]["tool_call_count"] == 2
    assert counts["__init__"] == counts["model_copy"] == 0
    assert counts["document_to_evidence"] <= 2 * len(shared["retrieval_evidence"])
    assert counts["evidence_to_document"] <= len(shared["retrieval_evidence"])


def test_bounded_metadata_and_raw_tool_text(monkeypatch):
    monkeypatch.setenv("FEEDBACK_CORRECTIONS_ENABLED", "false")
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    raw = Document(
        page_content="x" * 4000 + " still visible in the original tool receipt",
        metadata={**{str(index): index for index in range(63)}, "grade_score": 0.75},
    )
    skill = RetrieveSkill()
    skill._workflow = SimpleNamespace(
        retrieve=lambda *_args, **_kwargs: SimpleNamespace(
            documents=[raw], diagnostics={"state": "accept", "should_generate": True}
        )
    )
    result = skill.execute(batch())
    assert all(raw.page_content in message.content for message in result.messages)
    for item in result.state_updates["shared_state"]["retrieval_evidence"]:
        assert item["content"] == "x" * 4000
        assert item["degraded"] is True
        assert item["score"] == 0.75
        assert item["metadata"] == raw.metadata


@pytest.mark.anyio
async def test_individual_mcp_scopes_transforms_and_ids(monkeypatch):
    from unittest.mock import AsyncMock

    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    context = batch()
    context.shared_state["query_transform"] = "multi_query"
    del context.shared_state["filter_expr"]
    first, second = context.messages[-1].tool_calls
    first["args"].update(filter_expr='  source == "A"  ', transform="hyde")
    second["args"].update(filter_expr="  ")
    mcp = SimpleNamespace(call_tool=AsyncMock(return_value={"documents": []}))
    result = await RetrieveSkill(mcp_client=mcp).aexecute(context)
    assert [m.tool_call_id for m in result.messages] == [first["id"], second["id"]]
    params = [call.args[1] for call in mcp.call_tool.await_args_list]
    assert [p["filter_expr"] for p in params] == ['source == "A"', None]
    assert [p["transform"] for p in params] == ["hyde", "multi_query"]
    assert [p["top_k"] for p in params] == [1, 3]
    assert "filter_expr" not in context.shared_state
