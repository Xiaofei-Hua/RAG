"""
MCP Retrieval Server

Exposes retrieval tools via the MCP protocol:
- rag_retrieve: shared adaptive/corrective workflow (legacy hybrid when disabled)
- rag_search_dense: dense-only vector search
- rag_search_sparse: BM25-only keyword search

The current server is in-process. The default rag_retrieve result contains
documents plus redacted workflow diagnostics; see docs/MCP.md.
"""

from __future__ import annotations

import time
from functools import partial, wraps
from typing import Any

from langchain_core.documents import Document

from agent.mcp.server import InProcessMCPServer, MCPServerConfig
from core import request_budget as work
from core.request_scope import request_scope
from core.workflow_steps import adrive, drive
from utils.log_utils import log

__all__ = ["MCPRetrievalServer"]


def _legacy_requests(query, retriever, transform, options, *, asynchronous, fallback):
    """Plan a legacy transformed lookup, retaining the caller's error contract."""
    run = work.await_run if asynchronous else work.run

    def search(text):
        lookup = retriever.aretrieve if asynchronous else retriever.retrieve
        return partial(run, "retrieval", lookup, text, **options)

    try:
        if transform == "multi_query":
            from core.retrieval.query_transform import amulti_query_retrieve, multi_query_retrieve

            expand = amulti_query_retrieve if asynchronous else multi_query_retrieve
            return (yield partial(expand, query, retriever, **options))
        if transform == "hyde":
            from core.retrieval.query_transform import ahyde, hyde

            expanded = yield partial(ahyde if asynchronous else hyde, query)
            return (yield search(expanded))
    except Exception as exc:
        if not fallback:
            raise
        log.debug("Query transform failed, retrying original query: {}", type(exc).__name__)
    return (yield search(query))


def legacy_retrieve(query, retriever, transform, *, fallback=True, **options):
    requests = _legacy_requests(
        query, retriever, transform, options, asynchronous=False, fallback=fallback
    )
    return drive(requests, lambda lookup: lookup())


async def alegacy_retrieve(query, retriever, transform, **options):
    requests = _legacy_requests(
        query, retriever, transform, options, asynchronous=True, fallback=True
    )
    return await adrive(requests, lambda lookup: lookup())


def _retrieval_tool(name):
    """Apply the same deadline, timing and result contract to each retrieval endpoint."""

    def decorate(handler):
        @request_scope
        @wraps(handler)
        def call(*args, **kwargs):
            started = time.perf_counter()
            try:
                response = handler(*args, **kwargs)
            except work.BudgetExceeded:
                return []
            except Exception as exc:
                log.error(
                    "MCP {} failed after {:.0f}ms: {}",
                    name,
                    (time.perf_counter() - started) * 1000,
                    type(exc).__name__,
                )
                raise
            docs = response["documents"] if isinstance(response, dict) else response
            diagnostics = response.get("diagnostics") if isinstance(response, dict) else None
            state = diagnostics.get("state") if isinstance(diagnostics, dict) else None
            log.info(
                "MCP {}: {} docs, {:.0f}ms, state={}",
                name,
                len(docs),
                (time.perf_counter() - started) * 1000,
                state,
            )
            return response

        return call

    return decorate


class MCPRetrievalServer(InProcessMCPServer):
    """Expose the shared workflow plus explicit dense and sparse retrieval tools."""

    def __init__(
        self,
        default_top_k: int = 4,
        config: MCPServerConfig | None = None,
    ):
        server_config = config or MCPServerConfig(
            name="rag-retrieval-server",
            description="MCP server for RAG retrieval tools",
        )
        super().__init__(server_config)
        self._default_top_k = default_top_k
        self._register_tools()

    # ------------------------------------------------------------------
    # Tool registration
    # ------------------------------------------------------------------

    def _register_tools(self) -> None:
        """Register all retrieval tools on this server."""

        # --- rag_retrieve: hybrid retrieval ---
        from core.prompts.domain_profile import get_active_profile

        def search_schema(**extra):
            return {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query string"},
                    "top_k": {
                        "type": "integer",
                        "description": "Number of results to return",
                        "default": self._default_top_k,
                    },
                    **extra,
                },
                "required": ["query"],
            }

        self.register_tool(
            name="rag_retrieve",
            description=get_active_profile().retriever_tool_description,
            input_schema=search_schema(
                filter_expr={
                    "type": "string",
                    "description": (
                        "Optional Milvus boolean expression to pre-filter "
                        'dense candidates, e.g. source == "engine_manual"'
                    ),
                },
                transform={
                    "type": "string",
                    "description": "Optional query transform: 'hyde' or 'multi_query'",
                },
                include_corrections={"type": "boolean", "default": True},
            ),
            handler=self._hybrid_retrieve,
        )

        # --- rag_search_dense: dense-only vector search ---
        self.register_tool(
            name="rag_search_dense",
            description=(
                "Dense vector search in the knowledge base. "
                "Returns documents ranked by semantic similarity."
            ),
            input_schema=search_schema(),
            handler=self._dense_search,
        )

        # --- rag_search_sparse: BM25 keyword search ---
        self.register_tool(
            name="rag_search_sparse",
            description=(
                "Sparse (BM25) keyword search in the knowledge base. "
                "Returns documents ranked by keyword matching."
            ),
            input_schema=search_schema(),
            handler=self._sparse_search,
        )

        log.info("MCPRetrievalServer: 3 retrieval tools registered")

    # ------------------------------------------------------------------
    # Handler implementations (delegate to existing code)
    # ------------------------------------------------------------------

    @request_scope
    async def _invoke_handler(self, tool, arguments):
        import asyncio

        if asyncio.iscoroutinefunction(tool.handler):
            return await work.await_remaining(tool.handler, **arguments)
        return await work.await_remaining(asyncio.to_thread, tool.handler, **arguments)

    @_retrieval_tool("rag_retrieve")
    def _hybrid_retrieve(
        self,
        query: str,
        top_k: int | None = None,
        filter_expr: str | None = None,
        transform: str | None = None,
        include_corrections: bool = True,
    ) -> Any:
        """Return an adaptive workflow response or the configured legacy hit list."""
        from core.retrieval.workflow import get_retrieval_workflow, retrieval_workflow_enabled

        limit = top_k or self._default_top_k
        if retrieval_workflow_enabled():
            result = get_retrieval_workflow().retrieve(
                query,
                filter_expr=filter_expr,
                final_k=limit,
                include_corrections=include_corrections,
            )
            return {
                "documents": self._format_documents(result.documents),
                "diagnostics": result.diagnostics,
            }
        from core.retrieval.hybrid_retriever import get_hybrid_retriever

        documents = legacy_retrieve(
            query,
            get_hybrid_retriever(),
            transform,
            fallback=False,
            top_k=limit,
            filter_expr=filter_expr,
        )
        return self._format_documents(documents)

    @_retrieval_tool("rag_search_dense")
    def _dense_search(self, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        from agent.mcp.retriever_tools import RetrieverConfig, RetrieverManager

        limit = top_k or self._default_top_k
        with RetrieverManager(RetrieverConfig(top_k=limit, use_hybrid=False)) as manager:
            documents = work.run("retrieval", manager.search, query, top_k=limit)
        return self._format_documents(documents)

    @_retrieval_tool("rag_search_sparse")
    def _sparse_search(self, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        from core.retrieval.hybrid_retriever import get_hybrid_retriever

        sparse = get_hybrid_retriever().sparse_retriever
        hits = work.run("retrieval", sparse.retrieve, query, top_k=top_k or self._default_top_k)
        return self._format_documents([hit.document for hit in hits])

    # ------------------------------------------------------------------
    # Formatting helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _format_documents(documents: list[Document]) -> list[dict[str, Any]]:
        """Convert LangChain Documents to MCP-friendly dicts."""
        from core.retrieval.evidence import mcp_evidence_metadata

        results = []
        for idx, doc in enumerate(documents, 1):
            meta = mcp_evidence_metadata(getattr(doc, "metadata", None))
            content = doc.page_content if hasattr(doc, "page_content") else str(doc)
            results.append(
                {
                    "schema_version": 2,
                    "index": idx,
                    "content": content,
                    "source": meta.get("source", "unknown"),
                    "title": meta.get("title", "unknown"),
                    "score": meta.get("score"),
                    # parent_id MUST be carried through so the retrieve skill can
                    # expand small chunks to parent sections (small-to-big). Without
                    # this, MCP deployments silently no-op the expand (critic F-RB-01).
                    "parent_id": meta.get("parent_id"),
                    "metadata": meta,
                }
            )
        return results

    @staticmethod
    def documents_to_tool_content(documents: list[Document]) -> str:
        """
        Format documents into the content string that the ToolMessage
        node expects (mirrors the format used by LangChain's ToolNode).
        """
        parts: list[str] = []
        for idx, doc in enumerate(documents, 1):
            text = doc.page_content.strip() if hasattr(doc, "page_content") else str(doc).strip()
            if not text:
                continue
            meta = getattr(doc, "metadata", None) or {}
            source = meta.get("source", "unknown")
            title = meta.get("title", "unknown")
            score = meta.get("score")
            score_text = f"{float(score):.4f}" if isinstance(score, int | float) else "N/A"
            parts.append(f"[证据{idx}] 来源={source} | 标题={title} | 相关度={score_text}\n{text}")
        return "\n\n".join(parts)
