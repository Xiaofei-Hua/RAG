"""Exact scoring reuse and its full-retrieval-cache boundary."""

from __future__ import annotations

import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
from langchain_core.documents import Document

from core.retrieval import reranker as module
from core.retrieval.reranker import Reranker, RerankerConfig


class CountingModel:
    def __init__(self, sign=1.0):
        self.pairs = []
        self.sign = sign

    def predict(self, pairs, **kwargs):
        self.pairs.extend(pairs)
        return [self.sign * (0.0 if text == "zero" else float(len(text))) for _, text in pairs]


def make_reranker(size=8):
    reranker = Reranker(RerankerConfig(score_cache_size=size))
    reranker._model = CountingModel()
    return reranker


def docs(*texts, source="current"):
    return [
        Document(
            id=f"{source}-{i}",
            page_content=text,
            metadata={
                "source": source,
                "score": 0.03,
                "nested": {"value": source},
            },
        )
        for i, text in enumerate(texts)
    ]


@pytest.mark.parametrize("size,expected_pairs", [(0, 6), (1, 3), (8, 2)])
@pytest.mark.parametrize("use_async", [False, True])
def test_dedup_zero_hit_small_cache_and_current_documents(size, expected_pairs, use_async):
    reranker = make_reranker(size)

    def run(candidates):
        if use_async:
            return asyncio.run(reranker.arerank("q", candidates, top_k=3))
        return reranker.rerank("q", candidates, top_k=3)

    run(docs("alpha", "zero", "alpha", source="old"))
    current = docs("alpha", "zero", "alpha", source="new")
    output = run(current)
    assert len(reranker._model.pairs) == expected_pairs
    assert [doc.id for doc in output] == ["new-0", "new-2", "new-1"]
    assert [doc.metadata["rerank_score"] for doc in output] == [5.0, 5.0, 0.0]
    assert all(doc.metadata["source"] == "new" for doc in output)
    output[0].metadata["nested"]["value"] = "changed"
    assert current[0].metadata["nested"]["value"] == "new"
    assert reranker.status()["score_cache"]["size"] <= size


def test_keys_use_query_and_actual_index_text_with_unambiguous_boundaries():
    reranker = make_reranker()
    candidate = docs("display")[0]
    candidate.metadata["index_text"] = "expanded"
    reranker.rerank("q", [candidate])
    candidate.page_content = "new display"
    assert reranker.rerank("q", [candidate])[0].page_content == "new display"
    assert len(reranker._model.pairs) == 1
    candidate.metadata["index_text"] = "revised"
    reranker.rerank("q", [candidate])
    reranker.rerank("different query", [candidate])
    candidate.metadata["index_text"] = None
    reranker.rerank("q", [candidate])
    reranker.rerank("a|b", docs("c"))
    reranker.rerank("a", docs("b|c"))
    assert len(reranker._model.pairs) == 6
    assert all(isinstance(value, float) for value in reranker._score_cache._data.values())
    assert all(len(key) == 64 for key in reranker._score_cache._data)


@pytest.mark.parametrize("operation", ["get", "put", "clear"])
def test_cache_faults_do_not_discard_valid_predictions(monkeypatch, operation):
    reranker = make_reranker()

    def fail(*args):
        raise RuntimeError("cache unavailable")

    monkeypatch.setattr(reranker._score_cache, operation, fail)
    if operation == "clear":
        reranker.clear_score_cache()
    output = reranker.rerank("q", docs("alpha", "zero"), top_k=2)
    assert [doc.metadata["rerank_score"] for doc in output] == [5.0, 0.0]
    assert all(doc.metadata["rerank_applied"] for doc in output)


def test_invalid_cache_entry_is_recomputed(monkeypatch):
    reranker = make_reranker()
    monkeypatch.setattr(reranker._score_cache, "get", lambda key: float("nan"))
    output = reranker.rerank("q", docs("alpha"))
    assert output[0].metadata["rerank_score"] == 5.0
    assert len(reranker._model.pairs) == 1


def test_failed_batch_does_not_cache_partial_scores():
    reranker = make_reranker()
    reranker._model.predict = lambda pairs, **kw: [8.0, float("nan")]
    output = reranker.rerank("q", docs("alpha", "beta"), top_k=2)
    assert all(doc.metadata["rerank_applied"] is False for doc in output)
    assert reranker.status()["score_cache"]["size"] == 0


@pytest.mark.parametrize("replace_model", [False, True])
def test_old_inflight_scores_cannot_poison_new_generation(replace_model):
    entered, release = threading.Event(), threading.Event()
    reranker = make_reranker()

    def blocked(pairs, **kwargs):
        entered.set()
        assert release.wait(5)
        return [8.0] * len(pairs)

    reranker._model.predict = blocked
    original_identity = reranker.cache_identity
    with ThreadPoolExecutor(1) as pool:
        old = pool.submit(reranker.rerank, "q", docs("alpha"))
        assert entered.wait(5)
        try:
            if replace_model:
                reranker._model = CountingModel(sign=-1.0)
            else:
                reranker.clear_score_cache()
                reranker._model.predict = lambda pairs, **kw: [-5.0] * len(pairs)
            assert reranker.cache_identity != original_identity
            assert reranker.rerank("q", docs("alpha"))[0].metadata["rerank_score"] == -5.0
        finally:
            release.set()
        assert old.result(timeout=5)[0].metadata["rerank_score"] == 8.0
    assert reranker.rerank("q", docs("alpha"))[0].metadata["rerank_score"] == -5.0


@pytest.mark.parametrize(
    "value,expected",
    [(None, 0), ("invalid", 0), ("-1", 0), ("0", 0), ("2048", 2048), ("999999", 16384)],
)
def test_environment_cache_capacity_is_bounded_and_defaults_off(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("RERANKER_SCORE_CACHE_SIZE", raising=False)
    else:
        monkeypatch.setenv("RERANKER_SCORE_CACHE_SIZE", value)
    assert RerankerConfig().score_cache_size == expected


@pytest.fixture
def hybrid_retriever(monkeypatch):
    from core.retrieval.cache import get_retrieval_cache
    from core.retrieval.hybrid_retriever import (
        HybridRetriever,
        HybridRetrieverConfig,
        RetrievalResult,
    )

    monkeypatch.setenv("RETRIEVAL_CACHE_ENABLED", "true")
    get_retrieval_cache().clear()
    retriever = HybridRetriever(
        config=HybridRetrieverConfig(
            enable_dense=True,
            enable_sparse=False,
            enable_graph=False,
            enable_parallel=False,
            enable_reranker=True,
            enable_mmr=False,
            enable_time_decay=False,
            final_top_k=2,
        )
    )
    monkeypatch.setattr(retriever, "_cache_backend_identity", lambda: "isolated-test-index")

    def retrieve(*args, **kwargs):
        return [
            RetrievalResult(doc, 0.9, "dense", i + 1) for i, doc in enumerate(docs("alpha", "beta"))
        ]

    monkeypatch.setattr(retriever, "_dense_retrieve", retrieve)
    yield retriever
    retriever.close()
    get_retrieval_cache().clear()


@pytest.mark.parametrize("use_async", [False, True])
@pytest.mark.parametrize("change", ["replace", "clear", "instance"])
def test_outer_cache_observes_reranker_generation(hybrid_retriever, monkeypatch, use_async, change):
    reranker = make_reranker()
    monkeypatch.setattr(module, "get_reranker", lambda: reranker)

    def run():
        if use_async:
            return asyncio.run(hybrid_retriever.aretrieve("q", top_k=2))
        return hybrid_retriever.retrieve("q", top_k=2)

    assert run()[0].page_content == "alpha"
    assert run()[0].page_content == "alpha"
    assert len(reranker._model.pairs) == 2
    if change == "instance":
        reranker = make_reranker()
    if change == "clear":
        reranker._model.sign = -1.0
        reranker.clear_score_cache()
    else:
        reranker._model = CountingModel(sign=-1.0)
    assert run()[0].page_content == "beta"


def test_outer_cache_bypasses_untrusted_reranker_identity(hybrid_retriever, monkeypatch):
    monkeypatch.setattr(module, "get_reranker", lambda: SimpleNamespace())
    budgets = hybrid_retriever.config.resolve_budgets()
    assert hybrid_retriever._cache_key_for("q", None, budgets) is None


def test_identity_does_not_load_and_first_load_keeps_initial_generation(monkeypatch):
    reranker = make_reranker()
    reranker._model = None
    before = reranker.cache_identity
    assert reranker._load_attempted is False
    reranker._model = CountingModel()
    assert reranker.cache_identity == before


@pytest.mark.parametrize("use_async", [False, True])
def test_outer_cache_does_not_preserve_transient_prediction_failure(
    hybrid_retriever, monkeypatch, use_async
):
    reranker = make_reranker()
    calls = []

    def recovering(pairs, **kwargs):
        calls.append(pairs)
        if len(calls) == 1:
            raise RuntimeError("transient failure")
        return [8.0] * len(pairs)

    reranker._model.predict = recovering
    monkeypatch.setattr(module, "get_reranker", lambda: reranker)

    def run():
        return (
            asyncio.run(hybrid_retriever.aretrieve("q"))
            if use_async
            else hybrid_retriever.retrieve("q")
        )

    first = run()
    assert first and all(doc.metadata["rerank_applied"] is False for doc in first)
    second = run()
    assert all(doc.metadata["rerank_applied"] is True for doc in second)
    assert run()[0].metadata["rerank_score"] == 8.0
    assert len(calls) == 2


@pytest.mark.parametrize("use_async", [False, True])
def test_reuse_across_filtered_and_updated_results_keeps_current_candidates(
    hybrid_retriever,
    monkeypatch,
    use_async,
):
    from core.retrieval.cache import bump_retrieval_cache_version
    from core.retrieval.hybrid_retriever import RetrievalResult

    reranker = make_reranker()
    monkeypatch.setattr(module, "get_reranker", lambda: reranker)
    calls, revision = [], [0]

    def retrieve(query, filter_expr, **kwargs):
        calls.append(filter_expr)
        source = "first.md" if "first.md" in filter_expr else "second.md"
        candidates = docs("alpha", "beta", source=source)
        for doc in candidates:
            doc.metadata["revision"] = revision[0]
        if revision[0]:
            candidates[0].metadata["index_text"] = "revised alpha"
        return [RetrievalResult(doc, 0.9, "dense", i + 1) for i, doc in enumerate(candidates)]

    monkeypatch.setattr(hybrid_retriever, "_dense_retrieve", retrieve)

    def run(source):
        kwargs = {"filter_expr": f'source == "{source}"', "top_k": 2}
        return (
            asyncio.run(hybrid_retriever.aretrieve("q", **kwargs))
            if use_async
            else hybrid_retriever.retrieve("q", **kwargs)
        )

    first = run("first.md")
    second = run("second.md")
    assert len(calls) == 2
    assert len(reranker._model.pairs) == 2
    assert {doc.metadata["source"] for doc in first} == {"first.md"}
    assert {doc.metadata["source"] for doc in second} == {"second.md"}
    assert {doc.id for doc in first}.isdisjoint(doc.id for doc in second)
    assert run("second.md")[0].metadata["revision"] == 0
    assert len(calls) == 2
    revision[0] = 1
    bump_retrieval_cache_version()
    updated = run("second.md")
    assert len(calls) == 3
    assert len(reranker._model.pairs) == 3
    assert all(doc.metadata["revision"] == 1 for doc in updated)
    assert updated[0].metadata["rerank_score"] == 13.0
