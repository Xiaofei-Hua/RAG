"""Ranking and publication contracts for lexical candidate generation."""

import math
from collections import Counter

import pytest
from langchain_core.documents import Document

from core.retrieval.bm25_retriever import BM25Retriever
from documents.publication import PublicationSelection, PublicationUnavailable


def _docs(texts):
    return [
        Document(page_content=text, metadata={"source": str(i)}) for i, text in enumerate(texts)
    ]


def _reference(documents, tokens, words, k1, b):
    counts = [Counter(row) for row in tokens]
    average = sum(map(len, tokens)) / len(tokens)
    scores = dict.fromkeys(range(len(counts)), 0.0)
    for word in words:
        df = sum(word in row for row in counts)
        idf = math.log((len(tokens) - df + 0.5) / (df + 0.5) + 1)
        for index, row in enumerate(counts):
            tf = row[word]
            denominator = tf + k1 * (1 - b + b * len(tokens[index]) / average)
            if denominator > 0:
                scores[index] += idf * (tf * (k1 + 1) / denominator)
    return [
        (documents[i], score)
        for i, score in sorted(scores.items(), key=lambda p: -p[1])
        if score > 0
    ]


def test_rare_query_checks_only_matching_candidates_before_truncation(monkeypatch):
    import documents.publication as publication

    index = BM25Retriever()
    docs = _docs(["rare rare", "common", "rare", "common", "rare"])
    index.add_documents(docs)
    visited = []

    def visible(items):
        visited.extend(items)
        return PublicationSelection([doc for doc in items if doc is not docs[0]], True, 1)

    monkeypatch.setattr(publication, "select_visible", visible)
    hits = index.retrieve("rare", top_k=1)
    assert [hit.document for hit in hits] == [docs[2]]
    assert visited == [docs[0], docs[2], docs[4]]


@pytest.mark.parametrize("query", ["gamma alpha gamma", "alpha", "absent", "alpha delta"])
def test_postings_preserve_full_scan_scores_ties_and_source_scope(query):
    index = BM25Retriever()
    docs = _docs(["alpha alpha", "gamma", "alpha beta", "gamma", "", "delta gamma alpha"])
    index.add_documents(docs)
    tokens = [index._tokenize(doc.page_content) for doc in docs]
    expected = _reference(docs, tokens, index._tokenize(query), index.config.k1, index.config.b)
    for scope in (None, {"1", "2", "5"}, set()):
        allowed = [
            (doc, score)
            for doc, score in expected
            if scope is None or doc.metadata["source"] in scope
        ]
        assert [(r.document, r.score) for r in index.retrieve(query, 20, scope)] == allowed


def test_no_match_preserves_registry_outage(monkeypatch):
    from contextlib import closing

    from documents.document_registry import DocumentRegistry

    index = BM25Retriever()
    index.add_documents(_docs(["alpha"]))
    with closing(DocumentRegistry(":memory:")) as registry:
        monkeypatch.setattr("documents.document_registry.get_document_registry", lambda: registry)
        with registry._conn:
            registry._conn.execute("DROP TABLE document_publication")
        assert registry.visible_metadata([]) == []
        with pytest.raises(PublicationUnavailable):
            index.retrieve("missing")


def test_append_reuses_untouched_postings_and_preserves_older_generation():
    index = BM25Retriever()
    index.add_documents(_docs(["alpha shared", "bravo shared"]))
    original = index._postings
    index.add_documents(_docs(["charlie shared"]))
    assert index._postings["alpha"] is original["alpha"]
    assert original["shared"] == [(0, 1), (1, 1)]
    assert index._postings["shared"] == [(0, 1), (1, 1), (2, 1)]


def test_removing_final_source_publishes_empty_stats_and_accepts_new_documents():
    index = BM25Retriever()
    empty = index.stats
    index.add_documents(_docs(["alpha alpha"]))
    index.remove_by_source("0")
    assert index.stats == empty
    index.add_documents(_docs(["beta"]))
    assert index.stats == {
        "document_count": 1,
        "term_count": 1,
        "avg_doc_length": 1.0,
        "index_built": True,
    }
    assert [hit.document.page_content for hit in index.retrieve("beta")] == ["beta"]
