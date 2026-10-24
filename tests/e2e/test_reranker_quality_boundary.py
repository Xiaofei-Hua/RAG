"""HTTP retrieval and corrective decisions through the real scoring boundary."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest
from langchain_core.documents import Document


@pytest.mark.parametrize("failure", [False, True])
def test_http_model_replacement_cannot_serve_old_score(client, monkeypatch, failure):
    from core.retrieval import hybrid_retriever as hybrid
    from core.retrieval import reranker as module
    from core.retrieval.cache import get_retrieval_cache
    from core.retrieval.corrective import evaluate_evidence
    from core.retrieval.planner import safe_default_plan
    from core.retrieval.workflow import RetrievalWorkflow

    monkeypatch.setenv("RETRIEVAL_CACHE_ENABLED", "true")
    get_retrieval_cache().clear()
    reranker = module.Reranker()
    reranker._model = SimpleNamespace(predict=lambda pairs, **kw: [8.0] * len(pairs))
    monkeypatch.setattr(module, "get_reranker", lambda: reranker)
    retriever = hybrid.HybridRetriever(
        config=hybrid.HybridRetrieverConfig(
            enable_dense=True,
            enable_sparse=False,
            enable_graph=False,
            enable_parallel=False,
            enable_reranker=True,
            enable_mmr=False,
            enable_time_decay=False,
        )
    )
    monkeypatch.setattr(retriever, "_cache_backend_identity", lambda: "isolated-http-test")
    candidates = [
        Document(
            id="current",
            page_content="current evidence",
            metadata={
                "source": "current.md",
                "rerank_score": 9.0,
                "rerank_prob": 0.99,
            },
        )
    ]
    monkeypatch.setattr(
        retriever,
        "_dense_retrieve",
        lambda *a, **kw: [
            hybrid.RetrievalResult(candidates[0], 0.9, "dense", 1),
        ],
    )
    monkeypatch.setattr(hybrid, "get_hybrid_retriever", lambda: retriever)
    try:
        first = client.post("/api/retrieval", json={"query": "query", "top_k": 1})
        assert first.status_code == 200
        assert first.json()["results"][0]["rerank_score"] == 8.0
        reranker._model = SimpleNamespace(predict=lambda pairs, **kw: [] if failure else [-8.0])
        response = client.post("/api/retrieval", json={"query": "query", "top_k": 1})
        assert response.status_code == 200
        result = response.json()["results"][0]
        assert result["rerank_score"] == (None if failure else -8.0)
        assert result["rerank_applied"] is (not failure)
        assert result["source"] == "current.md"
        documents = retriever.retrieve("query", top_k=1)
        decision = evaluate_evidence(documents, safe_default_plan(), retry_index=1)
        assert decision.state.value == "weak"
        assert decision.degraded is failure
        assert (decision.max_relevance is None) is failure
        plan = replace(safe_default_plan(1), retry_budget=0, expand_parents=False, use_mmr=False)
        workflow = RetrievalWorkflow(retriever, SimpleNamespace(plan=lambda *a, **kw: plan))
        outcome = workflow.retrieve("query", final_k=1)
        assert outcome.state.value == "weak"
        assert outcome.should_generate is False
    finally:
        retriever.close()
        get_retrieval_cache().clear()
