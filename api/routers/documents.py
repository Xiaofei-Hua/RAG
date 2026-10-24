"""
Documents Router for Enterprise RAG Platform

Handles document upload, management, and indexing.
Uses SQLite-backed registry for persistent document tracking.
"""

from __future__ import annotations

import hashlib
import os
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from langchain_core.documents import Document
from pydantic import BaseModel

from api.routers.admin import require_admin
from documents.document_registry import DocumentStatus, get_document_registry
from documents.originals import (
    original_available,
    original_path,
    read_original,
    remove_original,
    save_original,
)
from utils.env_utils import GRAPH_RAG_ENABLED
from utils.log_utils import log

router = APIRouter()

# Module-level upload temp directory (B6). Exposed so tests/conftest.py's
# tmp_data_dir fixture can redirect it to tmp_path, keeping uploads hermetic
# (previously hardcoded "/tmp" leaked temp files when the background cleanup
# was mocked out). Conforms to AGENTS.md §6/§10 persistence-path contract.
UPLOAD_TMP_DIR = "/tmp"
LEGACY_MD_DIR = str(Path(__file__).resolve().parents[2] / "md")

# Max accepted upload size (bytes). Env-configurable; default 50 MB. Checked
# before reading the body so an oversized upload can't exhaust RAM (B10).
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(50 * 1024 * 1024)))


# =============================================================================
# Models
# =============================================================================


class DocumentInfo(BaseModel):
    """Document information model."""

    id: str
    filename: str
    status: DocumentStatus
    chunks: int = 0
    created_at: float
    size_bytes: int = 0
    file_hash: str = ""
    original_available: bool = False


class DocumentListResponse(BaseModel):
    """Document list response."""

    documents: list[DocumentInfo]
    total: int


class UploadResponse(BaseModel):
    """Document upload response."""

    id: str
    filename: str
    status: DocumentStatus
    message: str


# =============================================================================
# Helpers
# =============================================================================


def _compute_file_hash(content: bytes) -> str:
    """Compute SHA256 hash of file content."""
    return hashlib.sha256(content).hexdigest()


def _secure_filename(filename: str) -> str:
    """
    Sanitise a user-supplied filename for safe use in a filesystem path.

    Strips directory components and path separators so that a name like
    ``../../etc/x.md`` cannot escape the destination directory. Falls back to
    a generic name when nothing safe remains. The original (sanitised) name
    is still used for display/duplicate-detection.
    """
    import os
    import re

    if not filename:
        return "upload"
    # Take the basename only (handles both / and \ and any leading ../).
    name = os.path.basename(filename.replace("\\", "/"))
    # Drop any remaining path separators / dots-only / control chars.
    name = re.sub(r"[\/\x00-\x1f]", "_", name)
    # Collapse ".." sequences that survived.
    name = name.replace("..", "_")
    name = name.strip(". ") or "upload"
    return name


def _escape_filter_value(value: str) -> str:
    """Escape special characters in Milvus filter expression values."""
    return value.replace("\\", "\\\\").replace('"', '\\"')


_SMALL_DOCUMENT_CHAR_LIMIT = 3840


def _pack_plaintext_documents(content: str, source: str) -> list[Document]:
    """Keep adjacent paragraphs together within the existing parent budget."""
    documents: list[Document] = []
    current = ""
    for paragraph in content.split("\n\n"):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if current and len(current) + 2 + len(paragraph) > _SMALL_DOCUMENT_CHAR_LIMIT:
            documents.append(Document(page_content=current, metadata={"source": source}))
            current = ""
        current = f"{current}\n\n{paragraph}" if current else paragraph
    if current:
        documents.append(Document(page_content=current, metadata={"source": source}))
    return documents


def _split_documents(documents: list[Document]) -> list[Document]:
    """Split documents using semantic chunking with fallback.

    Mirrors MarkdownParser's two-stage strategy:
    1. Small docs (< ~1200 tokens) are kept intact.
    2. Large docs are split by SemanticChunker (embedding-based breakpoints).
    3. On failure, fall back to RecursiveCharacterTextSplitter.
    """
    try:
        from langchain_experimental.text_splitter import SemanticChunker
    except ImportError:
        SemanticChunker = None  # type: ignore

    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except ImportError:
        try:
            from langchain.text_splitter import (
                RecursiveCharacterTextSplitter,  # type: ignore[no-redef]
            )
        except ImportError:
            RecursiveCharacterTextSplitter = None  # type: ignore

    # Stage 1: separate small docs (keep intact) from large docs (need splitting)
    small: list[Document] = []
    large: list[Document] = []
    for doc in documents:
        text = doc.page_content or ""
        if not text:
            continue
        # Threshold: ~1200 tokens. Mixed Chinese/English ≈ 3.2 chars/token.
        if len(text) > _SMALL_DOCUMENT_CHAR_LIMIT:
            large.append(doc)
        else:
            small.append(doc)

    # parent_store small-to-big wiring (Stage B): tag each parent doc's chunks
    # with parent_id so expand_to_parents can swap them for full-doc context.
    import hashlib

    from documents.parent_store import get_parent_store, make_parent_id

    parent_store = get_parent_store()

    def _tag_parent(doc: Document) -> str | None:
        source = doc.metadata.get("source") or ""
        if not source:
            return None
        # Stable int section index from the content hash (make_parent_id
        # requires an int). Same doc -> same pid (idempotent INSERT OR REPLACE).
        content_hash = hashlib.sha1(doc.page_content.encode()).hexdigest()[:8]
        section_index = int(content_hash, 16)
        pid = make_parent_id(source, section_index)
        try:
            parent_store.store(pid, content=doc.page_content, source=source, title="")
        except Exception as e:
            log.warning(f"parent_store write failed: {e}")
        return pid

    # small docs are kept intact; tag each with its own parent_id (parent = self)
    result: list[Document] = []
    for doc in small:
        pid = _tag_parent(doc)
        if pid:
            doc.metadata["parent_id"] = pid
        result.append(doc)

    if not large:
        return result

    # Stage 2: semantic chunking for large docs
    semantic_splitter = None
    if SemanticChunker is not None:
        try:
            from models.embedding_models import get_local_embeddings

            embeddings = get_local_embeddings()
            semantic_splitter = SemanticChunker(
                embeddings,
                breakpoint_threshold_type="percentile",
            )
        except Exception as e:
            log.debug(f"SemanticChunker init failed: {e}")

    # Stage 3: recursive fallback splitter (if semantic unavailable/failed)
    recursive_splitter = None
    if RecursiveCharacterTextSplitter is not None:
        recursive_splitter = RecursiveCharacterTextSplitter(
            chunk_size=900,
            chunk_overlap=120,
            separators=[
                "\n\n",
                "\n",
                "。",
                "！",
                "？",
                ".",
                "!",
                "?",
                "；",
                ";",
                "，",
                ",",
                " ",
                "",
            ],
        )

    # Split each large parent doc individually so chunks can be tagged with the
    # parent's parent_id (batched split loses the doc->chunks mapping).
    for doc in large:
        pid = _tag_parent(doc)
        pieces: list[Document] = []
        if semantic_splitter is not None:
            try:
                pieces = semantic_splitter.split_documents([doc])
                log.info(f"Semantic split: 1 doc -> {len(pieces)} chunks")
            except Exception as e:
                log.warning(f"Semantic split failed for doc: {e}")
                pieces = []
        if not pieces and recursive_splitter is not None:
            try:
                pieces = recursive_splitter.split_documents([doc])
                log.info(f"Fallback split: 1 doc -> {len(pieces)} chunks")
            except Exception as e2:
                log.warning(f"Fallback split failed: {e2}")
                pieces = []
        if not pieces:
            pieces = [doc]
        for piece in pieces:
            if pid:
                piece.metadata["parent_id"] = pid
            result.append(piece)

    return result


def _recover_stale_processing(registry, filename: str, file_hash: str, *, lease_held=False) -> None:
    """
    Flip orphaned ``processing`` rows to ``failed`` (B7).

    A background indexing task that dies (process killed, exception before the
    status update) leaves its registry row in ``processing`` forever, which
    then blocks any re-upload of the same content. We treat a ``processing``
    row older than the stale threshold as dead: marking it ``failed`` lets a
    fresh upload proceed. Never raises — recovery is best-effort.
    """
    import time

    # Stale threshold: a healthy index of a single doc completes well under a
    # minute; anything still processing past this is almost certainly orphaned.
    stale_seconds = 120.0
    now = time.time()
    for row in (registry.find_by_filename(filename), registry.find_by_file_hash(file_hash)):
        if not row:
            continue
        if row.get("status") != "processing":
            continue
        created = row.get("created_at")
        if isinstance(created, int | float) and (now - float(created)) > stale_seconds:
            lease = None
            try:
                if not lease_held:
                    lease = registry.acquire_upload(row["filename"], row["file_hash"])
                registry.update_status(row["id"], "failed")
                log.warning(
                    f"Recovered stale 'processing' doc {row.get('id')} "
                    f"(age {now - float(created):.0f}s) -> failed"
                )
            except Exception as e:  # noqa: BLE001
                log.debug(f"stale-processing recovery skipped: {e}")
            finally:
                if lease is not None:
                    lease.close()


def _check_duplicate(filename: str, file_hash: str, *, recover=True) -> str | None:
    """
    Check if a file already exists in the vector database or registry.

    Returns an error message if duplicate found, None otherwise. A registry
    record stuck in ``processing`` for longer than the stale threshold is
    treated as an orphaned background task (B7): it is flipped to ``failed``
    and does NOT block re-upload, so a dead worker never wedges the doc.
    """
    # Check registry first (fast, always available)
    registry = get_document_registry()

    # B7: recover orphaned "processing" rows before they block uploads.
    if recover:
        _recover_stale_processing(registry, filename, file_hash)

    existing_by_name = registry.find_by_filename(filename)
    if existing_by_name and (
        existing_by_name["status"] != "failed" or existing_by_name["file_hash"] != file_hash
    ):
        return f"文件 '{filename}' 已上传过，请勿重复上传"

    existing_by_hash = registry.find_by_file_hash(file_hash)
    if existing_by_hash and existing_by_hash["status"] != "failed":
        return f"相同内容的文件已存在（来源: {existing_by_hash.get('filename', '未知')}），请勿重复上传"

    if any(
        row and row["status"] == "failed" and row["file_hash"] == file_hash
        for row in (existing_by_name, existing_by_hash)
    ):
        return None  # 持 lease 的统一恢复管线负责撤销可见、清理并验证残留。

    # Also check Milvus (for data from previous sessions)
    try:
        from documents.milvus_db import get_milvus_manager

        manager = get_milvus_manager()

        safe_name = _escape_filter_value(filename)
        safe_hash = _escape_filter_value(file_hash)

        results = manager.query(
            filter_expr=f'source == "{safe_name}"',
            output_fields=["source"],
            limit=1,
        )
        if results:
            return f"文件 '{filename}' 已上传过，请勿重复上传"

        results = manager.query(
            filter_expr=f'file_hash == "{safe_hash}"',
            output_fields=["source"],
            limit=1,
        )
        if results:
            existing_name = results[0].get("source", "未知")
            return f"相同内容的文件已存在（来源: {existing_name}），请勿重复上传"

    except Exception as e:
        log.debug(f"Milvus duplicate check skipped: {e}")
        if existing_by_name or existing_by_hash:
            raise HTTPException(503, "无法确认已有索引状态，请稍后重试") from e

    return None


# =============================================================================
# Endpoints
# =============================================================================


@router.post("/upload", response_model=UploadResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
):
    """
    Upload and process a document.

    Supported formats: .md, .txt, .pdf, .docx, .pptx, .html, .htm
    (DOCX/PPTX/HTML require their optional libs: python-docx, python-pptx,
    beautifulsoup4.)
    """
    allowed_extensions = {".md", ".txt", ".pdf", ".docx", ".pptx", ".html", ".htm"}
    filename = _secure_filename(file.filename or "unknown")
    if len(filename.encode("utf-8")) > 500:
        raise HTTPException(400, "文件名过长，请使用不超过 500 字节的名称")
    ext = os.path.splitext(filename)[1].lower()

    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=400, detail=f"Unsupported file type: {ext}. Allowed: {allowed_extensions}"
        )

    # Reject oversized uploads BEFORE reading the body into memory (B10).
    # file.size comes from Content-Length when available; the post-read len()
    # check below is a backstop for requests that omit/spoof Content-Length.
    declared_size = getattr(file, "size", None)
    if declared_size is not None and declared_size > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "文件过大")

    doc_id = str(uuid.uuid4())[:8]
    log.info(f"Uploading document: {filename} (id={doc_id})")

    lease = None
    claimed = False
    temp_path = None
    try:
        content = await file.read()
        size = len(content)
        if size > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "文件过大")
        file_hash = _compute_file_hash(content)

        # Check for duplicates
        registry = get_document_registry()
        try:
            lease = registry.acquire_upload(filename, file_hash)
        except BlockingIOError as exc:
            raise HTTPException(409, "文档正在处理，请稍后重试") from exc
        _recover_stale_processing(registry, filename, file_hash, lease_held=True)
        duplicate_msg = _check_duplicate(filename, file_hash, recover=False)
        if duplicate_msg:
            log.warning(f"Duplicate upload rejected: {filename} (hash={file_hash[:16]}...)")
            raise HTTPException(status_code=409, detail=duplicate_msg)

        # Save temporarily — sanitise the filename to prevent path traversal
        # (a user-supplied name like ../../etc/x must not escape /tmp). The
        # sanitised name is also used as the document source/registry name so
        # path fragments don't leak into chunk metadata or the listing.
        try:
            row = registry.claim_upload(doc_id, filename, file_hash, size, time.time())
        except ValueError as exc:
            raise HTTPException(409, "文档已存在或正在处理") from exc
        doc_id, safe_name = row["id"], row["filename"]
        claimed = True
        temp_path = str(save_original(row, content))

        # Process in background
        background_tasks.add_task(
            _process_claimed_document,
            doc_id,
            temp_path,
            safe_name,
            file_hash,
            lease,
        )
        lease = None

        return UploadResponse(
            id=doc_id,
            filename=safe_name,
            status="processing",
            message="Document uploaded and processing started",
        )

    except HTTPException:
        raise
    except Exception as e:
        log.error(f"Failed to upload document: {e}")
        raise HTTPException(status_code=500, detail="服务暂时不可用，请稍后重试")
    finally:
        if lease is not None:
            try:
                if claimed:
                    registry.update_status(doc_id, "failed")
            finally:
                lease.close()


def _process_claimed_document(doc_id, file_path, filename, file_hash, lease):
    """Keep the upload lease alive even when processing fails before initialization."""
    try:
        _process_document(doc_id, file_path, filename, file_hash)
    finally:
        lease.close()


def _extract_graph_if_enabled(documents: list[Document], source: str, file_hash: str) -> None:
    """Run GraphRAG entity/relation extraction at ingestion time.

    Gated by ``GRAPH_RAG_ENABLED`` (REQ-GR-008, default off → no-op). On any
    failure the main ingestion path is unaffected: the doc is already indexed
    in Milvus + BM25, so graph extraction is strictly additive (REQ-GR-003).
    The shared retrieval-cache version is bumped so new graph hits are visible.
    """
    if not GRAPH_RAG_ENABLED:
        return
    try:
        from documents.graph_extractor import get_graph_extractor
        from documents.graph_store import get_graph_store
        from models.embedding_models import get_embeddings
        from utils.env_utils import resolve_embedding_settings

        extractor = get_graph_extractor()
        entities, relations = extractor.extract(documents, source=source, file_hash=file_hash)
        if not entities and not relations:
            return
        # Embed entities with the shared BGE singleton so graph cosine matches
        # the dense leg's vector space.
        emb = get_embeddings()
        embedding_settings = resolve_embedding_settings()
        texts = [e.name for e in entities]
        vectors = emb.embed_documents(texts) if texts else []
        for e, v in zip(entities, vectors, strict=False):
            e.embedding = v
        # Use the ACTUAL returned dimension, not the env-configured one: if the
        # embedding model was swapped (e.g. BGE-small → BGE-large), the env value
        # is stale but the vectors reflect the live model. Recording the real dim
        # keeps the graph retriever's fingerprint check accurate (F-09).
        actual_dim = len(vectors[0]) if vectors else embedding_settings.dimension
        store = get_graph_store()
        store.upsert(
            entities,
            relations,
            source=source,
            file_hash=file_hash,
            embedding_model=embedding_settings.model_source,
            embedding_dim=actual_dim,
        )
        # Invalidate the graph retriever's cached matrix + the retrieval cache.
        try:
            from core.retrieval.cache import bump_retrieval_cache_version
            from core.retrieval.graph_retriever import get_graph_retriever

            get_graph_retriever().add_documents(documents)
            bump_retrieval_cache_version()
        except Exception as cache_err:  # noqa: BLE001
            log.warning(f"graph cache bump skipped: {cache_err}")
        log.info(f"GraphRAG: {source} → {len(entities)} entities, {len(relations)} relations")
    except Exception as e:  # noqa: BLE001 — never block ingestion
        log.warning(f"GraphRAG extraction skipped for {source}: {e}")


def _remove_graph_if_enabled(source: str) -> bool:
    """Delete a source's graph data + invalidate caches (mirror of BM25 remove)."""
    try:
        from core.retrieval.cache import bump_retrieval_cache_version
        from core.retrieval.graph_retriever import get_graph_retriever
        from documents.graph_store import DEFAULT_DB_PATH, get_graph_store

        if not GRAPH_RAG_ENABLED and not os.path.isfile(DEFAULT_DB_PATH):
            return True

        removed = get_graph_store().remove_by_source(source)
        get_graph_retriever().remove_by_source(source)
        if removed:
            # Self-contained cache bump: delete_document calls BM25's bump BEFORE
            # this function, so a retrieval that raced between the two would
            # rebuild the cache with the now-stale graph hits. Bumping again here
            # (O(1) version increment) guarantees post-deletion queries never
            # serve graph results for the removed source.
            bump_retrieval_cache_version()
            log.info(f"GraphRAG: removed {removed} entities for source={source}")
        return True
    except Exception as e:  # noqa: BLE001
        log.warning(f"GraphRAG cleanup failed for {source}: {e}")
        return False


def _build_raptor_if_enabled(documents: list[Document], source: str, file_hash: str) -> None:
    """Build an additive ready RAPTOR generation; failures never block ingestion."""
    from core.retrieval.raptor_store import raptor_enabled

    if not raptor_enabled():
        return
    try:
        from core.retrieval.cache import bump_retrieval_cache_version, embedding_fingerprint
        from core.retrieval.raptor_store import get_raptor_store
        from models.embedding_models import get_embeddings

        embedding = None
        embedding_identity = "lexical"
        try:
            embedding = get_embeddings()
            embedding_identity = embedding_fingerprint(embedding)
        except Exception as embedding_exc:
            log.warning(
                f"RAPTOR embeddings unavailable for {source}; lexical summaries retained: "
                f"{type(embedding_exc).__name__}"
            )
        get_raptor_store().build_source(
            source,
            documents,
            content_hash=file_hash,
            embedding_fingerprint=embedding_identity,
            embedding=embedding,
        )
        bump_retrieval_cache_version()
    except Exception as exc:  # optional ingestion path
        log.warning(f"RAPTOR build skipped for {source}: {exc}")


def _remove_raptor_if_present(source: str) -> bool:
    """Remove RAPTOR visibility for a deleted source without forcing store creation."""
    try:
        from core.retrieval.raptor_store import RAPTOR_DB_PATH, get_raptor_store, raptor_enabled

        if not raptor_enabled() and not os.path.isfile(RAPTOR_DB_PATH):
            return True
        if get_raptor_store().remove_by_source(source):
            from core.retrieval.cache import bump_retrieval_cache_version

            bump_retrieval_cache_version()
        return True
    except Exception as exc:
        log.warning(f"RAPTOR cleanup failed for {source}: {exc}")
        return False


def _build_visual_if_enabled(
    documents: list[Document],
    file_path: str,
    source: str,
    file_hash: str,
) -> None:
    """Render and index every PDF page as an optional atomic generation."""
    from core.retrieval.visual_retriever import visual_enabled

    if not visual_enabled():
        return
    try:
        from core.retrieval.cache import bump_retrieval_cache_version
        from core.retrieval.visual_retriever import get_visual_retriever

        page_text: dict[int, list[str]] = {}
        for document in documents:
            page = (document.metadata or {}).get("page")
            if isinstance(page, int) and document.page_content.strip():
                page_text.setdefault(page, []).append(document.page_content.strip())
        get_visual_retriever().index_pdf(
            source,
            file_path,
            file_hash,
            ocr_text_by_page={page: "\n".join(texts) for page, texts in page_text.items()},
        )
        bump_retrieval_cache_version()
    except Exception as exc:
        log.warning(f"visual page indexing skipped for {source}: {exc}")


def _remove_visual_if_present(source: str) -> bool:
    try:
        from core.retrieval.visual_retriever import (
            VISUAL_INDEX_PATH,
            get_visual_retriever,
            visual_enabled,
        )

        if not visual_enabled() and not os.path.isfile(VISUAL_INDEX_PATH):
            return True
        if get_visual_retriever().remove_by_source(source):
            from core.retrieval.cache import bump_retrieval_cache_version

            bump_retrieval_cache_version()
        return True
    except Exception as exc:
        log.warning(f"visual page cleanup failed for {source}: {exc}")
        return False


def _cleanup_indexed_document(document, registry, manager):
    from core.retrieval.bm25_retriever import get_bm25_retriever
    from core.retrieval.cache import bump_retrieval_cache_version
    from documents.parent_store import get_parent_store

    try:
        manager.delete_document_rows(
            document["id"], (document["filename"], str(Path(LEGACY_MD_DIR) / document["filename"]))
        )
        for source in (document["filename"], str(Path(LEGACY_MD_DIR) / document["filename"])):
            get_bm25_retriever().remove_by_source(source)
            for cleanup in (
                _remove_graph_if_enabled,
                _remove_raptor_if_present,
                _remove_visual_if_present,
            ):
                if not cleanup(source):
                    raise RuntimeError("Derived index cleanup incomplete")
        get_parent_store().remove_document(
            document["id"], registry.list_all(skip=0, limit=max(1, registry.count()))
        )
    finally:
        bump_retrieval_cache_version()


def _tag_generation(documents, document, generation):
    from documents.parent_store import get_parent_store

    parents = get_parent_store()
    raw_ids = [doc.metadata["parent_id"] for doc in documents if doc.metadata.get("parent_id")]
    existing = parents.get_many(raw_ids)
    for index, doc in enumerate(documents):
        raw_parent = doc.metadata.get("parent_id")
        if raw_parent in existing:
            parent = existing[raw_parent]
            parent_id = hashlib.sha256(
                f"{document['id']}:{generation}:{raw_parent}".encode()
            ).hexdigest()[:32]
            parents.store(parent_id, parent["content"], document["filename"], parent["title"])
            doc.metadata["parent_id"] = parent_id
        elif raw_parent:
            doc.metadata.pop("parent_id", None)
        doc.metadata.update(
            {
                "source": document["filename"],
                "file_hash": document["file_hash"],
                "document_id": document["id"],
                "ingestion_generation": generation,
                "chunk_id": hashlib.sha256(
                    f"{document['id']}:{index}:{doc.page_content}".encode()
                ).hexdigest()[:32],
            }
        )
    parents.remove_ids(raw_ids)


def _process_document(doc_id: str, file_path: str, filename: str, file_hash: str):
    """Process and index a document (background task)."""
    registry = get_document_registry()
    manager = None
    try:
        log.info(f"Processing document: {doc_id}")
        document = registry.get(doc_id)
        if (
            document is None
            or document["file_hash"] != file_hash
            or document["filename"] != filename
        ):
            raise ValueError("Document identity mismatch")
        generation = uuid.uuid4().hex
        registry.begin_ingestion(doc_id, generation)
        if Path(file_path).resolve() != original_path(document):
            file_path = str(save_original(document, Path(file_path).read_bytes()))
        read_original(document)
        from documents.milvus_db import get_milvus_manager

        manager = get_milvus_manager()
        _cleanup_indexed_document(document, registry, manager)

        ext = os.path.splitext(filename)[1].lower()

        if ext == ".md":
            from documents.markdown_parser import MarkdownParser

            parser = MarkdownParser()
            documents = parser.parse_markdown_to_documents(file_path)
        elif ext == ".pdf":
            from documents.pdf_parser import parse_pdf_to_documents

            documents = parse_pdf_to_documents(file_path, filename)
            documents = _split_documents(documents)
        elif ext in (".docx", ".pptx", ".html", ".htm"):
            # Multi-format parsers (optional libs). Falls back to text on error.
            try:
                from documents.format_parsers import parse_by_extension

                documents = parse_by_extension(file_path, source=filename)
                documents = _split_documents(documents)
            except RuntimeError as fmt_err:
                log.warning(f"Multi-format parse failed ({ext}), skipping: {fmt_err}")
                raise
        else:
            with open(file_path, encoding="utf-8") as f:
                content = f.read()
            documents = _split_documents(_pack_plaintext_documents(content, filename))

        if not documents:
            raise ValueError("Document has no indexable chunks")
        _tag_generation(documents, document, generation)

        # Contextual indexing is opt-in and must target an isolated/new
        # collection. Prepare once so Milvus dense/native-sparse and BM25 use
        # the same index_text while page_content remains original display text.
        from core.retrieval.contextual_text import contextualize_documents_if_enabled

        documents = contextualize_documents_if_enabled(documents)
        registry.set_manifest(doc_id, generation, [doc.metadata["chunk_id"] for doc in documents])

        # Index into Milvus
        result = manager.add_documents(documents)
        if (
            type(result.get("inserted")) is not int
            or result["inserted"] != len(documents)
            or result.get("failed") != 0
            or result.get("total") != len(documents)
            or result.get("write_outcome_unknown") is not False
        ):
            raise ValueError("Document ingestion is incomplete")
        if manager.verify_documents(documents) is not True:
            raise ValueError("Document readback is unverified")
        from core.retrieval.cache import bump_retrieval_cache_version

        bump_retrieval_cache_version()

        from core.retrieval.bm25_retriever import get_bm25_retriever

        get_bm25_retriever().add_documents(documents)

        # GraphRAG extraction (docs/specs/graphrag). Opt-in via GRAPH_RAG_ENABLED;
        # failure never blocks main ingestion — the doc is already in Milvus/BM25.
        _extract_graph_if_enabled(documents, filename, file_hash)
        _build_raptor_if_enabled(documents, filename, file_hash)
        if ext == ".pdf":
            _build_visual_if_enabled(documents, file_path, filename, file_hash)

        # Update registry
        registry.publish_ingestion(doc_id, generation)
        bump_retrieval_cache_version()
        log.info(f"Document processed: {doc_id}, chunks={len(documents)}")

    except Exception as e:
        log.error(f"Failed to process document {doc_id}: {e}")
        registry.retire(doc_id, "failed")
    finally:
        if manager is not None and callable(getattr(manager, "close", None)):
            manager.close()


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    skip: int = 0,
    limit: int = Query(20, ge=1, le=200),
):
    """List all documents."""
    registry = get_document_registry()
    docs = registry.list_all(skip=skip, limit=limit)
    return DocumentListResponse(
        documents=[DocumentInfo(**d, original_available=original_available(d)) for d in docs],
        total=registry.count(),
    )


@router.get("/{doc_id}", response_model=DocumentInfo)
async def get_document(doc_id: str):
    """Get document details."""
    registry = get_document_registry()
    doc = registry.get(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentInfo(**doc, original_available=original_available(doc))


@router.get("/{doc_id}/original")
def download_original(doc_id: str, file_hash: str | None = None, _: None = Depends(require_admin)):
    from urllib.parse import quote

    document = get_document_registry().get(doc_id)
    if document is None:
        raise HTTPException(404, "原件不存在")
    if file_hash is not None and file_hash != document["file_hash"]:
        raise HTTPException(409, "引用版本与原件不一致")
    try:
        content = read_original(document)
    except (FileNotFoundError, KeyError):
        raise HTTPException(404, "原件不可用") from None
    except (ValueError, OSError):
        raise HTTPException(409, "原件完整性校验失败") from None
    return Response(
        content,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''"
            + quote(document["filename"], safe=""),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.delete("/{doc_id}")
async def delete_document(doc_id: str, _: None = Depends(require_admin)):
    """Delete a document from registry, Milvus, and BM25."""
    registry = get_document_registry()
    doc = registry.get(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    lease = None
    try:
        try:
            lease = registry.acquire_upload(doc["filename"], doc.get("file_hash", ""))
        except BlockingIOError as exc:
            raise HTTPException(409, "文档正在处理，请稍后重试") from exc
        from documents.milvus_db import get_milvus_manager

        registry.retire(doc_id)
        manager = get_milvus_manager()
        try:
            _cleanup_indexed_document(doc, registry, manager)
        finally:
            if callable(getattr(manager, "close", None)):
                manager.close()
        remove_original(doc)
        registry.delete(doc_id)
        return {"status": "success", "message": f"Document {doc_id} deleted"}
    except HTTPException:
        raise
    except Exception as exc:
        log.warning("Document delete incomplete: {}", type(exc).__name__)
        raise HTTPException(503, "文档删除未完成，请稍后重试") from exc
    finally:
        if lease is not None:
            lease.close()


@router.post("/reindex")
async def reindex_all_documents(background_tasks: BackgroundTasks):
    """Reindex all markdown files from the md/ directory."""
    background_tasks.add_task(_reindex_all)
    return {
        "status": "success",
        "message": "Reindexing started in background",
    }


def _reindex_all():
    """Rebuild preserved originals with stable identities and per-document leases."""
    registry = get_document_registry()
    for path in sorted(Path(LEGACY_MD_DIR).glob("*.md")):
        filename = path.name
        content = path.read_bytes()
        digest = _compute_file_hash(content)
        try:
            with registry.acquire_upload(filename, digest):
                existing = registry.find_by_filename(filename)
                if registry.source_deleted(filename, existing["id"] if existing else None) or (
                    existing is not None and original_available(existing)
                ):
                    continue
                if existing is not None and existing["file_hash"] not in ("", digest):
                    log.warning("Legacy original differs from registered version")
                    continue
                doc_id = existing["id"] if existing else uuid.uuid4().hex[:8]
                registry.put(doc_id, filename, "failed", 0, time.time(), len(content), digest)
                save_original(registry.get(doc_id), content)
        except BlockingIOError:
            continue
    for document in registry.list_all(skip=0, limit=max(1, registry.count())):
        try:
            with registry.acquire_upload(document["filename"], document["file_hash"]):
                document = registry.get(document["id"])
                if document is None or registry.source_deleted(
                    document["filename"], document["id"]
                ):
                    continue
                if not original_available(document):
                    registry.retire(document["id"], "failed")
                    log.warning("Cannot rebuild document without a preserved original")
                    continue
                _process_document(
                    document["id"],
                    str(original_path(document)),
                    document["filename"],
                    document["file_hash"],
                )
        except BlockingIOError:
            log.info("Skipping document with active ingestion lease")
        except Exception as exc:
            log.warning("Document rebuild failed: {}", type(exc).__name__)
