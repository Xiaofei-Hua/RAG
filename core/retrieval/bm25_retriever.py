"""
BM25 Retriever for Enterprise RAG Platform

Implements sparse retrieval using BM25 algorithm for keyword matching.
Provides lexical search capability complementary to dense vector search.
"""

from __future__ import annotations

import math
import re
import threading
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from langchain_core.documents import Document

from utils.log_utils import log

if TYPE_CHECKING:
    # RetrievalResult is constructed at runtime via a lazy import inside
    # retrieve(); declared here only for the type annotation.
    from core.retrieval.hybrid_retriever import RetrievalResult

__all__ = ["BM25Retriever"]


@dataclass
class BM25Config:
    """Configuration for BM25 retriever."""

    k1: float = 1.5  # Term frequency saturation
    b: float = 0.75  # Document length normalization
    top_k: int = 5  # Number of results
    # Token-length floors split by script: Chinese tokens (containing CJK) use
    # min_token_length_zh so high-value single-character CJK terms
    # (e.g. 库/表/链/油) survive; English tokens use min_token_length_en to drop
    # single-letter noise. A single min_token_length would mis-handle one or
    # the other (dropping Chinese单字 at >=2, or keeping English 'a' at 1).
    min_token_length_zh: int = 1
    min_token_length_en: int = 2


class BM25Retriever:
    """
    BM25 sparse retriever for keyword-based search.

    BM25 Formula:
        score(D, Q) = Σ IDF(qi) * (f(qi, D) * (k1 + 1)) / (f(qi, D) + k1 * (1 - b + b * |D|/avgdl))

    Features:
    - In-memory index for fast retrieval
    - Chinese text segmentation (jieba)
    - Document persistence support
    """

    def __init__(self, config: BM25Config | None = None):
        """
        Initialize BM25 retriever.

        Args:
            config: BM25 configuration
        """
        self.config = config or BM25Config()
        self._documents: list[Document] = []
        self._doc_lengths: list[int] = []
        self._postings: dict[str, list[tuple[int, int]]] = {}
        self._term_count = 0
        self._avgdl = 0.0
        self._index_built = False
        self._hydrated = False
        # 查询持有一代索引的引用，写操作构造完整新代后再替换。
        self._lock = threading.RLock()

        log.debug("BM25Retriever initialized")

    def add_documents(self, documents: list[Document]):
        """
        Add documents to the BM25 index.

        Args:
            documents: Documents to index
        """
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

        # Try to use jieba for Chinese text
        try:
            import jieba

            tokens = list(jieba.cut(text))
        except ImportError:
            # Visible degradation: jieba missing collapses Chinese into single
            # whole-sentence tokens (no shared terms with documents), silently
            # crippling the sparse retrieval leg. Warn loudly so this never
            # regresses unnoticed again.
            log.warning(
                "jieba not installed, BM25 falling back to regex tokenizer "
                "— Chinese retrieval will be degraded (whole-sentence tokens)"
            )
            tokens = re.findall(r"[a-zA-Z0-9_]+|[\u4e00-\u9fff]+", text.lower())

        # Filter short tokens, with script-aware length floors: CJK-containing
        # tokens keep single chars (泵/阀/轴), latin tokens drop single letters.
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
        # Domain-specific token normalization (e.g. chapter-code unification for
        # a domain that uses such codes). Applied only when the active profile
        # declares such patterns — a no-op for domain-agnostic profiles.
        from core.prompts.domain_profile import get_active_profile

        for pattern in get_active_profile().query_patterns:
            try:
                # Normalize code-style "ATA 32" / "ATA-32" -> "ata32" so the
                # token form matches across query and docs.
                if "ata" in pattern:
                    normalized = re.sub(r"\bata[\s\-_:]*([0-9]{2})\b", r"ata\1", normalized)
            except re.error:
                continue
        # Normalize repeated whitespace
        normalized = re.sub(r"\s+", " ", normalized).strip()
        return normalized

    def _publish_index(self, documents, lengths, postings):
        """Publish a complete index generation while holding the writer lock."""
        self._documents, self._doc_lengths, self._postings = documents, lengths, postings
        if documents:
            self._avgdl = sum(lengths) / len(documents)
            self._term_count = len(postings)
            self._index_built = True
        log.debug(f"BM25 index built: {len(documents)} docs, {len(postings)} terms")

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        allowed_sources: set[str] | frozenset[str] | None = None,
    ) -> list[RetrievalResult]:
        """
        Retrieve documents using BM25 scoring.

        Args:
            query: Search query
            top_k: Number of results
            allowed_sources: Optional source set applied before BM25 scoring.

        Returns:
            List of retrieval results
        """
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
        scores = {}
        for term in query_tokens:
            entries = postings.get(term)
            if not entries:
                continue
            df = len(entries)
            idf = math.log((len(documents) - df + 0.5) / (df + 0.5) + 1)
            for idx, tf in entries:
                denominator = tf + k1 * (1 - b + b * lengths[idx] / avgdl)
                if denominator > 0:
                    scores[idx] = scores.get(idx, 0.0) + idf * (tf * (k1 + 1) / denominator)

        ranked = sorted(
            (
                idx
                for idx, score in scores.items()
                if score > 0
                and (
                    allowed_sources is None
                    or str(documents[idx].metadata.get("source", "")) in allowed_sources
                )
            ),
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
            self._documents, self._doc_lengths = [], []
            self._postings = {}
            self._term_count = 0
            self._avgdl = 0.0
            self._index_built = False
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
                "term_count": self._term_count,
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
