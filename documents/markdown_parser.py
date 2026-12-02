"""Parse Markdown headings and paragraphs into source-aware sections and retrieval chunks."""

from __future__ import annotations

import hashlib
import os
import time
from collections.abc import Iterable, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from langchain_community.document_loaders import UnstructuredMarkdownLoader
from langchain_core.documents import Document
from langchain_experimental.text_splitter import SemanticChunker

from documents.format_parsers import TEXT_SPLIT_SEPARATORS, get_recursive_splitter_type
from utils.log_utils import log


def _get_local_embeddings():
    """Resolve the shared embedding model on first use."""
    from models.embedding_models import get_local_embeddings

    return get_local_embeddings()


def _late_chunking_enabled() -> bool:
    """Whether late chunking is enabled (env LATE_CHUNKING_ENABLED, default true)."""
    return os.getenv("LATE_CHUNKING_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}


RecursiveCharacterTextSplitter = get_recursive_splitter_type()

__all__ = [
    "MarkdownParser",
    "MarkdownParserConfig",
    "ParserStats",
    "TokenCounter",
]


@dataclass(frozen=True)
class MarkdownParserConfig:
    """Configuration for MarkdownParser with sensible defaults."""

    # Loader settings
    loader_mode: str = "elements"
    loader_strategy: str = "fast"
    remove_languages_in_metadata: bool = True

    # Merge settings
    title_path_sep: str = " -> "
    join_content_sep: str = " "
    include_title_without_content: bool = False
    keep_orphan_elements: bool = True

    # Chunk threshold (token first, char fallback)
    chunk_threshold_tokens: int = 1200
    chunk_threshold_chars_fallback: int = 5000

    # Semantic chunker settings
    semantic_breakpoint_threshold_type: str = "percentile"
    semantic_batch_size: int = 8
    keep_original_on_split_error: bool = True

    # Fallback splitter (non-semantic)
    enable_fallback_splitter: bool = True
    fallback_chunk_size_tokens: int = 900
    fallback_chunk_overlap_tokens: int = 120

    # Output metadata keys
    add_source_path_to_metadata: bool = True
    source_path_key: str = "source"
    title_key: str = "title"
    title_path_key: str = "title_path"
    merged_category_value: str = "content"

    # Tokenizer settings
    tokenizer_model_name: str | None = None
    use_tiktoken: bool = True
    tiktoken_http_timeout_s: float = 2.5

    def __post_init__(self) -> None:
        """Validate configuration after initialization."""
        if self.chunk_threshold_tokens <= 0 and self.chunk_threshold_chars_fallback <= 0:
            raise ValueError(
                "chunk_threshold_tokens and chunk_threshold_chars_fallback cannot both be <= 0"
            )
        if self.semantic_batch_size < 1:
            raise ValueError("semantic_batch_size must be >= 1")
        if self.fallback_chunk_size_tokens <= self.fallback_chunk_overlap_tokens:
            raise ValueError("fallback_chunk_size_tokens must be > fallback_chunk_overlap_tokens")
        if self.tiktoken_http_timeout_s <= 0:
            raise ValueError("tiktoken_http_timeout_s must be > 0")


@dataclass
class ParserStats:
    """Statistics collected during parsing."""

    file: str = ""
    loaded_elements: int = 0
    titles: int = 0
    merged_docs: int = 0
    chunked_docs: int = 0
    duplicates_element_id_count: int = 0
    forward_parent_ref_count: int = 0
    orphan_elements_output: int = 0
    semantic_split_input_docs: int = 0
    semantic_split_output_docs: int = 0
    semantic_split_failed_docs: int = 0
    fallback_split_used_docs: int = 0
    tokenizer_model_used: str = ""
    tokenizer_encoding_used: str = ""
    cost_ms: float = 0.0


class TokenCounter:
    """
    Production-safe TokenCounter with offline fallback.

    - Attempts tiktoken for accurate token counting
    - Falls back to approximation (chars/3.2) if tiktoken unavailable
    - Uses timeout protection to avoid hanging in offline environments
    """

    # Approximate chars per token for mixed Chinese/English text
    CHARS_PER_TOKEN_APPROX = 3.2

    def __init__(
        self,
        *,
        embeddings: Any,
        model_hint: str | None,
        use_tiktoken: bool,
        timeout_s: float,
        logger: Any = log,
    ) -> None:
        self._logger = logger
        self._use_tiktoken = use_tiktoken
        self._timeout_s = max(0.1, float(timeout_s))
        self._enc: Any = None

        self.model_used = (
            (model_hint or "").strip()
            or self._infer_model_name_from_embeddings(embeddings)
            or "unknown"
        )
        self.encoding_used = "approx"

        if self._use_tiktoken:
            self._try_init_tiktoken_encoder()

    @staticmethod
    def _infer_model_name_from_embeddings(embeddings: Any) -> str | None:
        """Extract model name from embeddings object."""
        if embeddings is None:
            return None
        for attr in ("model", "model_name", "embedding_model", "openai_model"):
            try:
                value = getattr(embeddings, attr, None)
                if isinstance(value, str) and value.strip():
                    return value.strip()
            except Exception:
                continue
        return None

    def _try_init_tiktoken_encoder(self) -> None:
        """Initialize tiktoken encoder with timeout protection."""
        try:
            import tiktoken  # type: ignore
        except ImportError:
            return

        # Use context manager for safe timeout handling
        with self._patch_requests_timeout():
            try:
                # Try encoding for specific model first
                if self.model_used and self.model_used != "unknown":
                    try:
                        self._enc = tiktoken.encoding_for_model(self.model_used)
                        self.encoding_used = getattr(self._enc, "name", "encoding_for_model")
                        return
                    except Exception:
                        pass

                # Fallback to cl100k_base (common encoding)
                try:
                    self._enc = tiktoken.get_encoding("cl100k_base")
                    self.encoding_used = getattr(self._enc, "name", "cl100k_base")
                except Exception:
                    self._enc = None
                    self.encoding_used = "approx"

            except Exception:
                self._enc = None
                self.encoding_used = "approx"

    @contextmanager
    def _patch_requests_timeout(self) -> Iterable[None]:
        """
        Context manager to temporarily patch requests.get with timeout.

        This avoids hanging forever when tiktoken tries to download resources
        in offline environments.
        """
        try:
            import requests  # type: ignore
        except ImportError:
            yield
            return

        orig_get = requests.get

        def get_with_timeout(*args: Any, **kwargs: Any) -> Any:
            kwargs.setdefault("timeout", self._timeout_s)
            return orig_get(*args, **kwargs)

        requests.get = get_with_timeout  # type: ignore
        try:
            yield
        finally:
            requests.get = orig_get  # type: ignore

    def count(self, text: str) -> int:
        """Count tokens in text, using tiktoken if available, else approximation."""
        if not text:
            return 0

        if self._enc is not None:
            try:
                return len(self._enc.encode(text))
            except Exception:
                pass

        # Approximation: mixed Chinese/English empirical value
        return max(1, int(len(text) / self.CHARS_PER_TOKEN_APPROX))


@dataclass
class _Element:
    """Internal representation of a parsed markdown element."""

    idx: int
    text: str
    metadata: dict[str, Any]
    category: str | None
    element_id: str | None
    parent_id: str | None


class MarkdownParser:
    """Resolve section ancestry in document order and split large sections using the configured fallback."""

    def __init__(
        self,
        *,
        config: MarkdownParserConfig = MarkdownParserConfig(),
        embeddings: Any = None,
        loader_cls: type[UnstructuredMarkdownLoader] = UnstructuredMarkdownLoader,
        splitter_cls: type[SemanticChunker] = SemanticChunker,
        logger: Any = log,
    ) -> None:
        self.cfg = config
        self.log = logger
        # Small documents never enter semantic splitting, so defer the embedding
        # dependency until a large document actually needs it.
        self._embeddings = embeddings
        self._loader_cls = loader_cls
        self._splitter_cls = splitter_cls

        self._token_counter = TokenCounter(
            embeddings=self._embeddings,
            model_hint=self.cfg.tokenizer_model_name,
            use_tiktoken=self.cfg.use_tiktoken,
            timeout_s=self.cfg.tiktoken_http_timeout_s,
            logger=logger,
        )

        # Lazy init: SemanticChunker construction can trigger spaCy downloads
        self._semantic_splitter: Any | None = None
        self._semantic_splitter_attempted = False

        self._fallback_splitter: Any | None = None  # lazy init
        self.last_stats: ParserStats = ParserStats()

    @property
    def semantic_splitter(self):
        """Get semantic splitter (lazy initialization to defer spaCy download)."""
        if not self._semantic_splitter_attempted:
            self._semantic_splitter_attempted = True
            try:
                if self._embeddings is None:
                    self._embeddings = _get_local_embeddings()
                self._semantic_splitter = self._splitter_cls(
                    self._embeddings,
                    breakpoint_threshold_type=self.cfg.semantic_breakpoint_threshold_type,
                )
            except Exception as e:
                self.log.warning(f"SemanticChunker init failed: {e}, will use fallback splitter")
                self._semantic_splitter = None
        return self._semantic_splitter

    def parse_markdown_to_documents(
        self, md_file: str | Path, *, encoding: str = "utf-8"
    ) -> list[Document]:
        """Read, merge and chunk a Markdown file, retaining source and heading metadata."""
        md_path = Path(md_file)
        t0 = time.perf_counter()

        stats = ParserStats(file=str(md_path))
        stats.tokenizer_model_used = self._token_counter.model_used
        stats.tokenizer_encoding_used = self._token_counter.encoding_used

        raw_docs = self._parse_markdown(md_path, encoding=encoding)
        stats.loaded_elements = len(raw_docs)
        self.log.info(
            f"[MarkdownParser] loaded elements = {stats.loaded_elements}, file = {md_path.name}"
        )

        elements, dup_count = self._normalize_elements(raw_docs, md_path)
        stats.duplicates_element_id_count = dup_count

        parent_idx, nearest_title_idx, title_path, title_count, fwd_parent = self._precompute_links(
            elements
        )
        stats.titles = title_count
        stats.forward_parent_ref_count = fwd_parent

        merged_docs, orphan_out = self._merge_by_precomputed(
            elements=elements,
            parent_idx=parent_idx,
            nearest_title_idx=nearest_title_idx,
            title_path=title_path,
        )
        stats.merged_docs = len(merged_docs)
        stats.orphan_elements_output = orphan_out

        chunked_docs, sem_in, sem_out, sem_fail, fb_used = self._chunk_documents(merged_docs)
        stats.chunked_docs = len(chunked_docs)
        stats.semantic_split_input_docs = sem_in
        stats.semantic_split_output_docs = sem_out
        stats.semantic_split_failed_docs = sem_fail
        stats.fallback_split_used_docs = fb_used

        stats.cost_ms = (time.perf_counter() - t0) * 1000
        self.last_stats = stats

        self.log.info(
            f"[MarkdownParser] done "
            f"merged = {stats.merged_docs}, chunked = {stats.chunked_docs} "
            f"dup_element_id = {stats.duplicates_element_id_count} "
            f"forward_parent_ref = {stats.forward_parent_ref_count} "
            f"orphans_out = {stats.orphan_elements_output} "
            f"semantic_in = {sem_in} semantic_out = {sem_out} "
            f"semantic_fail = {sem_fail} fallback_used = {fb_used} "
            f"tokenizer_model = {stats.tokenizer_model_used} "
            f"enc = {stats.tokenizer_encoding_used} "
            f"cost = {stats.cost_ms:.1f}ms file = {md_path.name}"
        )
        return chunked_docs

    def get_last_stats(self) -> dict[str, Any]:
        """Return statistics from the last parse operation."""
        return asdict(self.last_stats)

    def _parse_markdown(self, md_path: Path, *, encoding: str) -> list[Document]:
        """Load markdown file. Uses simple regex parser by default for speed."""
        if not md_path.exists() or not md_path.is_file():
            raise FileNotFoundError(f"Markdown file not found: {md_path}")

        # Prefer simple loader: fast, no external deps (no spaCy download)
        return self._simple_markdown_load(md_path, encoding)

    def _simple_markdown_load(self, md_path: Path, encoding: str) -> list[Document]:
        """Read heading and paragraph elements, retaining their source order and parent IDs."""
        import re

        content = md_path.read_text(encoding=encoding)
        if not content.strip():
            return []
        sections = re.split(r"(^#{1,6}\s+.+$)", content, flags=re.MULTILINE)
        documents = []

        def append(text: str, category: str, element_id: str, parent: str | None):
            documents.append(
                Document(
                    page_content=text,
                    metadata={"category": category, "element_id": element_id, "parent_id": parent},
                )
            )

        if not sections[0].startswith("#"):
            preamble = sections[0].strip()
            if preamble:
                append(preamble, "NarrativeText", "pre_0", None)
            sections = sections[1:]

        stack: list[tuple[int, str]] = []
        for i in range(0, len(sections) - 1, 2):
            heading = sections[i].strip()
            if not heading:
                continue
            level = len(heading) - len(heading.lstrip("#"))
            while stack and stack[-1][0] >= level:
                stack.pop()
            title_id = f"title_{len(documents)}"
            append(
                re.sub(r"^#{1,6}\s+", "", heading),
                "Title",
                title_id,
                stack[-1][1] if stack else None,
            )
            stack.append((level, title_id))
            for paragraph in sections[i + 1].strip().split("\n\n"):
                if text := paragraph.strip():
                    append(text, "NarrativeText", f"text_{len(documents)}", title_id)

        self.log.info(f"Simple markdown loader: {len(documents)} elements from {md_path.name}")
        return documents

    def _clean_metadata(self, metadata: dict[str, Any]) -> dict[str, Any]:
        """Clean and normalize metadata dictionary."""
        result = dict(metadata or {})
        if self.cfg.remove_languages_in_metadata:
            result.pop("languages", None)
        return result

    def _normalize_elements(
        self, docs: Sequence[Document], md_path: Path
    ) -> tuple[list[_Element], int]:
        """Convert raw documents to internal _Element objects."""
        elements: list[_Element] = []
        seen_ids: set[str] = set()
        dup_count = 0

        for idx, doc in enumerate(docs):
            metadata = self._clean_metadata(doc.metadata)

            if self.cfg.add_source_path_to_metadata:
                metadata.setdefault(self.cfg.source_path_key, str(md_path))

            category = metadata.get("category")
            element_id = metadata.get("element_id")
            parent_id = metadata.get("parent_id")

            element_id = element_id if isinstance(element_id, str) and element_id else None
            parent_id = parent_id if isinstance(parent_id, str) and parent_id else None

            if element_id:
                dup_count += element_id in seen_ids
                seen_ids.add(element_id)

            elements.append(
                _Element(
                    idx=idx,
                    text=(doc.page_content or "").strip(),
                    metadata=metadata,
                    category=category,
                    element_id=element_id,
                    parent_id=parent_id,
                )
            )

        return elements, dup_count

    def _precompute_links(
        self, elements: Sequence[_Element]
    ) -> tuple[list[int], list[int], dict[int, str], int, int]:
        """Resolve each element against earlier parents in document order."""
        # 重复 ID 以末次声明为准，即使它位于当前元素之后。
        by_id = {el.element_id: el.idx for el in elements if el.element_id}
        parents = []
        nearest = []
        paths: dict[int, str] = {}
        titles = unresolved = 0
        for el in elements:
            parent = by_id.get(el.parent_id, -1)
            if el.parent_id and not 0 <= parent < el.idx:
                unresolved += 1
                parent = -1
            path = paths.get(parent, "")
            if el.category == "Title":
                titles += 1
                nearest.append(el.idx)
                path = f"{path}{self.cfg.title_path_sep}{el.text}" if path else el.text
            else:
                nearest.append(nearest[parent] if parent >= 0 else -1)
            parents.append(parent)
            if path:
                paths[el.idx] = path
        return parents, nearest, paths, titles, unresolved

    def _merge_by_precomputed(
        self,
        *,
        elements: Sequence[_Element],
        parent_idx: Sequence[int],
        nearest_title_idx: Sequence[int],
        title_path: dict[int, str],
    ) -> tuple[list[Document], int]:
        """Merge elements by title hierarchy using precomputed indices."""
        title_bucket: dict[int, list[str]] = {
            el.idx: [] for el in elements if el.category == "Title"
        }
        out_with_idx: list[tuple[int, Document]] = []
        orphan_out = 0

        # Distribute content to title buckets
        for i, el in enumerate(elements):
            if not el.text or el.category == "Title":
                continue

            # NarrativeText without parent: output directly
            if el.category == "NarrativeText" and not el.parent_id:
                out_with_idx.append(
                    (el.idx, Document(page_content=el.text, metadata=dict(el.metadata)))
                )
                continue

            # Assign to nearest title bucket
            t_idx = nearest_title_idx[i]
            if t_idx in title_bucket:
                title_bucket[t_idx].append(el.text)
            else:
                # Orphan element
                if self.cfg.keep_orphan_elements:
                    metadata = dict(el.metadata)
                    metadata.setdefault("category", el.category or "orphan")
                    out_with_idx.append((el.idx, Document(page_content=el.text, metadata=metadata)))
                    orphan_out += 1

        # Build merged documents
        for t_idx, parts in title_bucket.items():
            t_el = elements[t_idx]
            merged_content = self.cfg.join_content_sep.join(parts).strip()
            t_path = (title_path.get(t_idx) or t_el.text).strip()

            # Skip empty titles if configured
            if not merged_content and not self.cfg.include_title_without_content:
                continue

            # Build page content
            page = t_path if not merged_content else f"{t_path}\n\n{merged_content}"

            # Build metadata
            metadata = dict(t_el.metadata)
            metadata[self.cfg.title_key] = t_el.text
            metadata[self.cfg.title_path_key] = t_path
            metadata["category"] = self.cfg.merged_category_value if merged_content else "Title"
            metadata["idx"] = t_idx
            metadata["resolved_parent_idx"] = parent_idx[t_idx]
            metadata.setdefault("doc_id", self._generate_doc_id(metadata, t_idx, page))

            out_with_idx.append((t_el.idx, Document(page_content=page, metadata=metadata)))

        # Sort by original index to preserve document order
        out_with_idx.sort(key=lambda x: x[0])
        return [doc for _, doc in out_with_idx], orphan_out

    @staticmethod
    def _generate_doc_id(metadata: dict[str, Any], idx: int, text: str) -> str:
        """Generate a stable document ID using SHA256 (truncated)."""
        source = str(metadata.get("source", ""))
        content_head = text[:256]
        raw = f"{source}#{idx}#{content_head}".encode("utf-8", errors="ignore")
        # Use first 16 chars of SHA256 for shorter but still unique ID
        return hashlib.sha256(raw).hexdigest()[:16]

    def _is_over_threshold(self, text: str) -> bool:
        """Check if text exceeds the configured token/char threshold."""
        if not text:
            return False

        if self.cfg.chunk_threshold_tokens > 0:
            return self._token_counter.count(text) > self.cfg.chunk_threshold_tokens

        return len(text) > self.cfg.chunk_threshold_chars_fallback

    def _ensure_fallback_splitter(self) -> None:
        """
        Initialize fallback splitter with token-aware length function.

        Note: Uses length_function instead of from_tiktoken_encoder() to avoid
        potential hanging in offline environments.
        """
        if self._fallback_splitter is not None:
            return

        if not self.cfg.enable_fallback_splitter or RecursiveCharacterTextSplitter is None:
            return

        self._fallback_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.cfg.fallback_chunk_size_tokens,
            chunk_overlap=self.cfg.fallback_chunk_overlap_tokens,
            length_function=self._token_counter.count,  # Token-aware with fallback
            separators=list(TEXT_SPLIT_SEPARATORS),
        )

    def _maybe_apply_late_chunking(self, parent: Document, pieces: list[Document]) -> None:
        """Pool parent token spans for dense vectors and fall back to per-chunk embedding on failure."""
        if not pieces:
            return
        try:
            if not _late_chunking_enabled():
                return
            emb = _get_local_embeddings()
        except Exception:  # noqa: BLE001 — late chunking is opt-in, never fatal
            return

        # Only BGEM3Embeddings supports encode_late_chunked.
        if not hasattr(emb, "encode_late_chunked"):
            return

        parent_text = parent.page_content or ""
        if not parent_text:
            return

        # F-08: reconstruct char spans via sequential cursor search.
        spans: list[tuple[int, int]] = []
        cursor = 0
        for piece in pieces:
            chunk_text = piece.page_content or ""
            if not chunk_text:
                spans.append((cursor, cursor))
                continue
            idx = parent_text.find(chunk_text, cursor)
            if idx == -1:
                # Splitter normalised whitespace/newlines → substring not found.
                # F-08 degradation: skip late chunking for this whole section.
                self.log.debug(
                    "[MarkdownParser] late chunking skipped (span reconstruction failed)"
                )
                return
            spans.append((idx, idx + len(chunk_text)))
            cursor = idx + len(chunk_text)

        try:
            dense_vecs = emb.encode_late_chunked(parent_text, spans)
        except Exception as e:  # noqa: BLE001 — F-06 OOM / model failure → degrade
            self.log.warning(f"[MarkdownParser] late chunking failed, degrading to per-chunk: {e}")
            return

        for piece, vec in zip(pieces, dense_vecs):
            if vec:
                piece.metadata["_late_chunk_dense"] = vec

    def _chunk_documents(
        self, docs: Sequence[Document]
    ) -> tuple[list[Document], int, int, int, int]:
        """Return chunks and counts for semantic inputs, outputs, failures and fallback splits."""
        small: list[Document] = []
        large: list[Document] = []

        # parent_store small-to-big wiring (Stage B): every input doc is a
        # "parent" section; chunks split from it carry its parent_id so
        # expand_to_parents can swap them back for full-section context at
        # retrieval time. compute once here so all split branches inherit it.
        from documents.parent_store import get_parent_store, make_parent_id

        parent_store = get_parent_store()

        def _parent_id_for(doc: Document) -> str | None:
            source = doc.metadata.get("source") or ""
            section_index = doc.metadata.get("idx")
            if not source or section_index is None:
                return None
            pid = make_parent_id(source, section_index)
            try:
                parent_store.store(
                    pid,
                    content=doc.page_content,
                    source=source,
                    title=doc.metadata.get("title", ""),
                )
            except Exception as e:
                self.log.warning(f"[MarkdownParser] parent_store write failed: {e}")
            return pid

        for doc in docs:
            text = doc.page_content or ""
            if text:
                (large if self._is_over_threshold(text) else small).append(doc)

        semantic_in = len(large)
        semantic_out = 0
        semantic_fail = 0
        fallback_used = 0

        # small docs are kept as-is; tag each with its own parent_id (parent = self).
        result: list[Document] = []
        for doc in small:
            pid = _parent_id_for(doc)
            if pid:
                doc.metadata["parent_id"] = pid
            result.append(doc)

        if not large:
            return result, 0, 0, 0, 0

        splitter = self.semantic_splitter

        # Split each parent doc individually (not batched) so we can reliably tag
        # the resulting chunks with the parent's parent_id for small-to-big
        # expand. Batching loses the doc->chunks mapping.
        for doc in large:
            pid = _parent_id_for(doc)
            pieces: list[Document] = []
            split_done = False

            if splitter is not None:
                try:
                    pieces = splitter.split_documents([doc])
                    semantic_out += len(pieces)
                    split_done = True
                except Exception as e:
                    semantic_fail += 1
                    self.log.warning(f"[MarkdownParser] semantic split failed for doc: {e}")

            if not split_done:
                self._ensure_fallback_splitter()
                if self._fallback_splitter is not None:
                    try:
                        pieces = self._fallback_splitter.split_documents([doc])
                        fallback_used += 1
                        split_done = True
                    except Exception as e2:
                        self.log.warning(f"[MarkdownParser] fallback split failed: {e2}")

            if not pieces and self.cfg.keep_original_on_split_error:
                pieces = [doc]

            # Late chunking (docs/specs/retrieval-backend-modernization §3.5):
            # embed the full parent section once, then mean-pool per chunk span
            # so each chunk carries global section context. F-05: dense only;
            # sparse stays per-chunk (lexical BoW needs per-doc term frequency).
            # F-08: char spans via sequential cursor search over the parent text.
            self._maybe_apply_late_chunking(doc, pieces)

            for piece in pieces:
                if pid:
                    piece.metadata["parent_id"] = pid
                result.append(piece)

        return result, semantic_in, semantic_out, semantic_fail, fallback_used


if __name__ == "__main__":
    file_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "md", "tech_report_0tfhhamx.md"
    )

    parser = MarkdownParser(
        config=MarkdownParserConfig(
            chunk_threshold_tokens=1200,
            chunk_threshold_chars_fallback=5000,
            semantic_batch_size=8,
            enable_fallback_splitter=True,
            use_tiktoken=True,
            tiktoken_http_timeout_s=2.5,
        )
    )

    docs = parser.parse_markdown_to_documents(file_path, encoding="utf-8")
    print(f"Final docs: {len(docs)}")
    print("Stats:", parser.get_last_stats())
