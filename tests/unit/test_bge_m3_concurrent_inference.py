"""Shared BGE-M3 inference must not re-enter mutable device migration."""

import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from models.bge_m3_embeddings import BGEM3Embeddings


class StatefulEncoder:
    def __init__(self):
        self.entered = threading.Event()
        self.overlap = threading.Event()
        self.active = 0
        self.calls = 0
        self.lock = threading.Lock()

    def encode(self, texts, **kwargs):
        with self.lock:
            self.active += 1
            self.calls += 1
            first = self.calls == 1
            if self.active > 1:
                self.overlap.set()
        self.entered.set()
        try:
            if first:
                self.overlap.wait(timeout=0.25)
            return {
                "dense_vecs": np.ones((len(texts), 2)),
                "lexical_weights": [{"1": 0.5} for _ in texts],
                "colbert_vecs": [np.ones((2, 2)) for _ in texts],
            }
        finally:
            with self.lock:
                self.active -= 1


@pytest.mark.parametrize("second", ["batch", "query", "colbert"])
def test_shared_model_serializes_all_inference_entries(tmp_path, second):
    adapter = BGEM3Embeddings(str(tmp_path), device="cpu")
    adapter.hybrid_heads_available = True
    model = StatefulEncoder()
    adapter._flag_model = model
    operations = {
        "batch": lambda: adapter.encode_hybrid_batch(["另一份文档"]),
        "query": lambda: adapter.encode_query_representation("文档参数"),
        "colbert": lambda: adapter.encode_colbert_documents(["另一份文档"]),
    }
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(adapter.embed_documents, ["第一份文档"])
        assert model.entered.wait(timeout=5)
        other = executor.submit(operations[second])
        assert first.result(timeout=5)
        assert other.result(timeout=5)
    assert model.calls == 2
    assert not model.overlap.is_set(), "shared model.encode re-entered during inference"


def test_inference_failure_releases_shared_model(tmp_path):
    adapter = BGEM3Embeddings(str(tmp_path), device="cpu")
    model = StatefulEncoder()
    original = model.encode

    def fail_once(texts, **kwargs):
        model.encode = original
        raise RuntimeError("model unavailable")

    model.encode = fail_once
    adapter._flag_model = model
    with pytest.raises(RuntimeError, match="unavailable"):
        adapter.embed_documents(["失败文档"])
    with ThreadPoolExecutor(max_workers=1) as executor:
        assert executor.submit(adapter.embed_query, "恢复查询").result(timeout=5) == [1.0, 1.0]


@pytest.mark.parametrize("terminal", ["closed", "stopped", "deadline"])
def test_queued_inference_checks_budget_before_forward(tmp_path, terminal):
    from core.request_budget import BudgetExceeded, RequestBudget
    from core.request_scope import bind_budget

    adapter = BGEM3Embeddings(str(tmp_path), device="cpu")
    model = StatefulEncoder()
    original = model.encode
    release = threading.Event()
    attempted = threading.Event()
    clock = [0.0]

    class ObservedBudget(RequestBudget):
        def remaining(self):
            remaining = super().remaining()
            attempted.set()
            return remaining

    budget = ObservedBudget(timeout=5, clock=lambda: clock[0])

    def hold_first(texts, **kwargs):
        if texts == ["第一份文档"]:
            model.entered.set()
            assert release.wait(timeout=5)
        return original(texts, **kwargs)

    model.encode = hold_first
    adapter._flag_model = model

    def queued():
        with bind_budget(budget):
            return adapter.embed_query("排队查询")

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(adapter.embed_documents, ["第一份文档"])
        assert model.entered.wait(timeout=5)
        second = executor.submit(queued)
        try:
            assert attempted.wait(timeout=0.5), "inference never checked its request budget"
            if terminal == "deadline":
                clock[0] = 10.0
            else:
                getattr(budget, "close" if terminal == "closed" else "stop")()
        finally:
            release.set()
        assert first.result(timeout=5)
        with pytest.raises(BudgetExceeded, match=terminal):
            second.result(timeout=5)
        assert executor.submit(adapter.embed_query, "恢复查询").result(timeout=5)
    assert model.calls == 2


def test_dense_only_entries_skip_sparse_head_when_trained_weights_exist(tmp_path):
    adapter = BGEM3Embeddings(str(tmp_path), device="cpu")
    adapter.hybrid_heads_available = True
    calls = []

    class DenseEncoder:
        def encode(self, texts, **kwargs):
            calls.append((list(texts), kwargs))
            assert kwargs["return_dense"] is True
            assert kwargs["return_sparse"] is False
            assert kwargs["return_colbert_vecs"] is False
            return {"dense_vecs": np.ones((len(texts), 2))}

    adapter._flag_model = DenseEncoder()
    assert adapter.embed_documents(["一", "二"]) == [[1.0, 1.0], [1.0, 1.0]]
    assert adapter.embed_query("三") == [1.0, 1.0]
    assert [texts for texts, _ in calls] == [["一", "二"], ["三"]]
    assert adapter.query_forward_count == 1
