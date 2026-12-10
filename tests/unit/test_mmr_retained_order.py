from dataclasses import replace
from types import SimpleNamespace

import pytest
from langchain_core.documents import Document

from core.retrieval.hybrid_retriever import HybridRetriever
from core.retrieval.planner import RetrievalPlanner
from core.retrieval.workflow import RetrievalWorkflow


@pytest.mark.parametrize(
    "variant", ["unique", "tie", "same_parent", "wide", "direct", "multivariant", "missing"]
)
def test_shared_final_order_only_skips_redundant_mmr(monkeypatch, variant):
    backend = HybridRetriever()
    docs = [
        Document(page_content=name, metadata={"parent_id": name, "grade_score": 0.9 - i / 10})
        for i, name in enumerate("ABC")
    ]
    if variant == "tie":
        docs[1].metadata["grade_score"] = docs[0].metadata["grade_score"]
    if variant == "same_parent":
        docs[1].metadata["parent_id"] = "A"
    if variant == "missing":
        docs[1].metadata.pop("grade_score")
    k = 2 if variant == "wide" else 3
    plan = replace(
        RetrievalPlanner().plan("寄件截止时间是几点？", final_k=k),
        rerank_k=3,
        selection_k=3,
        query_transform="multi_query" if variant == "multivariant" else None,
    )
    workflow = RetrievalWorkflow(backend, SimpleNamespace(plan=lambda *a, **kw: plan))
    monkeypatch.setattr(
        workflow,
        "_transformed_queries",
        lambda q, p: [q, q + " other"] if p.query_transform else [q],
    )
    calls = []
    monkeypatch.setattr(backend, "_cached_request", lambda *a: (None, None))
    monkeypatch.setattr(backend, "_parallel_retrieve", lambda *a: ([], [], []))
    monkeypatch.setattr(backend, "_fused_candidates", lambda *a: docs)
    monkeypatch.setattr(backend, "_rerank", lambda q, d, k: d)
    monkeypatch.setattr(backend, "_colbert_rerank", lambda d, k: d)

    def diversify(query, documents, top_k):
        calls.append(len(documents))
        return [documents[0], documents[2], documents[1]]

    monkeypatch.setattr(backend, "_mmr", diversify)
    try:
        if variant == "direct":
            result = backend.retrieve("普通问题", top_k=k, plan=plan)
            assert [d.page_content for d in result] == ["A", "C", "B"]
        else:
            result = workflow.retrieve("普通问题", final_k=k, include_corrections=False)
            if variant == "unique":
                assert [d.page_content for d in result.documents] == ["A", "B", "C"]
        assert bool(calls) is (variant != "unique")
    finally:
        backend.close()
