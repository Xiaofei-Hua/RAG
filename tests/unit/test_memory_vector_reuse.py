"""Memory embedding reuse, validation and concurrent SQL revalidation."""

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from agent.memory.store import MemoryStore
from agent.memory.types import MemoryEntry, MemoryQuery, MemoryType


class Embedding:
    model_path = "local-test"

    def __init__(self):
        self.batches = []
        self.queries = []

    def embed_documents(self, texts):
        self.batches.append(list(texts))
        return [[1.0, float(len(t))] for t in texts]

    def embed_query(self, text):
        self.queries.append(text)
        return [1.0, 1.0]


@pytest.fixture
def memory(tmp_path, monkeypatch):
    emb = Embedding()
    monkeypatch.setattr("models.embedding_models.get_local_embeddings", lambda: emb)
    store = MemoryStore(str(tmp_path / "memory.db"))
    yield store, emb
    store.close()


def test_documents_reused_but_queries_not_cached_and_changes_invalidate(memory):
    store, emb = memory
    store.store(MemoryEntry(id="a", content="alpha"))
    store.store(MemoryEntry(id="b", content="alpha"))
    query = MemoryQuery(query="query")
    assert len(store.retrieve(query)) == 2
    store.retrieve(query)
    assert emb.batches == [["alpha"]]
    assert emb.queries == ["query", "query"]
    store.update("b", {"content": "beta"})
    store.retrieve(query)
    assert emb.batches[-1] == ["beta"]
    emb.model_path = "changed-model"
    store.retrieve(query)
    assert emb.batches[-1] == ["alpha", "beta"]


@pytest.mark.parametrize(
    "bad", [[], [[1, 2]], [[0, 0], [1, 2]], [[float("nan"), 2], [1, 2]], [[1, 2, 3], [1, 2, 3]]]
)
def test_invalid_batch_is_unavailable_and_recovers_without_poisoning(memory, monkeypatch, bad):
    store, emb = memory
    store.store(MemoryEntry(id="a", content="query"))
    store.store(MemoryEntry(id="b", content="other"))
    original = emb.embed_documents
    monkeypatch.setattr(emb, "embed_documents", lambda _texts: bad)
    query = MemoryQuery(query="query")
    assert store.retrieve_semantic(query) is None
    assert [e.id for e in store.retrieve(query)] == ["a"]
    monkeypatch.setattr(emb, "embed_documents", original)
    assert len(store.retrieve(query)) == 2
    assert emb.batches == [["query", "other"]]


def test_cache_capacity_and_instance_identity():
    from agent.memory.vector_cache import MemoryVectorCache

    cache = MemoryVectorCache(max_entries=2)
    first, second = Embedding(), Embedding()
    assert cache.similarities(first, ["a", "bb", "ccc"], "q").shape == (3,)
    assert len(cache) == 2
    cache.similarities(first, ["bb", "ccc"], "q")
    assert len(first.batches) == 1
    cache.similarities(second, ["bb", "ccc"], "q")
    assert second.batches == [["bb", "ccc"]]


@pytest.mark.parametrize("bad", [[], [0, 0], [float("nan"), 1], [1, 2, 3]])
def test_invalid_query_clears_warm_cache(memory, monkeypatch, bad):
    store, emb = memory
    store.store(MemoryEntry(id="a", content="alpha"))
    query = MemoryQuery(query="q")
    assert store.retrieve_semantic(query)
    original = emb.embed_query
    monkeypatch.setattr(emb, "embed_query", lambda _q: bad)
    assert store.retrieve_semantic(query) is None
    monkeypatch.setattr(emb, "embed_query", original)
    assert store.retrieve_semantic(query)
    assert emb.batches == [["alpha"], ["alpha"]]


def test_bge_outer_factory_reuses_direct_instance(monkeypatch):
    from models import bge_m3_embeddings as bge
    from models import embedding_models as models

    monkeypatch.setattr(bge, "_instance", None)
    monkeypatch.setattr(models, "_instance", None)
    monkeypatch.setattr("models.flagembedding_dependency.require_flagembedding", lambda **_kw: None)
    made = []

    def construct(**_kwargs):
        made.append(Embedding())
        return made[-1]

    monkeypatch.setattr(bge, "BGEM3Embeddings", construct)
    monkeypatch.setattr(models, "_resolve_provider", lambda: "local")
    monkeypatch.setattr(models, "_get_local_embeddings", lambda: bge.get_bge_m3_embeddings("test"))
    direct = bge.get_bge_m3_embeddings("test")
    assert models.get_embeddings() is direct
    bge.reset_bge_m3_embeddings()
    assert models.get_embeddings() is not direct
    assert len(made) == 2


@pytest.mark.parametrize("change", ["delete", "content", "type", "relevance", "close", "metadata"])
def test_changed_rows_are_revalidated_after_embedding(memory, monkeypatch, change):
    store, emb = memory
    store.store(MemoryEntry(id="a", content="alpha"))
    store.store(MemoryEntry(id="b", content="other"))
    started, release = threading.Event(), threading.Event()
    original = emb.embed_documents

    def blocked(texts):
        started.set()
        assert release.wait(5)
        return original(texts)

    monkeypatch.setattr(emb, "embed_documents", blocked)
    query = MemoryQuery(query="q", limit=1, memory_types=[MemoryType.FACT], min_relevance=0.5)
    with ThreadPoolExecutor(max_workers=1) as pool:
        task = pool.submit(store.retrieve, query)
        try:
            assert started.wait(5)
            if change == "delete":
                store.delete("a")
            elif change == "close":
                store.close()
            else:
                field, value = {
                    "content": ("content", "changed"),
                    "type": ("memory_type", MemoryType.CORRECTION),
                    "relevance": ("relevance_score", 0.1),
                    "metadata": ("metadata", {"current": True}),
                }[change]
                store.update("a", {field: value})
        finally:
            release.set()
        result = task.result(timeout=5)
    if change == "close":
        assert result == []
    elif change == "metadata":
        assert result[0].metadata == {"current": True}
    else:
        assert [e.id for e in result] == ["b"]


def test_min_relevance_filters_before_encoding(memory):
    store, emb = memory
    store.store(MemoryEntry(id="a", content="low", relevance_score=0.1))
    store.store(MemoryEntry(id="b", content="high", relevance_score=0.9))
    assert [e.id for e in store.retrieve(MemoryQuery(query="q", min_relevance=0.5))] == ["b"]
    assert emb.batches == [["high"]]


def test_concurrent_cache_misses_encoded_once(memory, monkeypatch):
    store, emb = memory
    store.store(MemoryEntry(id="a", content="alpha"))
    started, release, second_entered = threading.Event(), threading.Event(), threading.Event()
    original = emb.embed_documents

    def blocked(texts):
        started.set()
        assert release.wait(5)
        return original(texts)

    monkeypatch.setattr(emb, "embed_documents", blocked)

    def second():
        second_entered.set()
        return store.retrieve(MemoryQuery(query="two"))

    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(store.retrieve, MemoryQuery(query="one"))
        try:
            assert started.wait(5)
            b = pool.submit(second)
            assert second_entered.wait(5)
        finally:
            release.set()
        assert a.result(timeout=5)[0].id == b.result(timeout=5)[0].id == "a"
    assert emb.batches == [["alpha"]]
    assert len(emb.queries) == 2


@pytest.mark.parametrize("kind", ["memory", "embedding"])
def test_singleton_initialization_and_reset_are_serialized(monkeypatch, kind):
    from types import SimpleNamespace

    from agent.memory import store as stores
    from models import embedding_models as models

    started, release, reset_entered = threading.Event(), threading.Event(), threading.Event()
    instances = []

    def construct():
        value = SimpleNamespace(close=lambda: None)
        instances.append(value)
        started.set()
        assert release.wait(5)
        return value

    if kind == "memory":
        monkeypatch.setattr(stores, "_memory_store", None)
        monkeypatch.setattr(stores, "MemoryStore", construct)
        get, reset = stores.get_memory_store, stores.reset_memory_store
    else:
        monkeypatch.setattr(models, "_instance", None)
        monkeypatch.setattr(models, "_resolve_provider", lambda: "api")
        monkeypatch.setattr(models, "_get_api_embeddings", construct)
        get, reset = models.get_embeddings, lambda: models.reset_embeddings(reset_bge=False)

    def resetting():
        reset_entered.set()
        reset()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(get)
        try:
            assert started.wait(5)
            resetting_task = pool.submit(resetting)
            assert reset_entered.wait(5)
            assert not resetting_task.done()
        finally:
            release.set()
        assert first.result(timeout=5) is instances[0]
        resetting_task.result(timeout=5)
    assert get() is not instances[0]
    assert len(instances) == 2


@pytest.mark.parametrize("semantic", [True, False])
def test_hits_are_counted_together_in_rank_order(memory, semantic):
    store, _ = memory
    for i in range(36):
        store.store(MemoryEntry(id=str(i), content="shared", access_count=i))
    statements = []
    store._conn.set_trace_callback(statements.append)
    query = MemoryQuery(query="shared", limit=30)
    try:
        hits = store.retrieve_semantic(query) if semantic else store._retrieve_like(query)
    finally:
        store._conn.set_trace_callback(None)
    expected = range(30) if semantic else range(35, 5, -1)
    assert [(entry.id, entry.access_count) for entry in hits] == [(str(i), i) for i in expected]
    assert all(store.get_by_id(entry.id).access_count == entry.access_count + 1 for entry in hits)
    assert sum(sql.startswith("SELECT") for sql in statements) <= 2
    assert sum(sql.startswith("UPDATE") for sql in statements) == 1
