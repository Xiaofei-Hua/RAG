"""Document ingestion and cache identity regression through the real API."""

from types import SimpleNamespace


def test_uploaded_documents_remain_isolated_between_cached_collections(client, monkeypatch):
    import api.routers.documents as documents_router
    import core.retrieval.bm25_retriever as bm25_module
    import core.retrieval.hybrid_retriever as hybrid_module
    import documents.milvus_db as milvus_module
    from core.retrieval.bm25_retriever import BM25Retriever
    from core.retrieval.cache import get_retrieval_cache
    from core.retrieval.hybrid_retriever import HybridRetriever, HybridRetrieverConfig
    from documents.milvus_db import SearchResult

    class Manager:
        def __init__(self, collection):
            self.config = SimpleNamespace(collection_name=collection, uri="memory", dense_dim=2)
            self._embedding_fn = SimpleNamespace(model_name="fixture", dimension=2)
            self.documents = []
            self.bm25 = BM25Retriever()

        def add_documents(self, documents):
            self.documents.extend(documents)
            return {
                "inserted": len(documents),
                "failed": 0,
                "total": len(documents),
                "write_outcome_unknown": False,
            }

        def delete_document_rows(self, identity, sources):
            self.documents[:] = [
                d for d in self.documents if d.metadata.get("document_id") != identity
            ]

        def verify_documents(self, docs):
            return all(doc in self.documents for doc in docs)

        def iter_raw_documents(self):
            return iter([{**doc.metadata, "text": doc.page_content} for doc in self.documents])

        def query(self, filter_expr, output_fields=None, limit=100):
            field = "file_hash" if "file_hash" in filter_expr else "source"
            value = filter_expr.split('"')[1] if '"' in filter_expr else ""
            return [
                {field: document.metadata.get(field, "")}
                for document in self.documents
                if document.metadata.get(field) == value
            ][:limit]

        def search(self, query, top_k=10, filter_expr=None):
            return [
                SearchResult(
                    id=index + 1,
                    text=document.page_content,
                    score=0.9,
                    metadata={**document.metadata, "score": 0.9},
                )
                for index, document in enumerate(self.documents[:top_k])
                if query in document.page_content
            ]

        def close(self):
            pass

    managers = [Manager("collection-a"), Manager("collection-b")]
    active = [0]
    retrievers = [
        HybridRetriever(
            dense_manager=manager,
            sparse_retriever=manager.bm25,
            config=HybridRetrieverConfig(
                enable_native_sparse=False,
                enable_reranker=False,
                enable_mmr=False,
                enable_time_decay=False,
                enable_graph=False,
            ),
        )
        for manager in managers
    ]
    monkeypatch.setattr(documents_router, "GRAPH_RAG_ENABLED", False)
    monkeypatch.setenv("RAPTOR_ENABLED", "false")
    monkeypatch.setenv("COLPALI_ENABLED", "false")
    monkeypatch.setenv("CONTEXTUAL_INDEX_ENABLED", "false")
    monkeypatch.setenv("RETRIEVAL_CACHE_ENABLED", "true")
    monkeypatch.setattr(milvus_module, "get_milvus_manager", lambda: managers[active[0]])
    monkeypatch.setattr(bm25_module, "get_bm25_retriever", lambda: managers[active[0]].bm25)
    monkeypatch.setattr(hybrid_module, "get_hybrid_retriever", lambda: retrievers[active[0]])
    get_retrieval_cache().clear()
    try:
        for index in range(2):
            active[0] = index
            response = client.post(
                "/api/documents/upload",
                files={
                    "file": (
                        f"collection-{index}.md",
                        f"# Runtime audit\n\nauditidentity collection {index} evidence.".encode(),
                        "text/markdown",
                    )
                },
            )
            assert response.status_code == 200
            detail = client.get(f"/api/documents/{response.json()['id']}")
            assert detail.json()["status"] == "indexed"
        for index in range(2):
            active[0] = index
            response = client.post("/api/retrieval", json={"query": "auditidentity", "top_k": 2})
            assert response.status_code == 200
            assert response.json()["results"]
            assert {item["source"] for item in response.json()["results"]} == {
                f"collection-{index}.md"
            }
    finally:
        for retriever in retrievers:
            retriever.close()
        get_retrieval_cache().clear()
