from __future__ import annotations

import gc

import pytest
from langchain_core.documents import Document


@pytest.mark.parametrize("endpoint", ["/health", "/api/admin/health"])
def test_uncached_retrieval_survives_real_health_lifecycle(client, monkeypatch, endpoint):
    from core.retrieval import hybrid_retriever
    from documents import milvus_db

    registry = set()

    class SDK:
        def __init__(self, uri, timeout, alias=None):
            self.alias = alias or uri
            registry.add(self.alias)

        def query(self):
            if self.alias not in registry:
                raise RuntimeError("connection removed by another manager")
            return [
                Document(page_content="owned connection evidence", metadata={"source": "fixture"})
            ]

        def close(self):
            registry.discard(self.alias)

    monkeypatch.setattr(milvus_db, "MilvusClient", SDK)
    monkeypatch.setattr(milvus_db, "get_milvus_manager", milvus_db.MilvusManager)

    def health(manager):
        manager.client.query()
        return {"connected": True, "embedding_compatible": True, "collection_exists": True}

    monkeypatch.setattr(milvus_db.MilvusManager, "health_check", health)
    retained = milvus_db.MilvusManager()

    class Retriever:
        async def aretrieve(self, query, top_k):
            return retained.client.query()

    monkeypatch.setattr(hybrid_retriever, "get_hybrid_retriever", Retriever)
    try:
        first = client.post("/api/retrieval", json={"query": "first uncached query", "top_k": 1})
        assert first.json()["total"] == 1
        assert client.get(endpoint).status_code == 200
        second = client.post(
            "/api/retrieval", json={"query": "different uncached query", "top_k": 1}
        )
        assert second.json()["total"] == 1
    finally:
        retained.close()
    assert not registry


def test_dense_route_releases_temporary_connection_owners(client, monkeypatch):
    from documents import milvus_db

    registry, created = set(), []

    class SDK:
        def __init__(self, uri, timeout, alias=None):
            self.alias = alias or uri
            created.append(self.alias)
            registry.add(self.alias)

        def close(self):
            registry.discard(self.alias)

    monkeypatch.setattr(milvus_db, "MilvusClient", SDK)
    monkeypatch.setattr(milvus_db, "get_milvus_manager", milvus_db.MilvusManager)

    def search(manager, query, top_k):
        assert manager.client.alias in registry
        return [Document(page_content=query, metadata={"source": "fixture"})]

    monkeypatch.setattr(milvus_db.MilvusManager, "search", search)
    for query in ["uncached alpha", "uncached bravo"]:
        response = client.post("/api/retrieval/dense", json={"query": query, "top_k": 1})
        assert response.status_code == 200
        assert response.json()["total"] == 1
    gc.collect()
    assert len(set(created)) == 2
    assert not registry


@pytest.mark.parametrize("endpoint", ["/health", "/api/admin/health"])
def test_failed_owned_connection_keeps_health_and_retrieval_degraded(client, monkeypatch, endpoint):
    from core.retrieval import hybrid_retriever
    from documents import milvus_db
    from scripts.configure_phm_component import normalize_retrieval

    attempts = []

    def unavailable(**kwargs):
        attempts.append(kwargs["alias"])
        raise RuntimeError("synthetic SDK connection failure")

    monkeypatch.setattr(milvus_db, "MilvusClient", unavailable)
    monkeypatch.setattr(milvus_db, "get_milvus_manager", milvus_db.MilvusManager)
    manager = milvus_db.MilvusManager()
    config = hybrid_retriever.HybridRetrieverConfig(
        enable_parallel=False,
        enable_sparse=False,
        enable_graph=False,
        enable_reranker=False,
        enable_mmr=False,
        enable_time_decay=False,
    )
    retriever = hybrid_retriever.HybridRetriever(dense_manager=manager, config=config)

    def dense(*args, **kwargs):
        return manager.client.query()

    monkeypatch.setattr(retriever, "_dense_retrieve", dense)
    monkeypatch.setattr(retriever, "_cache_get", lambda *args: None)
    monkeypatch.setattr(hybrid_retriever, "get_hybrid_retriever", lambda: retriever)
    try:
        health = client.get(endpoint)
        assert health.status_code == 200 and health.json()["status"] == "degraded"
        outcome = retriever.retrieve_with_info("uncached connection failure", top_k=1)
        assert not outcome.documents and outcome.execution.degraded
        response = client.post("/api/retrieval", json={"query": "another failed query", "top_k": 1})
        assert response.status_code == 200
        evidence = normalize_retrieval(response.json())
        assert evidence["retrieval_status"] == "empty_or_unavailable"
        assert evidence["score"] is None
        assert len(attempts) >= 3 and len(set(attempts)) == len(attempts)
        assert manager._client is None and manager._client_finalizer is None
    finally:
        retriever.close()
        manager.close()
