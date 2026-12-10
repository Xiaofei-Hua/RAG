"""A copy-on-write lexical index with Chinese and English tokenization."""

from __future__ import annotations

import math
import re
import threading
from collections import Counter
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Any

from langchain_core.documents import Document

from utils.log_utils import log

if TYPE_CHECKING:
    from core.retrieval.hybrid_retriever import RetrievalResult

__all__ = ["BM25Retriever"]


@dataclass
class BM25Config:
    """Configuration for BM25 retriever."""

    k1: float = 1.5  # Term frequency saturation
    b: float = 0.75  # Document length normalization
    top_k: int = 5  # Number of results
    # 保留中文单字术语，同时过滤英文单字噪音。
    min_token_length_zh: int = 1
    min_token_length_en: int = 2


class BM25Retriever:
    """Score lexical matches with corpus-wide IDF and configurable length normalization."""

    def __init__(self, config: BM25Config | None = None):
        self.config = config or BM25Config()
        self._lock = threading.RLock()
        self._hydrated = False
        self._publish_index([], [], {})

    def add_documents(self, documents: list[Document]):
        """Append document postings without modifying an in-flight reader's generation."""
        with self._lock:

            def identity(doc):
                meta = doc.metadata
                values = tuple(
                    meta.get(key) for key in ("document_id", "ingestion_generation", "chunk_id")
                )
                return values if all(values) else None

            known = {identity(doc) for doc in self._documents}
            added, lengths = [], []
            additions: dict[str, list[tuple[int, int]]] = {}
            for doc in documents:
                key = identity(doc)
                if key is not None and key in known:
                    continue
                known.add(key)
                index_text = doc.metadata.get("index_text", doc.page_content)
                tokens = self._tokenize(
                    index_text if isinstance(index_text, str) else doc.page_content
                )
                idx = len(self._documents) + len(added)
                for term, tf in Counter(tokens).items():
                    additions.setdefault(term, []).append((idx, tf))
                added.append(doc)
                lengths.append(len(tokens))
            if added:
                postings = self._postings.copy()
                for term, entries in additions.items():
                    postings[term] = postings[term] + entries if term in postings else entries
                self._publish_index(self._documents + added, self._doc_lengths + lengths, postings)
        log.info(f"Added {len(documents)} documents to BM25 index")

    def _tokenize(self, text: str) -> list[str]:
        """Tokenize text into terms."""
        if not text:
            return []
        text = self._normalize_text(text)

        try:
            import jieba

            tokens = list(jieba.cut(text))
        except ImportError:
            log.warning(
                "jieba not installed, BM25 falling back to regex tokenizer "
                "— Chinese retrieval will be degraded (whole-sentence tokens)"
            )
            tokens = re.findall(r"[a-zA-Z0-9_]+|[\u4e00-\u9fff]+", text.lower())

        zh_floor = self.config.min_token_length_zh
        en_floor = self.config.min_token_length_en
        clean_tokens = []
        for t in tokens:
            token = t.strip().lower()
            if not token:
                continue
            floor = zh_floor if re.search(r"[\u4e00-\u9fff]", token) else en_floor
            if len(token) < floor:
                continue
            clean_tokens.append(token)
        return clean_tokens

    def ensure_hydrated(self, load_documents):
        """Merge the durable snapshot once, independently of incremental writes."""
        with self._lock:
            if self._hydrated:
                return
            documents = load_documents()

            def identity(doc):
                return tuple(
                    str(doc.metadata.get(k) or "")
                    for k in ("document_id", "ingestion_generation", "source", "chunk_id")
                ) + (doc.page_content,)

            known = {identity(doc) for doc in self._documents}
            missing = []
            for doc in documents:
                key = identity(doc)
                if key not in known:
                    missing.append(doc)
                    known.add(key)
            if missing:
                self.add_documents(missing)
            self._hydrated = True

    def _normalize_text(self, text: str) -> str:
        """Normalize query/document text for robust matching."""
        normalized = text.lower()
        from core.prompts.domain_profile import get_active_profile

        if any("ata" in pattern for pattern in get_active_profile().query_patterns):
            normalized = re.sub(r"\bata[\s\-_:]*([0-9]{2})\b", r"ata\1", normalized)
        return re.sub(r"\s+", " ", normalized).strip()

    def _publish_index(
        self,
        documents: list[Document],
        lengths: list[int],
        postings: dict[str, list[tuple[int, int]]],
    ) -> None:
        """Publish a complete index generation while holding the writer lock."""
        self._documents, self._doc_lengths, self._postings = documents, lengths, postings
        self._avgdl = sum(lengths) / len(documents) if documents else 0.0
        self._index_built = bool(documents)
        log.debug(f"BM25 index built: {len(documents)} docs, {len(postings)} terms")

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        allowed_sources: set[str] | frozenset[str] | None = None,
    ) -> list[RetrievalResult]:
        """Rank visible documents using corpus IDF, optionally scoring only allowed sources."""
        from core.retrieval.hybrid_retriever import RetrievalResult

        top_k = top_k or self.config.top_k
        query_tokens = self._tokenize(query)

        if not query_tokens:
            return []

        with self._lock:
            documents, lengths = self._documents, self._doc_lengths
            if not documents:
                log.warning("BM25 index not built or empty")
                return []
            postings, avgdl = self._postings, self._avgdl

        from documents.publication import PublicationUnavailable, select_visible

        k1, b = self.config.k1, self.config.b

        @cache
        def term_weight(tf: int, length: int) -> float:
            denominator = tf + k1 * (1 - b + b * length / avgdl)
            return tf * (k1 + 1) / denominator if denominator > 0 else 0.0

        scores = {}
        for term in query_tokens:
            entries = postings.get(term)
            if not entries:
                continue
            df = len(entries)
            idf = math.log((len(documents) - df + 0.5) / (df + 0.5) + 1)
            if allowed_sources is not None:
                entries = (
                    entry
                    for entry in entries
                    if str(documents[entry[0]].metadata.get("source", "")) in allowed_sources
                )
            for idx, tf in entries:
                weight = term_weight(tf, lengths[idx])
                scores[idx] = scores.get(idx, 0.0) + idf * weight

        ranked = sorted(
            (idx for idx, score in scores.items() if score > 0),
            key=lambda idx: (-scores[idx], idx),
        )
        # 空命中也要实际访问发布表，以便上层区分无结果与服务不可用。
        selection = select_visible([documents[idx] for idx in ranked] if ranked else documents[:1])
        if not selection.available:
            raise PublicationUnavailable("Document publication unavailable")
        visible = {id(doc) for doc in selection.documents}
        hits = [idx for idx in ranked if id(documents[idx]) in visible][:top_k]
        log.debug(f"BM25 retrieved {len(hits)} results for query")
        return [
            RetrievalResult(document=documents[idx], score=scores[idx], source="sparse", rank=rank)
            for rank, idx in enumerate(hits, 1)
        ]

    def clear(self):
        """Clear the index."""
        with self._lock:
            self._publish_index([], [], {})
            self._hydrated = False
        log.debug("BM25 index cleared")

    def remove_by_source(self, source: str):
        """Remove documents matching a source filename and rebuild index."""
        with self._lock:
            if not self._documents or not source:
                return
            keep = [
                i for i, doc in enumerate(self._documents) if doc.metadata.get("source") != source
            ]
            removed = len(self._documents) - len(keep)
            if not removed:
                return
            positions = {old: new for new, old in enumerate(keep)}
            postings = {}
            for term, entries in self._postings.items():
                retained = [(positions[idx], tf) for idx, tf in entries if idx in positions]
                if retained:
                    postings[term] = retained
            self._publish_index(
                [self._documents[i] for i in keep], [self._doc_lengths[i] for i in keep], postings
            )
        log.info(f"BM25 removed {removed} docs for source={source}")

    @property
    def stats(self) -> dict[str, Any]:
        """Get index statistics."""
        with self._lock:
            return {
                "document_count": len(self._documents),
                "term_count": len(self._postings),
                "avg_doc_length": self._avgdl,
                "index_built": self._index_built,
            }


# Module-level instance
_bm25_retriever: BM25Retriever | None = None


def get_bm25_retriever() -> BM25Retriever:
    """Get or create BM25 retriever instance."""
    global _bm25_retriever
    if _bm25_retriever is None:
        _bm25_retriever = BM25Retriever()
    return _bm25_retriever
