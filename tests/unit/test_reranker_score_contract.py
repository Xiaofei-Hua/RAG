"""Raw-score, failure and concurrent loading regression contracts."""

from __future__ import annotations

import asyncio
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.documents import Document

from core.retrieval.corrective import evaluate_evidence
from core.retrieval.evidence import document_to_evidence
from core.retrieval.planner import safe_default_plan
from core.retrieval.reranker import Reranker


def install_encoder(monkeypatch, constructor):
    class Identity:
        def __call__(self, value):
            return value

    monkeypatch.setitem(
        sys.modules, "sentence_transformers", SimpleNamespace(CrossEncoder=constructor)
    )
    monkeypatch.setitem(sys.modules, "torch.nn", SimpleNamespace(Identity=Identity))


@pytest.mark.parametrize("legacy", [False, True])
def test_explicit_activation_preserves_raw_logit_golden(monkeypatch, legacy):
    rows = json.loads((Path(__file__).parents[1] / "fixtures/reranker_raw_logits.json").read_text())

    def current(source, device, activation_fn=None):
        assert activation_fn is not None
        return SimpleNamespace(predict=lambda pairs, **kw: [activation_fn(row["logit"])])

    def previous(source, device, default_activation_function=None):
        return current(source, device, default_activation_function)

    install_encoder(monkeypatch, previous if legacy else current)
    for row in rows:
        output = Reranker().rerank("query", [Document(page_content="evidence")])
        assert output[0].metadata.get("rerank_score") == row["logit"]
        decision = evaluate_evidence(output, safe_default_plan(), retry_index=0)
        assert decision.max_relevance == pytest.approx(row["probability"])
        assert decision.state.value == row["state"]
        assert document_to_evidence(output[0])["score"] == pytest.approx(row["probability"])


@pytest.mark.parametrize(
    "scores",
    [
        [],
        [1.0],
        [1.0, 2.0, 3.0],
        [float("nan"), 1.0],
        [1.0, float("inf")],
        [True, 1.0],
        ["1", 2.0],
        [[1.0], [2.0]],
        None,
    ],
)
def test_invalid_batch_falls_back_without_stale_scores_or_lost_candidates(scores):
    from agent.skills.grade.per_doc_scoring import _get_rerank_score

    reranker = Reranker()
    reranker._model = SimpleNamespace(predict=lambda *args, **kw: scores)
    inputs = [
        Document(
            id=str(i),
            page_content=str(i),
            metadata={
                "rerank_score": 8.0,
                "rerank_prob": 0.99,
                "rerank_probability": 0.99,
                "score": 0.02,
                "nested": {"value": i},
            },
        )
        for i in range(2)
    ]
    output = reranker.rerank("new query", inputs, top_k=2)
    assert [doc.id for doc in output] == ["0", "1"]
    for doc in output:
        assert doc.metadata["rerank_applied"] is False
        assert doc.metadata["score"] == 0.02
        assert document_to_evidence(doc)["score"] is None
        assert _get_rerank_score(doc) is None
        assert "rerank_probability" not in doc.metadata
    output[0].metadata["nested"]["value"] = 99
    assert inputs[0].metadata["nested"]["value"] == 0


def test_new_prediction_replaces_stale_probability_and_preserves_independent_grade():
    reranker = Reranker()
    reranker._model = SimpleNamespace(predict=lambda *args, **kw: [-8.0])
    source = Document(
        id="current",
        page_content="fact",
        metadata={
            "rerank_prob": 0.99,
            "rerank_probability": 0.99,
            "nested": {"value": 1},
        },
    )
    output = reranker.rerank("new query", [source])[0]
    assert output.id == source.id
    assert document_to_evidence(output)["score"] < 0.01
    assert "rerank_probability" not in output.metadata
    output.metadata["nested"]["value"] = 2
    assert source.metadata["nested"]["value"] == 1
    source.metadata["grade_score"] = 0.8
    reranker._model = SimpleNamespace(predict=lambda *args, **kw: [])
    fallback = reranker.rerank("new query", [source])[0]
    assert document_to_evidence(fallback)["score"] == 0.8


def test_uncopyable_metadata_cannot_escape_failure_boundary():
    class Uncopyable:
        def __deepcopy__(self, memo):
            raise RuntimeError("not copyable")

    source = Document(
        id="current",
        page_content="fact",
        metadata={
            "bad": Uncopyable(),
            "source": "current.md",
            "rerank_score": 8.0,
        },
    )
    reranker = Reranker()
    reranker._model = SimpleNamespace(predict=lambda *args, **kw: [1.0])
    output = reranker.rerank("query", [source])[0]
    assert output.id == "current"
    assert output.metadata["source"] == "current.md"
    assert output.metadata["rerank_applied"] is False
    assert "bad" not in output.metadata
    assert document_to_evidence(output)["score"] is None


@pytest.mark.parametrize("use_async", [False, True])
@pytest.mark.parametrize("fail", [False, True])
def test_concurrent_first_load_waits_for_shared_result(monkeypatch, use_async, fail):
    entered, second_at_lock, release = (threading.Event() for _ in range(3))
    calls = []

    def constructor(source, device, activation_fn=None):
        calls.append(source)
        entered.set()
        assert release.wait(5)
        if fail:
            raise RuntimeError("unavailable")
        return SimpleNamespace(predict=lambda pairs, **kw: [8.0] * len(pairs))

    install_encoder(monkeypatch, constructor)
    reranker = Reranker()
    real_lock = reranker._load_lock

    class ObservedLock:
        def __enter__(self):
            if entered.is_set():
                second_at_lock.set()
            return real_lock.__enter__()

        def __exit__(self, *args):
            return real_lock.__exit__(*args)

    reranker._load_lock = ObservedLock()

    def invoke():
        docs = [Document(page_content="fact")]
        return asyncio.run(reranker.arerank("q", docs)) if use_async else reranker.rerank("q", docs)

    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(invoke)
        assert entered.wait(5)
        second = pool.submit(invoke)
        second.add_done_callback(lambda future: second_at_lock.set())
        try:
            assert second_at_lock.wait(5)
            assert not second.done(), "second caller must await the initial model load"
        finally:
            release.set()
        outputs = [first.result(timeout=5), second.result(timeout=5)]
    assert len(calls) == 1
    assert all(out[0].metadata["rerank_applied"] is (not fail) for out in outputs)
    if fail:
        assert all(document_to_evidence(out[0])["score"] is None for out in outputs)


def test_singleton_first_access_constructs_only_one_instance(monkeypatch):
    from core.retrieval import reranker as module

    entered, second_at_lock, release = (threading.Event() for _ in range(3))
    calls = []

    def constructor():
        calls.append(True)
        if len(calls) == 1:
            entered.set()
            assert release.wait(5)
        return object()

    monkeypatch.setattr(module, "_reranker", None)
    monkeypatch.setattr(module, "Reranker", constructor)
    lock = threading.Lock()

    class ObservedLock:
        def __enter__(self):
            if entered.is_set():
                second_at_lock.set()
            return lock.__enter__()

        def __exit__(self, *args):
            return lock.__exit__(*args)

    monkeypatch.setattr(module, "_reranker_lock", ObservedLock())

    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(module.get_reranker)
        assert entered.wait(5)
        second = pool.submit(module.get_reranker)
        second.add_done_callback(lambda future: second_at_lock.set())
        try:
            assert second_at_lock.wait(5)
            assert not second.done()
        finally:
            release.set()
        assert first.result(timeout=5) is second.result(timeout=5)
    assert len(calls) == 1
