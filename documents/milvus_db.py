"""Manage Milvus collections, validate embedding compatibility and search published document chunks."""

from __future__ import annotations

import gc
import threading
import time
import weakref
from collections.abc import Callable, Sequence
from contextlib import closing, suppress
from dataclasses import dataclass, field
from enum import Enum
from functools import partial, wraps
from typing import Any, TypeVar
from uuid import uuid4

from langchain_core.documents import Document
from pymilvus import DataType, MilvusClient, MilvusException
from pymilvus.client.types import MetricType

from utils import env_utils as settings
from utils.env_utils import COLLECTION_NAME
from utils.log_utils import log

T = TypeVar("T")
F = TypeVar("F", bound=Callable[..., Any])


class SearchMode(Enum):
    """Search mode enumeration."""

    DENSE_ONLY = "dense_only"
    SPARSE_ONLY = "sparse_only"
    HYBRID = "hybrid"


@dataclass
class MilvusConfig:
    """Milvus connection, vector index, search and resource limits for a local deployment."""

    uri: str = field(default_factory=lambda: settings.resolve_milvus_uri())
    collection_name: str = field(
        default_factory=lambda: getattr(settings, "COLLECTION_NAME", "rag_knowledge_base")
    )
    dense_dim: int = field(default_factory=lambda: settings.resolve_embedding_settings().dimension)
    max_text_length: int = 4000  # Reduced from 6000
    max_metadata_length: int = 500  # Reduced from 1000
    batch_size: int = 20  # Small batch size for low memory
    max_retries: int = 3
    retry_delay: float = 2.0  # Longer delay for slow servers
    retry_backoff: float = 2.0
    connection_timeout: float = 60.0  # Longer timeout
    consistency_level: str = "Bounded"  # Less strict than "Strong"

    # Index type + build/search params. AUTOINDEX auto-tunes; HNSW/IVF accept
    # explicit params parsed from env (JSON). See _parse_index_env below.
    index_type: str = ""
    index_params: dict[str, Any] | None = None
    search_params: dict[str, Any] | None = None

    # Extra dynamic-field metadata to return from search (alongside the base
    # text/source/title). These are written as dynamic fields at insert time
    # (e.g. page, content_type, file_hash from PDF parsing). Listing them here
    # makes them visible to retriever formatting / grounding; previously search
    # returned only text/source/title and the rich chunk metadata was lost.
    extra_output_fields: tuple = (
        "page",
        "section",
        "chunk_id",
        "content_type",
        "file_hash",
        "document_id",
        "ingestion_generation",
        "parent_id",
        "title_path",
        "display_text",
        "index_text",
        "contextual_index_version",
        "revision",
        "effective_date",
        "status",
        "authority",
        "document_family",
        "applicability",
    )

    contextual_index: bool = field(
        default_factory=lambda: bool(getattr(settings, "CONTEXTUAL_INDEX_ENABLED", False))
    )
    enable_sparse: bool = field(
        default_factory=lambda: settings.resolve_embedding_settings().sparse_enabled
    )

    def __post_init__(self):
        # Read env vars live (not from cached module constants) so runtime
        # overrides and test monkeypatching take effect.
        import os

        if not self.index_type:
            self.index_type = os.getenv("MILVUS_INDEX_TYPE", "AUTOINDEX") or "AUTOINDEX"
        if self.index_params is None:
            self.index_params = _parse_index_env(os.getenv("MILVUS_INDEX_PARAMS"))
        if self.search_params is None:
            self.search_params = _parse_index_env(os.getenv("MILVUS_SEARCH_PARAMS"))


def _parse_index_env(raw: str | None) -> dict[str, Any] | None:
    """Parse a JSON index/search params env var; None on empty/invalid."""
    if not raw or not raw.strip():
        return None
    import json

    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        log.warning(f"Invalid MILVUS_*_PARAMS JSON, ignored: {raw!r}")
    return None


@dataclass
class SearchResult:
    """Search result container."""

    id: int
    text: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_document(self) -> Document:
        return Document(page_content=self.text, metadata={"score": self.score, **self.metadata})


class MilvusConnectionError(Exception):
    """Connection error."""

    pass


class MilvusOperationError(Exception):
    """Operation error."""

    pass


def retry_on_failure(
    max_retries: int | None = None,
    delay: float | None = None,
    backoff: float | None = None,
    exceptions: tuple[type, ...] = (MilvusException, ConnectionError, TimeoutError),
) -> Callable[[F], F]:
    """Retry decorator with exponential backoff."""

    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(self: MilvusManager, *args: Any, **kwargs: Any) -> Any:
            config = self.config
            _max_retries = max_retries or config.max_retries
            _delay = delay or config.retry_delay
            _backoff = backoff or config.retry_backoff

            last_exception: Exception | None = None
            current_delay = _delay

            for attempt in range(_max_retries + 1):
                try:
                    return func(self, *args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < _max_retries:
                        log.warning(
                            f"{func.__name__} failed (attempt {attempt + 1}): {e}. "
                            f"Retry in {current_delay:.1f}s..."
                        )
                        time.sleep(current_delay)
                        current_delay *= _backoff
                    else:
                        log.error(f"{func.__name__} failed after {_max_retries + 1} attempts")

            raise MilvusOperationError(
                f"{func.__name__} failed after {_max_retries + 1} retries"
            ) from last_exception

        return wrapper  # type: ignore

    return decorator


def _get_embedding_function():
    """
    Reuse the global singleton embedding model, wrapped with a query-embedding
    cache so repeated queries skip the (CPU-bound) embedding call.

    Delegates to models.embedding_models.get_local_embeddings() to ensure
    only one model instance is loaded across the entire process. The cache is
    opt-out via env ``RETRIEVAL_CACHE_ENABLED`` (default on) and only caches
    query embeddings (document embeddings are write-path, not cached).
    """
    from models.embedding_models import get_local_embeddings

    base = get_local_embeddings()

    import os

    if os.getenv("RETRIEVAL_CACHE_ENABLED", "true").lower() in ("1", "true", "yes", "on"):
        try:
            from core.retrieval.cache import cached_embedding_function

            return cached_embedding_function(base)
        except Exception:  # noqa: BLE001 - caching is best-effort
            return base
    return base


def _close_owned_client(client: MilvusClient) -> None:
    with suppress(Exception):
        client.close()


class MilvusManager:
    """Lazily connect to Milvus and the configured embedding model."""

    def __init__(self, config: MilvusConfig | None = None) -> None:
        """Initialize with lazy loading."""
        self.config = config or MilvusConfig()
        self._client: MilvusClient | None = None
        self._connection_lock = threading.RLock()
        self._client_finalizer: weakref.finalize | None = None
        self._embedding_fn = None  # Lazy loaded
        self._collection_loaded = False

        log.debug(f"MilvusManager created: {self.config.collection_name}")

    @property
    def client(self) -> MilvusClient:
        """Get Milvus client (lazy initialization)."""
        with self._connection_lock:
            if self._client is None:
                self._connect()
            return self._client

    @property
    def embedding_function(self):
        """Get embedding function (lazy initialization)."""
        if self._embedding_fn is None:
            log.info("Loading embedding model...")
            self._embedding_fn = _get_embedding_function()
            log.info("Embedding model loaded")
        return self._embedding_fn

    def _connect(self) -> None:
        """Connect to Milvus server."""
        with self._connection_lock:
            if self._client is not None:
                return
            try:
                self._client = MilvusClient(
                    uri=self.config.uri,
                    timeout=self.config.connection_timeout,
                    alias=f"rag-{uuid4().hex}",
                )
                self._client_finalizer = weakref.finalize(self, _close_owned_client, self._client)
                log.info(f"Connected to Milvus: {self.config.uri}")
            except Exception as e:
                raise MilvusConnectionError(f"Connection failed: {e}") from e

    def close(self) -> None:
        """Release the loaded collection, client and cached model reference."""
        with self._connection_lock:
            self._close_client(release=True)
            self._embedding_fn = None
        gc.collect()
        log.debug("MilvusManager resources released")

    def _close_client(self, *, release: bool = False) -> None:
        client = self._client
        if client is not None:
            with suppress(Exception):
                if release and self._collection_loaded:
                    client.release_collection(self.config.collection_name)
            if self._client_finalizer is not None:
                self._client_finalizer()
                self._client_finalizer = None
            else:
                _close_owned_client(client)
            self._client = None
            self._collection_loaded = False

    def __enter__(self) -> MilvusManager:
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit - cleanup resources."""
        self.close()

    @retry_on_failure()
    def create_collection(self, drop_if_exists: bool = False) -> bool:
        """Create collection with lightweight schema."""
        log.info(f"Creating collection: {self.config.collection_name}")

        if self.config.collection_name in self.client.list_collections():
            if drop_if_exists:
                log.info("Dropping existing collection")
                with suppress(Exception):
                    self.client.release_collection(self.config.collection_name)
                self.client.drop_collection(self.config.collection_name)
            else:
                log.info("Collection already exists")
                return True

        schema = self.client.create_schema(auto_id=True, enable_dynamic_field=True)

        schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True, auto_id=True)
        schema.add_field(
            field_name="text",
            datatype=DataType.VARCHAR,
            max_length=self.config.max_text_length,
            enable_analyzer=True,
            analyzer_params={"tokenizer": "jieba"},
        )
        schema.add_field(
            field_name="dense", datatype=DataType.FLOAT_VECTOR, dim=self.config.dense_dim
        )
        # Native sparse vector field (F-02). BGE-M3 lexical_weights enable Milvus
        # sparse_search to replace the self-implemented BM25 leg. Gated by
        # enable_sparse so MILVUS_SPARSE_INDEX=false reverts to the legacy schema.
        if self.config.enable_sparse:
            schema.add_field(field_name="sparse", datatype=DataType.SPARSE_FLOAT_VECTOR)
        for name in ("source", "title"):
            schema.add_field(
                field_name=name,
                datatype=DataType.VARCHAR,
                max_length=self.config.max_metadata_length,
            )

        # Create index params. AUTOINDEX auto-tunes (Milvus Lite compatible);
        # HNSW / IVF_FLAT accept explicit build params from config.index_params.
        index_params = self.client.prepare_index_params()
        index_kwargs: dict[str, Any] = {
            "field_name": "dense",
            "index_type": self.config.index_type,
            "metric_type": MetricType.IP,
        }
        if self.config.index_params:
            index_kwargs.update(self.config.index_params)
        index_params.add_index(**index_kwargs)

        # Sparse vector index (F-02): SPARSE_INVERTED_INDEX with IP metric.
        if self.config.enable_sparse:
            index_params.add_index(
                field_name="sparse",
                index_type="SPARSE_INVERTED_INDEX",
                metric_type=MetricType.IP,
            )

        self.client.create_collection(
            collection_name=self.config.collection_name, schema=schema, index_params=index_params
        )

        # Bind the embedding model fingerprint to this collection so a later
        # model swap (which would corrupt retrieval) is detectable.
        try:
            from documents.embedding_registry import get_registry

            get_registry().register(
                collection=self.config.collection_name,
                model_name=self._embedding_model_name(),
                dimension=self.config.dense_dim,
                sparse_enabled=self.config.enable_sparse,
            )
        except Exception as e:
            with suppress(Exception):
                self.client.drop_collection(self.config.collection_name)
            raise MilvusOperationError(
                "Collection creation aborted because embedding fingerprint registration failed"
            ) from e

        log.info(f"Collection created: {self.config.collection_name}")
        return True

    def _embedding_model_name(self) -> str:
        """The actual embedding loader source used for fingerprinting."""
        model = settings.resolve_embedding_settings()
        source = model.model_source
        enable_sparse = getattr(
            getattr(self, "config", None),
            "enable_sparse",
            model.sparse_enabled,
        )
        if enable_sparse:
            from models.bge_m3_embeddings import bge_m3_hybrid_asset_fingerprint

            source = f"{source}#hybrid-heads:{bge_m3_hybrid_asset_fingerprint(source)}"
        return source

    def collection_compatibility(self) -> dict[str, Any]:
        """Return the effective collection/embedding compatibility verdict."""
        try:
            if self.config.collection_name not in self.client.list_collections():
                return {
                    "compatible": True,
                    "reason": "collection_missing",
                    "record": None,
                }
            description = self.client.describe_collection(self.config.collection_name)
            fields = {
                field.get("name"): field
                for field in description.get("fields", [])
                if isinstance(field, dict) and field.get("name")
            }
            dense = fields.get("dense") or {}
            dense_params = dense.get("params") if isinstance(dense.get("params"), dict) else {}
            try:
                actual_dimension = int(dense_params.get("dim"))
            except (TypeError, ValueError):
                actual_dimension = None
            if actual_dimension != self.config.dense_dim:
                return {
                    "compatible": False,
                    "reason": "schema_dimension_mismatch",
                    "record": None,
                }
            actual_sparse = "sparse" in fields
            if actual_sparse != self.config.enable_sparse:
                return {
                    "compatible": False,
                    "reason": "schema_sparse_mismatch",
                    "record": None,
                }
            from documents.embedding_registry import get_registry

            return get_registry().compatibility(
                self.config.collection_name,
                self._embedding_model_name(),
                self.config.dense_dim,
                self.config.enable_sparse,
            )
        except Exception as e:  # noqa: BLE001 - report degraded without leaking internals
            log.warning(f"Collection compatibility check unavailable: {e}")
            return {
                "compatible": False,
                "reason": "registry_unavailable",
                "record": None,
            }

    def _assert_collection_compatible(self) -> None:
        verdict = self.collection_compatibility()
        if verdict["compatible"]:
            return
        raise MilvusOperationError(
            "Collection embedding fingerprint is incompatible "
            f"({verdict['reason']}); rebuild into a new collection"
        )

    def _ensure_collection_loaded(self) -> None:
        """Load an existing or new collection, reconnecting once on a stale client."""
        if self._collection_loaded:
            return

        def load():
            name = self.config.collection_name
            if name not in self.client.list_collections():
                self.create_collection(drop_if_exists=False)
            self.client.load_collection(name)
            self._collection_loaded = True

        try:
            load()
        except Exception as exc:
            log.warning(f"Collection load failed, reconnecting: {exc}")
            self._reset_connection()
            load()

    def _reset_connection(self) -> None:
        with self._connection_lock:
            self._close_client()
            self._connect()

    @retry_on_failure()
    def add_documents(
        self, documents: list[Document], batch_size: int | None = None, show_progress: bool = True
    ) -> dict[str, Any]:
        """Embed and insert chunks in bounded batches, reporting partial and unknown writes."""
        total = len(documents)
        result = {"inserted": 0, "failed": 0, "total": total, "write_outcome_unknown": False}
        if not total:
            return result
        size = batch_size or self.config.batch_size
        self._ensure_collection_loaded()
        self._assert_collection_compatible()
        embedding = self.embedding_function
        for offset in range(0, total, size):
            batch = documents[offset : offset + size]
            number = offset // size + 1
            write_started = False
            try:
                rows = self._insertion_rows(batch, embedding)
                write_started = True
                receipt = self.client.insert(collection_name=self.config.collection_name, data=rows)
                ids = receipt.get("ids") if isinstance(receipt, dict) else None
                if (
                    not isinstance(ids, Sequence)
                    or isinstance(ids, str | bytes)
                    or type(receipt.get("insert_count")) is not int
                    or receipt["insert_count"] != len(batch)
                    or len(ids) != len(batch)
                    or len(set(ids)) != len(batch)
                ):
                    raise ValueError("Incomplete or unknown insert receipt")
                result["inserted"] += len(batch)
                del rows
                if show_progress:
                    log.info(
                        f"Batch {number}/{(total + size - 1) // size}: {result['inserted']}/{total} docs"
                    )
                if number % 5 == 0:
                    gc.collect()
            except Exception as exc:
                result["failed"] += len(batch)
                result["write_outcome_unknown"] |= write_started
                log.error(f"Batch {number} failed: {exc}")
        result["success_rate"] = result["inserted"] / total
        return result

    def _insertion_rows(self, batch: list[Document], embedding) -> list[dict]:
        import numpy as np

        if self.config.contextual_index:
            from core.retrieval.contextual_text import contextualize_document

            batch = [contextualize_document(document) for document in batch]
        texts = [
            value if isinstance(value := doc.metadata.get("index_text"), str) else doc.page_content
            for doc in batch
        ]
        late = [doc.metadata.get("_late_chunk_dense") for doc in batch]
        use_late = not self.config.contextual_index and any(v is not None for v in late)
        sparse = None
        if self.config.enable_sparse and hasattr(embedding, "encode_hybrid_batch"):
            pairs = embedding.encode_hybrid_batch(texts)
            sparse = [vector for _, vector in pairs]
            vectors = [vector for vector, _ in pairs]
            if use_late:
                vectors = [v if v is not None else vectors[i] for i, v in enumerate(late)]
        elif use_late:
            vectors = [
                v if v is not None else embedding.embed_query(t) for v, t in zip(late, texts)
            ]
        else:
            vectors = embedding.embed_documents(texts)
        dense = np.asarray(vectors, dtype=np.float32)
        if (
            dense.shape != (len(batch), self.config.dense_dim)
            or not np.all(np.isfinite(dense))
            or not np.all(np.linalg.norm(dense, axis=1) > 0)
            or (sparse is not None and len(sparse) != len(batch))
        ):
            raise ValueError("Incomplete or invalid embedding batch")
        rows = []
        for i, (doc, vector) in enumerate(zip(batch, vectors, strict=True)):
            meta = doc.metadata
            row = {
                "text": str(meta.get("display_text", doc.page_content))[
                    : self.config.max_text_length
                ],
                "dense": vector,
                "source": meta.get("source", "")[: self.config.max_metadata_length],
                "title": meta.get("title", "")[: self.config.max_metadata_length],
            }
            if sparse is not None:
                row["sparse"] = sparse[i]
            row.update(
                (k, v)
                for k, v in meta.items()
                if k not in row
                and k != "_late_chunk_dense"
                and isinstance(v, str | int | float | bool)
            )
            rows.append(row)
        return rows

    def verify_documents(self, documents: list[Document]) -> bool:
        """Strong raw manifest readback, used under the ingestion lease."""
        import json

        if not documents:
            raise ValueError("Empty manifest")
        metadata = documents[0].metadata
        doc_id, generation = metadata["document_id"], metadata["ingestion_generation"]
        identity = ("document_id", "ingestion_generation", "file_hash")

        def belongs(row):
            return all(row.get(key) == metadata.get(key) for key in identity)

        chunks = [doc.metadata["chunk_id"] for doc in documents]
        if len(set(chunks)) != len(chunks) or not all(belongs(doc.metadata) for doc in documents):
            raise ValueError("Inconsistent chunk manifest")
        query = partial(
            self.client.query,
            collection_name=self.config.collection_name,
            consistency_level="Strong",
        )
        scope = f"document_id == {json.dumps(doc_id)} and ingestion_generation == {json.dumps(generation)}"
        count = query(filter=scope, output_fields=["count(*)"])
        if (
            len(count) != 1
            or type(count[0].get("count(*)")) is not int
            or count[0]["count(*)"] != len(chunks)
        ):
            raise ValueError("Stored chunk count differs from manifest")
        for offset in range(0, len(chunks), 256):
            expected = chunks[offset : offset + 256]
            rows = query(
                filter=f"({scope}) and chunk_id in {json.dumps(expected)}",
                output_fields=["chunk_id", *identity],
                limit=len(expected) + 1,
            )
            if (
                len(rows) != len(expected)
                or {row.get("chunk_id") for row in rows} != set(expected)
                or not all(belongs(row) for row in rows)
            ):
                raise ValueError("Stored chunks differ from manifest")
        return True

    @retry_on_failure()
    def search(
        self,
        query: str,
        top_k: int = 10,
        filter_expr: str | None = None,
    ) -> list[SearchResult]:
        """Embed a query and search the dense index for visible chunks."""
        log.debug(f"Searching: query_length={len(query)}, top_k={top_k}")
        self._ensure_collection_loaded()
        self._assert_collection_compatible()
        query_embedding = self.embedding_function.embed_query(query)
        return self.search_by_vector(query_embedding, top_k=top_k, filter_expr=filter_expr)

    @retry_on_failure()
    def search_by_vector(
        self,
        query_embedding: list[float],
        top_k: int = 10,
        filter_expr: str | None = None,
    ) -> list[SearchResult]:
        """Dense search using a request-local precomputed query vector."""
        return self._vector_search("dense", query_embedding, top_k, filter_expr)

    def _vector_search(
        self, field: str, vector: list[float] | dict[int, float], top_k: int, scope: str | None
    ) -> list[SearchResult]:
        label = "Vector" if field == "dense" else "Sparse"
        try:
            self._ensure_collection_loaded()
            self._assert_collection_compatible()
            params = {"metric_type": "IP"}
            if field == "dense" and self.config.search_params:
                params.update(self.config.search_params)
            base_fields = ["text", "source", "title"]
            query = dict(
                collection_name=self.config.collection_name,
                data=[vector],
                anns_field=field,
                search_params=params,
                limit=top_k,
                filter=scope,
            )
            try:
                hits = self.client.search(
                    **query, output_fields=[*base_fields, *self.config.extra_output_fields]
                )
            except Exception as exc:
                log.debug(
                    f"search with extra output_fields failed ({exc}); retrying with base fields"
                    if field == "dense"
                    else f"sparse search with extra fields failed ({exc}); retry base"
                )
                hits = self.client.search(**query, output_fields=base_fields)
            results = self._convert_search_results(hits)
            log.debug(
                f"Found {len(results)} results"
                if field == "dense"
                else f"Sparse search found {len(results)} results"
            )
            return results
        except Exception as exc:
            log.error(f"{label} search failed: {exc}")
            raise MilvusOperationError(f"{label} search failed: {exc}") from exc

    def _convert_search_results(self, results: Any) -> list[SearchResult]:
        from documents.publication import PublicationUnavailable, select_visible

        search_results = []
        if results and len(results) > 0:
            ordered_hits = sorted(
                results[0],
                key=lambda hit: (
                    -float(hit.get("distance", 0.0)),
                    str((hit.get("entity", {}) or {}).get("chunk_id", "")),
                    str(hit.get("id", "")),
                ),
            )
            for hit in ordered_hits:
                entity = hit.get("entity", {})
                metadata = {
                    "source": entity.get("source", ""),
                    "title": entity.get("title", ""),
                }
                for field_name in self.config.extra_output_fields:
                    if field_name in entity and entity[field_name] not in (None, ""):
                        metadata[field_name] = entity[field_name]
                display_text = entity.get("display_text") or entity.get("text", "")
                search_results.append(
                    SearchResult(
                        id=hit.get("id", 0),
                        text=display_text,
                        score=hit.get("distance", 0.0),
                        metadata=metadata,
                    )
                )
        selection = select_visible(search_results)
        if not selection.available:
            raise PublicationUnavailable("Document publication unavailable")
        return selection.documents

    def sparse_search(
        self,
        query_sparse: dict[int, float],
        top_k: int = 10,
        filter_expr: str | None = None,
    ) -> list[SearchResult]:
        """Search BGE-M3 lexical weights with MilvusClient.search and a first-class filter."""
        log.debug(f"Sparse searching (top_k={top_k})")
        return self._vector_search("sparse", query_sparse, top_k, filter_expr)

    def query(
        self,
        filter_expr: str,
        output_fields: list[str] | None = None,
        limit: int = 100,
        consistency_level: str | None = None,
    ) -> list[dict[str, Any]]:
        """Query documents by filter expression."""
        output_fields = output_fields or ["text", "source", "title"]

        return self.client.query(
            collection_name=self.config.collection_name,
            filter=filter_expr,
            output_fields=output_fields,
            limit=limit,
            **({"consistency_level": consistency_level} if consistency_level else {}),
        )

    def iter_raw_documents(self, filter_expr: str = "id > 0"):
        """Hydrate internal indexes without a fixed total-row limit."""
        self._ensure_collection_loaded()
        iterator = self.client.query_iterator(
            collection_name=self.config.collection_name,
            filter=filter_expr,
            output_fields=["id", "text", "source", "title", *self.config.extra_output_fields],
            batch_size=512,
            consistency_level="Strong",
        )
        with closing(iterator):
            while rows := iterator.next():
                yield from rows

    def delete_document_rows(self, document_id: str, sources: tuple[str, ...]) -> None:
        """Remove canonical rows and exactly attributed legacy rows, then verify."""
        import json

        scope = f"document_id == {json.dumps(document_id)} or source in {json.dumps(sources)}"

        def owned(row):
            identity = row.get("document_id")
            return identity == document_id or (not identity and row.get("source") in sources)

        rows = [row for row in self.iter_raw_documents(scope) if owned(row)]
        ids = [row["id"] for row in rows]
        if any(type(identity) is not int for identity in ids):
            raise ValueError("Unverified row identity")
        for offset in range(0, len(ids), 256):
            self.delete_by_filter(f"id in {json.dumps(ids[offset : offset + 256])}")
        if any(owned(row) for row in self.iter_raw_documents(scope)):
            raise ValueError("Index cleanup not confirmed")

    def delete_by_filter(self, filter_expr: str) -> dict[str, Any]:
        """Delete documents matching filter."""
        log.info(f"Deleting: {filter_expr}")
        result = self.client.delete(collection_name=self.config.collection_name, filter=filter_expr)
        return {"deleted_count": result}

    def get_collection_stats(self) -> dict[str, Any]:
        """Get collection statistics."""
        try:
            stats = self.client.get_collection_stats(self.config.collection_name)
            return {
                "collection_name": self.config.collection_name,
                "row_count": stats.get("row_count", 0),
            }
        except Exception as e:
            return {"error": str(e)}

    def health_check(self) -> dict[str, Any]:
        """Check connection health. Works with both Milvus server and Milvus Lite."""
        result = {
            "connected": False,
            "server_info": None,
            "error": None,
            "embedding_compatible": None,
            "embedding_compatibility": None,
        }

        try:
            # Milvus Lite (local .db) doesn't support get_server_version,
            # so we use list_collections as the connectivity check instead.
            collections = self.client.list_collections()
            result["collections"] = collections
            result["connected"] = True
            compatibility = self.collection_compatibility()
            result["embedding_compatible"] = compatibility["compatible"]
            result["embedding_compatibility"] = {
                "compatible": compatibility["compatible"],
                "reason": compatibility["reason"],
            }

            # Detect Milvus Lite from URI to avoid calling unsupported API
            uri = self.config.uri
            is_lite = uri and (uri.endswith(".db") or uri.startswith("./") or ".db" in uri)
            if is_lite:
                result["server_info"] = {"version": "lite", "mode": "local"}
            else:
                # Remote server — safe to call get_server_version
                try:
                    version = self.client.get_server_version()
                    result["server_info"] = {"version": version, "mode": "server"}
                except Exception:
                    result["server_info"] = {"version": "unknown", "mode": "unknown"}

        except Exception as e:
            result["error"] = str(e)

        return result


def get_milvus_manager(collection_name: str = COLLECTION_NAME) -> MilvusManager:
    """Create a MilvusManager instance."""
    config = MilvusConfig(collection_name=collection_name)
    return MilvusManager(config)


def cleanup_milvus_resources():
    """Collect unused Milvus resources."""
    gc.collect()
    log.info("Milvus resources cleaned up")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Milvus Database Manager Test")
    parser.add_argument(
        "--collection",
        type=str,
        default=COLLECTION_NAME,
        help="Collection name",
    )
    parser.add_argument(
        "--action",
        type=str,
        choices=["health", "stats", "create", "search", "insert-test"],
        default="health",
        help="Action to perform",
    )
    parser.add_argument(
        "--query",
        type=str,
        default="测试查询",
        help="Search query (for search action)",
    )
    parser.add_argument(
        "--drop",
        action="store_true",
        help="Drop existing collection when creating",
    )

    args = parser.parse_args()

    # Create manager with context manager for automatic cleanup
    config = MilvusConfig(collection_name=args.collection)

    print(f"\n{'=' * 50}")
    print("Milvus Manager Test")
    print(f"Collection: {args.collection}")
    print(f"Action: {args.action}")
    print(f"{'=' * 50}\n")

    try:
        with MilvusManager(config) as manager:
            if args.action == "health":
                result = manager.health_check()
                print("Health Check Result:")
                print(f"  Connected: {result.get('connected')}")
                print(f"  Server Version: {result.get('server_info', {}).get('version', 'N/A')}")
                print(f"  Collections: {result.get('collections', [])}")
                if result.get("error"):
                    print(f"  Error: {result['error']}")

            elif args.action == "stats":
                result = manager.get_collection_stats()
                print("Collection Stats:")
                print(f"  Collection: {result.get('collection_name')}")
                print(f"  Row Count: {result.get('row_count', 0)}")
                if result.get("error"):
                    print(f"  Error: {result['error']}")

            elif args.action == "create":
                result = manager.create_collection(drop_if_exists=args.drop)
                print(f"Collection created: {result}")

            elif args.action == "search":
                print(f"Searching for: '{args.query}'")
                results = manager.search(args.query, top_k=5)
                print(f"\nFound {len(results)} results:")
                for i, r in enumerate(results, 1):
                    print(f"\n--- Result {i} (score: {r.score:.4f}) ---")
                    print(f"  Source: {r.metadata.get('source', 'N/A')}")
                    print(f"  Title: {r.metadata.get('title', 'N/A')}")
                    print(f"  Text: {r.text[:200]}...")

            elif args.action == "insert-test":
                # Insert a test document
                test_docs = [
                    Document(
                        page_content="这是一个测试文档，用于验证Milvus插入功能。",
                        metadata={"source": "test.py", "title": "测试文档"},
                    )
                ]
                result = manager.add_documents(test_docs)
                print(f"Insert result: {result}")

    except Exception as e:
        print(f"Error: {e}")
        raise

    print(f"\n{'=' * 50}")
    print("Test completed successfully")
    print(f"{'=' * 50}\n")
