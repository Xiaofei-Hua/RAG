"""API lifecycle failures preserve discoverable retry state."""

from __future__ import annotations

import asyncio
import sys
import time
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest


@pytest.mark.parametrize("endpoint", ["/api/sessions/retry", "/api/chat/session/retry"])
def test_both_session_deletes_propagate_failure(client, endpoint):
    from api.routers import chat, sessions

    memory = SimpleNamespace(clear_session=AsyncMock(return_value=False))
    for dependency in (chat.get_session_memory, sessions.get_session_memory):
        client.app.dependency_overrides[dependency] = lambda: memory
    assert client.delete(endpoint).status_code == 503
    memory.clear_session.return_value = True
    assert client.delete(endpoint).json()["status"] == "success"


def test_session_list_partial_and_unavailable_are_observable(client):
    from api.routers import sessions

    result = SimpleNamespace(
        sessions=[{"session_id": "known", "message_count": None}],
        total=1,
        available=True,
        complete=False,
        degraded=True,
        backend="fallback",
    )
    memory = SimpleNamespace(read_session_list=AsyncMock(return_value=result))
    client.app.dependency_overrides[sessions.get_session_memory] = lambda: memory
    response = client.get("/api/sessions")
    assert response.status_code == 200
    assert response.json()["complete"] is False
    assert response.json()["sessions"][0]["message_count"] is None
    result.available = False
    assert client.get("/api/sessions").status_code == 503


def test_session_api_keeps_count_unknown_after_redis_client_setup_failure(
    client, monkeypatch, tmp_path
):
    from api.routers import chat, sessions
    from core.memory.redis_memory import RedisSessionMemory, _SQLiteStore

    redis_module = ModuleType("redis")
    redis_module.asyncio = SimpleNamespace(from_url=Mock(side_effect=ValueError("fixture")))
    monkeypatch.setitem(sys.modules, "redis", redis_module)
    monkeypatch.setitem(sys.modules, "redis.asyncio", redis_module.asyncio)
    sqlite = _SQLiteStore(str(tmp_path / "sessions.db"))
    memory = RedisSessionMemory(sqlite_store=sqlite)
    try:
        asyncio.run(sqlite.register_session("known"))
        for dependency in (chat.get_session_memory, sessions.get_session_memory):
            client.app.dependency_overrides[dependency] = lambda: memory
        response = client.get("/api/sessions")
        assert response.status_code == 200
        payload = response.json()
        assert payload["total"] == 1
        assert payload["complete"] is False and payload["degraded"] is True
        assert payload["sessions"][0]["message_count"] is None
        history = client.get("/api/chat/history/known")
        assert history.status_code == 200
        assert history.json()["complete"] is False
        assert history.json()["degraded"] is True
    finally:
        asyncio.run(memory.close())


@pytest.mark.parametrize(
    "failed_store", ["milvus", "bm25", "graph", "raptor", "visual", "registry"]
)
def test_document_delete_failure_keeps_registry_and_retry_succeeds(
    client, monkeypatch, failed_store
):
    from api.routers import documents as route

    registry = route.get_document_registry()
    registry_delete = registry.delete
    registry.put("retry", "manual.md", "indexed", 1, time.time(), 10, "hash")
    milvus = SimpleNamespace(delete_document_rows=Mock())
    bm25 = SimpleNamespace(remove_by_source=Mock())
    monkeypatch.setattr("documents.milvus_db.get_milvus_manager", lambda: milvus)
    monkeypatch.setattr("core.retrieval.bm25_retriever.get_bm25_retriever", lambda: bm25)
    cleanups = {}
    for kind in ("graph", "raptor", "visual"):
        cleanup = Mock(return_value=True)
        name = f"_remove_{kind}_if_" + ("enabled" if kind == "graph" else "present")
        monkeypatch.setattr(route, name, cleanup)
        cleanups[kind] = cleanup
    if failed_store == "milvus":
        milvus.delete_document_rows.side_effect = OSError("unavailable")
    elif failed_store == "bm25":
        bm25.remove_by_source.side_effect = OSError("unavailable")
    elif failed_store == "registry":
        monkeypatch.setattr(registry, "delete", Mock(side_effect=OSError("unavailable")))
    else:
        cleanups[failed_store].return_value = False
    assert client.delete("/api/documents/retry").status_code == 503
    assert registry.get("retry") is not None
    milvus.delete_document_rows.side_effect = None
    bm25.remove_by_source.side_effect = None
    for cleanup in cleanups.values():
        cleanup.return_value = True
    monkeypatch.setattr(registry, "delete", registry_delete)
    assert client.delete("/api/documents/retry").status_code == 200
    assert registry.get("retry") is None


@pytest.mark.parametrize("status", ["failed", "processing"])
def test_failed_and_orphaned_upload_retry_preserve_identity(client, monkeypatch, status):
    from api.routers import documents as route

    content = b"retry source document"
    registry = route.get_document_registry()
    registry.put(
        "stable-id", "manual.txt", status, 0, 1, len(content), route._compute_file_hash(content)
    )
    manager = SimpleNamespace(query=Mock(return_value=[]))
    monkeypatch.setattr("documents.milvus_db.get_milvus_manager", lambda: manager)

    def process(doc_id, path, filename, file_hash):
        registry.update_status(doc_id, "indexed", 1)

    monkeypatch.setattr(route, "_process_document", process)
    response = client.post("/api/documents/upload", files={"file": ("manual.txt", content)})
    assert response.status_code == 200
    assert response.json()["id"] == "stable-id"
    assert registry.count() == 1
    assert registry.get("stable-id")["status"] == "indexed"
    assert (
        client.post("/api/documents/upload", files={"file": ("manual.txt", content)}).status_code
        == 409
    )


def test_retry_defers_residual_cleanup_to_unified_ingestion(client, monkeypatch):
    from api.routers import documents as route

    content = b"retry index check"
    registry = route.get_document_registry()
    registry.put(
        "retry", "manual.txt", "failed", 0, 1, len(content), route._compute_file_hash(content)
    )
    cleanup = Mock(side_effect=OSError("unavailable"))
    manager = SimpleNamespace(
        query=Mock(side_effect=OSError("unavailable")), delete_document_rows=cleanup
    )
    monkeypatch.setattr("documents.milvus_db.get_milvus_manager", lambda: manager)
    response = client.post("/api/documents/upload", files={"file": ("manual.txt", content)})
    assert response.status_code == 200 and response.json()["id"] == "retry"
    assert cleanup.call_count == 1
    assert registry.get("retry")["status"] == "failed"
    assert client.get("/api/documents/retry/original").content == content


def test_upload_delete_retry_removes_all_hybrid_visibility(client, monkeypatch):
    from api.routers import documents as route
    from core.retrieval.bm25_retriever import BM25Retriever
    from core.retrieval.cache import get_retrieval_cache
    from core.retrieval.hybrid_retriever import HybridRetriever, HybridRetrieverConfig
    from documents.milvus_db import SearchResult

    stored = []

    class Dense:
        config = SimpleNamespace(uri="memory", collection_name="lifecycle-test")

        def query(self, **kwargs):
            return []

        def add_documents(self, documents):
            stored.extend(documents)
            return {
                "inserted": len(documents),
                "failed": 0,
                "total": len(documents),
                "write_outcome_unknown": False,
            }

        def search(self, query, top_k=5, **kwargs):
            return [
                SearchResult(id=i, text=doc.page_content, score=0.9, metadata=doc.metadata)
                for i, doc in enumerate(stored)
            ][:top_k]

        def verify_documents(self, docs):
            return all(doc in stored for doc in docs)

        def delete_document_rows(self, *args):
            stored.clear()

    dense, sparse = Dense(), BM25Retriever()
    retriever = HybridRetriever(
        dense_manager=dense,
        sparse_retriever=sparse,
        config=HybridRetrieverConfig(
            enable_native_sparse=False,
            enable_reranker=False,
            enable_mmr=False,
            enable_time_decay=False,
            enable_graph=False,
            enable_parallel=False,
        ),
    )
    monkeypatch.setenv("CONTEXTUAL_INDEX_ENABLED", "false")
    monkeypatch.setattr(route, "_split_documents", lambda documents: documents)
    monkeypatch.setattr(route, "_extract_graph_if_enabled", lambda *args: None)
    monkeypatch.setattr(route, "_build_raptor_if_enabled", lambda *args: None)
    monkeypatch.setattr("documents.milvus_db.get_milvus_manager", lambda: dense)
    monkeypatch.setattr("core.retrieval.bm25_retriever.get_bm25_retriever", lambda: sparse)
    monkeypatch.setattr("core.retrieval.hybrid_retriever.get_hybrid_retriever", lambda: retriever)
    for name in (
        "_remove_graph_if_enabled",
        "_remove_raptor_if_present",
        "_remove_visual_if_present",
    ):
        monkeypatch.setattr(route, name, lambda *args: True)
    get_retrieval_cache().clear()
    try:
        response = client.post(
            "/api/documents/upload", files={"file": ("visible.txt", b"quartz lifecycle contract")}
        )
        assert response.status_code == 200
        doc_id = response.json()["id"]
        assert client.get(f"/api/documents/{doc_id}").json()["status"] == "indexed"
        assert client.post("/api/retrieval", json={"query": "quartz"}).json()["results"]
        remove = sparse.remove_by_source
        monkeypatch.setattr(
            sparse, "remove_by_source", Mock(side_effect=OSError("sparse unavailable"))
        )
        assert client.delete(f"/api/documents/{doc_id}").status_code == 503
        assert client.get(f"/api/documents/{doc_id}").status_code == 200
        monkeypatch.setattr(sparse, "remove_by_source", remove)
        assert client.delete(f"/api/documents/{doc_id}").status_code == 200
        assert client.post("/api/retrieval", json={"query": "quartz"}).json()["results"] == []
    finally:
        retriever.close()
        get_retrieval_cache().clear()
