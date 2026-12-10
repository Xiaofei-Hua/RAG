"""The local MMR cache shares only document vectors, never the ranking."""

from unittest.mock import Mock

import numpy as np
import pytest
from langchain_core.documents import Document

from core.retrieval import cache, mmr
from models.bge_m3_embeddings import BGEM3Embeddings


@pytest.fixture
def model(tmp_path, monkeypatch):
    monkeypatch.setenv("RETRIEVAL_MMR_BATCH_CACHE_ENABLED", "true")
    encoder = BGEM3Embeddings(str(tmp_path), device="cpu")
    encoder._flag_model = Mock()
    encoder._flag_model.encode.side_effect = lambda texts, **kw: {
        "dense_vecs": np.eye(len(texts), 1024, dtype=np.float32)
    }
    monkeypatch.setattr(mmr, "_embeddings", lambda: encoder)
    return encoder


def test_reused_batch_still_ranks_each_query_and_preserves_ties(model, monkeypatch):
    docs = [Document(page_content=x, metadata={"parent_id": "p", "score": 0.5}) for x in "ABC"]
    q1, q2 = np.eye(2, 1024)
    assert mmr.mmr_rerank("Q1", docs, 2, query_vector=q1) == [docs[0], docs[1]]
    assert mmr.mmr_rerank("Q2", docs, 2, query_vector=q2) == [docs[1], docs[0]]
    assert model._flag_model.encode.call_count == 1
    monkeypatch.setenv("RETRIEVAL_MMR_BATCH_CACHE_ENABLED", "false")
    assert mmr.mmr_rerank("Q2", docs, 2, query_vector=q2) == [docs[1], docs[0]]
    assert model._flag_model.encode.call_count == 2


def test_identity_covers_order_content_index_and_model(model, tmp_path, monkeypatch):
    version = 1
    monkeypatch.setattr(cache, "get_retrieval_cache_version", lambda: version)
    first = model.embed_mmr_batch(["A", "B"])
    assert not first.flags.writeable
    np.testing.assert_array_equal(first, model.embed_mmr_batch(["A", "B"]))
    model.embed_mmr_batch(["B", "A"])
    model.embed_mmr_batch(["A", "C"])
    version = 2
    model.embed_mmr_batch(["A", "B"])
    model.max_length -= 1
    model.embed_mmr_batch(["A", "B"])
    assert model._flag_model.encode.call_count == 5
    other = BGEM3Embeddings(str(tmp_path), device="cpu")
    other._flag_model = model._flag_model
    other.embed_mmr_batch(["A", "B"])
    model.embed_documents(["A", "B"])
    model.embed_query("A")
    assert model._flag_model.encode.call_count == 8


@pytest.mark.parametrize("operation", ["get", "put"])
def test_cache_failure_does_not_repeat_inference(model, monkeypatch, operation):
    monkeypatch.setattr(model._mmr_batches, operation, Mock(side_effect=RuntimeError))
    assert model.embed_mmr_batch(["A", "B"]).shape == (2, 1024)
    assert model._flag_model.encode.call_count == 1


def test_invalid_batch_and_inference_failure_are_not_reused(model):
    docs = [Document(page_content=s) for s in "ABC"]
    query = np.eye(2, 1024)[1]
    model._flag_model.encode.side_effect = [
        RuntimeError("offline"),
        {"dense_vecs": np.zeros((2, 1024))},
        {"dense_vecs": np.full((3, 1024), np.nan)},
        {"dense_vecs": np.eye(3, 1024)},
    ]
    for _ in range(3):
        assert mmr.mmr_rerank("Q", docs, 2, query_vector=query) == docs[:2]
    assert mmr.mmr_rerank("Q", docs, 2, query_vector=query) == [docs[1], docs[0]]
    assert model._flag_model.encode.call_count == 4


def test_capacity_and_nonlocal_embeddings(model, monkeypatch):
    for i in range(34):
        model.embed_mmr_batch(["A", str(i)])
    model.embed_mmr_batch([str(i) for i in range(17)])
    assert len(model._mmr_batches) == 32
    docs = [Document(page_content=x) for x in "ABC"]
    remote = Mock()
    remote.embed_documents.return_value = np.eye(3)
    monkeypatch.setattr(mmr, "_embeddings", lambda: remote)
    for _ in range(2):
        assert mmr.mmr_rerank("Q", docs, 2, query_vector=np.eye(3)[1]) == [docs[1], docs[0]]
    remote.embed_mmr_batch.assert_not_called()
    assert remote.embed_documents.call_count == 2
