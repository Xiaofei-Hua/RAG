import asyncio
import json
from pathlib import Path

import pytest

from core.retrieval.planner import QueryType, RetrievalPlanner


def test_natural_comparison_golden(monkeypatch):
    monkeypatch.setenv("RETRIEVAL_COMPARISON_FACETS_ENABLED", "true")
    cases = json.loads(
        (Path(__file__).parents[1] / "fixtures/natural_comparison_plans.json").read_text()
    )
    for query, expected in cases.items():
        plan = RetrievalPlanner().plan(query, final_k=4)
        assert plan.query_type is QueryType.COMPARISON
        assert list(plan.facets) == expected
        assert plan.final_k == 4
        assert plan.retry_budget == 1


@pytest.mark.parametrize(
    "query",
    [
        "Are Ada and Ben both?",
        "Who was born earlier, Ada or Ben or Cal?",
        "Who was born first, Ada Vale, Ben Rowe, or Cal Dane?",
        "Who was born earlier, Ada, Ben or Cal?",
        "Which is farther west, Cedar County, Oregon or Lake Vale?",
        "What studio produced both Ada and?",
        "Tell me about Ada and Ben",
        "Are Arts and Crafts and Vela both journals?",
    ],
)
def test_ambiguous_comparison_preserves_original_plan(monkeypatch, query):
    monkeypatch.delenv("RETRIEVAL_COMPARISON_FACETS_ENABLED", raising=False)
    before = RetrievalPlanner().plan(query)
    monkeypatch.setenv("RETRIEVAL_COMPARISON_FACETS_ENABLED", "true")
    assert RetrievalPlanner().plan(query) == before


def test_explicit_visual_route_is_not_replaced(monkeypatch):
    monkeypatch.setenv("RETRIEVAL_COMPARISON_FACETS_ENABLED", "true")
    assert (
        RetrievalPlanner().plan("Which chart is higher, Ada or Ben?").query_type is QueryType.VISUAL
    )


@pytest.mark.parametrize("asynchronous", [False, True])
def test_unknown_comparison_facet_preserves_scope(monkeypatch, asynchronous):
    from langchain_core.documents import Document

    from core.retrieval.workflow import RetrievalWorkflow

    monkeypatch.setenv("RETRIEVAL_COMPARISON_FACETS_ENABLED", "true")
    calls = []
    scope = 'source == "allowed.txt"'

    class Retriever:
        def retrieve(self, query, filter_expr=None, **kwargs):
            calls.append((query, filter_expr))
            return [
                Document(
                    page_content=query,
                    metadata={
                        "source": "allowed.txt",
                        "rerank_probability": 0.95 if query.startswith("Ada") else None,
                    },
                )
            ]

        async def aretrieve(self, *args, **kwargs):
            return self.retrieve(*args, **kwargs)

    workflow = RetrievalWorkflow(retriever=Retriever())
    query = "Who was born earlier, Ada Vale or Ben Rowe?"
    kwargs = {"filter_expr": scope, "include_corrections": False}
    result = (
        asyncio.run(workflow.aretrieve(query, **kwargs))
        if asynchronous
        else workflow.retrieve(query, **kwargs)
    )
    assert not result.should_generate
    assert result.degraded is True
    assert len(result.diagnostics["facet_coverage"]["required"]) == 2
    assert len(result.diagnostics["facet_coverage"]["unknown"]) == 1
    assert 2 <= len(calls) <= 4
    assert all(value == scope for _, value in calls)
    unknown = [
        record
        for doc in result.documents
        for record in doc.metadata["facet_support"]
        if record["score"] is None
    ]
    assert unknown
