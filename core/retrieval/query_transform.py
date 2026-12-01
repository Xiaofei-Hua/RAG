"""
Query transformation strategies to lift retrieval recall on multi-hop / abstract
queries that a single rewrite cannot reach.

Two strategies (both LLM-driven, local Qwen3):
  - HyDE (Hypothetical Document Embeddings): generate a hypothetical answer to
    the query, then embed THAT answer to retrieve — closer to the answer's
    distribution than the question's.
  - Multi-Query: generate N reformulations of the query, retrieve for each,
    then fuse the result lists with RRF.

Both are optional and degrade to the original query on any failure (LLM down,
parse error) so retrieval never hard-fails on their account.

These are NOT wired into the default retrieve path (which already has a
rewrite loop); they are exposed for the retrieve skill to use when enabled via
``shared_state["query_transform"]`` = ``"hyde"`` | ``"multi_query"``.
"""

from __future__ import annotations

import json
import os
import re

from langchain_core.documents import Document
from langchain_core.messages import BaseMessage

from core import request_budget as work
from utils.log_utils import log

__all__ = ["hyde", "multi_query_retrieve"]


# ---------------------------------------------------------------------------
# Shared LLM helper
# ---------------------------------------------------------------------------

# LRU cache for transform prompts so the rewrite loop (which re-transforms the
# same/near-same query across retries) doesn't re-hit the LLM. Keyed on
# (prompt, model) per AGENTS.md §6 cache-key convention so a model switch
# invalidates correctly; failures (None) are not cached. Small bound.
import hashlib as _hashlib
import threading as _threading
from collections import OrderedDict as _OrderedDict

_LLM_CACHE: _OrderedDict[tuple[str, str], str] = _OrderedDict()
_LLM_CACHE_MAX = 128
_LLM_CACHE_LOCK = _threading.Lock()


def _cache_key(prompt: str, model: str) -> tuple[str, str]:
    return (_hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:16], model)


def _cache_get(prompt: str, model: str) -> str | None:
    key = _cache_key(prompt, model)
    with _LLM_CACHE_LOCK:
        if key in _LLM_CACHE:
            _LLM_CACHE.move_to_end(key)  # mark recently used
            return _LLM_CACHE[key]
    return None


def _cache_put(prompt: str, model: str, value: str) -> None:
    key = _cache_key(prompt, model)
    with _LLM_CACHE_LOCK:
        _LLM_CACHE[key] = value
        _LLM_CACHE.move_to_end(key)
        while len(_LLM_CACHE) > _LLM_CACHE_MAX:
            _LLM_CACHE.popitem(last=False)


def _resolve_model() -> str:
    try:
        from utils.env_utils import LLM_MODEL

        return LLM_MODEL or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def _transform_llm(policy: str):
    from models.llm_models import bind_task_policy, create_custom_llm

    llm = create_custom_llm(temperature=0.0)
    return bind_task_policy(llm, "rewrite", source=llm) if policy else llm


def _cached_transform(prompt, model):
    cached = _cache_get(prompt, model)
    if cached is not None:
        work.cache_hit("transform")
    return cached


def _save_transform(prompt, model, response):
    text = response.content if hasattr(response, "content") else str(response)
    result = (text or "").strip() or None
    if result is not None:
        _cache_put(prompt, model, result)
    return result


def _llm_invoke(prompt: str, policy: str = "") -> str | None:
    from langchain_core.messages import HumanMessage

    model = f"{_resolve_model()}|{policy}" if policy else _resolve_model()
    try:
        cached = _cached_transform(prompt, model)
        if cached is not None:
            return cached
        response = work.run(
            "transform", _transform_llm(policy).invoke, [HumanMessage(content=prompt)]
        )
        return _save_transform(prompt, model, response)
    except Exception as exc:
        log.debug("Query transform unavailable: {}", type(exc).__name__)
        return None


async def _allm_invoke(prompt: str, policy: str = "") -> str | None:
    from langchain_core.messages import HumanMessage

    model = f"{_resolve_model()}|{policy}" if policy else _resolve_model()
    try:
        cached = _cached_transform(prompt, model)
        if cached is not None:
            return cached
        response = await work.await_run(
            "transform", _transform_llm(policy).ainvoke, [HumanMessage(content=prompt)]
        )
        return _save_transform(prompt, model, response)
    except Exception as exc:
        log.debug("Async query transform unavailable: {}", type(exc).__name__)
        return None


# ---------------------------------------------------------------------------
# Query condensation (coreference resolution for multi-turn RAG)
# ---------------------------------------------------------------------------

# Coreference markers that trigger condensation (avoid an LLM call when the query
# is already self-contained). Covers Chinese 这/那/它/上面/第几 + English it/that/above.
_COREF_RE = re.compile(
    r"这|那|它|他|她|上面|下面|前[面一]|后[面一]|第[一二三四五六七八九十两\d]+[条个步种项]|"
    r"^it\b|^that\b|^this\b|^the (?:above|former|latter|second|third)|continu",
    re.IGNORECASE,
)

_CONDENSE_PROMPT = (
    "你是一个查询改写助手。根据以下对话历史，将用户的最新问题改写成一个独立、完整的问题，"
    "使其不依赖上下文也能被理解。保留用户意图，补全指代对象。"
    "只输出改写后的问题，不要添加任何解释。\n\n"
    "对话历史:\n{history}\n\n"
    "用户最新问题: {question}\n\n"
    "改写后的独立问题:"
)


def _has_coreference(question: str) -> bool:
    """Heuristic: does the question contain coreference markers?"""
    return bool(_COREF_RE.search(question))


_FOLLOWUP_REFERENCE = re.compile(
    r"(?<!其)他[们俩]?|她[们俩]?|它[们俩]?|这(?:个|项|些|里|种)|那(?:个|项|些|里|种)|"
    r"前者|后者|上述|\b(?:they|them|it|that|those|these|former|latter)\b",
    re.I,
)


def personal_followup_candidate(question: str) -> bool:
    """Check whether this request can benefit from a same-session referent."""
    from core.prompts.domain_profile import personal_rag_enabled

    return bool(
        question
        and len(question) <= 160
        and _FOLLOWUP_REFERENCE.search(question)
        and os.getenv("CONVERSATIONAL_RAG_ENABLED", "true").strip().lower()
        in {"true", "yes", "on", "1"}
        and personal_rag_enabled("PERSONAL_RAG_CONTROL_ENABLED")
    )


def _last_user_scope(history):
    return next(
        (
            getattr(msg, "content", None)
            for msg in reversed(history)
            if getattr(msg, "type", None) == "human"
        ),
        None,
    )


def _scope_matches_source(previous: str, source: str) -> bool:
    """Require a title anchor to consult this source in ordinary retrieval."""
    from pathlib import PurePath

    title = PurePath(source).stem.casefold()
    if any(
        run[i : i + 4] in previous
        for run in re.findall(r"[\u3400-\u9fff]{4,}", title)
        for i in range(len(run) - 3)
    ):
        return True
    words = re.findall(r"[a-z0-9]+", previous.casefold())
    terms = re.findall(r"[a-z0-9]+", title)
    return bool(set(zip(words, words[1:])).intersection(zip(terms, terms[1:])))


async def personal_followup_evidence(question, history):
    """Consult published evidence when a factual continuation was routed to ordinary chat."""
    from core.retrieval.workflow import (
        EvidenceState,
        get_retrieval_workflow,
        retrieval_workflow_enabled,
    )

    previous = _last_user_scope(history)
    if (
        not isinstance(previous, str)
        or not previous.strip()
        or not retrieval_workflow_enabled()
        or not re.search(
            r"哪里|哪儿|何处|何时|几点|多少|多[久远]|\b(?:where|when|how (?:many|much|long|far))\b",
            question,
            re.I,
        )
        or re.search(r"[,，;；]|然后|接着|再帮|并|\b(?:and|then|also)\b", question, re.I)
    ):
        return False
    try:
        result = await get_retrieval_workflow().aretrieve(
            previous[:360] + "\n" + question, final_k=2, include_corrections=False
        )
        return (
            result.state == EvidenceState.ACCEPT
            and result.should_generate
            and not result.degraded
            and any(
                all(
                    doc.metadata.get(k)
                    for k in ("source", "document_id", "ingestion_generation", "chunk_id")
                )
                and doc.metadata.get("original_available") is not False
                and _scope_matches_source(previous, str(doc.metadata["source"]))
                for doc in result.documents
            )
        )
    except Exception as exc:
        log.debug("Follow-up evidence unavailable: {}", type(exc).__name__)
        return False


def personal_followup_text(question: str, history: list[BaseMessage]) -> str:
    """Bind a decision to its last user turn without introducing answer evidence."""
    if not history or not personal_followup_candidate(question):
        return question
    previous = _last_user_scope(history)
    if not isinstance(previous, str) or not previous.strip():
        return question
    from core.prompts.domain_profile import get_active_profile

    return (
        get_active_profile()
        .prompts["followup_scope"]
        .format(
            previous=json.dumps(previous[:360], ensure_ascii=False),
            current=json.dumps(question, ensure_ascii=False),
        )
    )


def _format_history_for_condense(messages: list[BaseMessage]) -> str:
    """Format messages into a compact dialog for the condense prompt."""
    lines: list[str] = []
    for msg in messages[-6:]:  # last 6 messages to bound prompt
        role = "用户" if msg.type == "human" else ("助手" if msg.type == "ai" else msg.type)
        content = str(msg.content)[:150] if msg.content else ""
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def condense_query(question: str, history: list[BaseMessage]) -> str:
    """Resolve coreferences using conversation history → standalone query.

    Only triggers an LLM call when the question contains coreference markers
    (这/那/它/上面/第几...). Self-contained queries pass through unchanged,
    avoiding unnecessary latency. Degrades to the original question on any failure.

    Args:
        question: the user's latest message (may contain coreferences).
        history: conversation history (oldest-first).

    Returns:
        A standalone query suitable for retrieval.
    """
    if not history or not _has_coreference(question):
        return question
    try:
        prompt = _CONDENSE_PROMPT.format(
            history=_format_history_for_condense(history),
            question=question[:300],
        )
        result = _llm_invoke(prompt)
        if result:
            result = result.strip()
            # Sanity: the condensed query should be non-trivial.
            if len(result) >= 3:
                return result
        return question
    except Exception as e:  # noqa: BLE001 — degrade to original
        log.debug(f"condense_query failed, using original: error_type={type(e).__name__}")
        return question


__all__.append("condense_query")
__all__.append("_has_coreference")


# ---------------------------------------------------------------------------
# HyDE
# ---------------------------------------------------------------------------


def _hyde_prompt_template() -> str:
    """HyDE prompt template from the active domain profile (call-time read)."""
    from core.prompts.domain_profile import get_active_profile

    # The profile's hyde prompt uses {question}; map to the {query} arg here.
    return get_active_profile().prompts.get("hyde", "").replace("{question}", "{query}") or (
        "请针对下面的用户问题，写一段 100-150 字的假设性回答段落，"
        "用于检索。只输出段落本身。\n\n问题：{query}\n\n假设性回答："
    )


def hyde(query: str) -> str:
    """
    Generate a hypothetical document for the query (sync).

    Returns the hypothetical text to embed, or falls back to the original
    query when the LLM is unavailable.
    """
    text = _llm_invoke(_hyde_prompt_template().format(query=query[:300]))
    if not text:
        log.debug("HyDE: LLM unavailable, using original query")
        return query
    return text


async def ahyde(query: str) -> str:
    """Async HyDE."""
    text = await _allm_invoke(_hyde_prompt_template().format(query=query[:300]))
    return text or query


# ---------------------------------------------------------------------------
# Multi-Query
# ---------------------------------------------------------------------------


def _multi_query_prompt_template() -> str:
    """Multi-query prompt template from the active domain profile (call-time)."""
    from core.prompts.domain_profile import get_active_profile

    return get_active_profile().prompts.get("multi_query", "") or (
        "针对下面的用户问题，生成 {n} 个不同角度的、等价的检索查询，"
        "用于从知识库召回更多相关内容。每行一个，不要编号，不要解释。\n\n"
        "问题：{query}\n\n生成的{n}个查询："
    )


_Q_LINE_RE = re.compile(r"[^\n]{4,}")


def _parse_queries(raw: str, n: int) -> list[str]:
    """Extract up to n clean query lines from the LLM response."""
    lines = [line.strip().lstrip("0123456789.-、）)）:： ") for line in raw.splitlines()]
    lines = [line for line in lines if _Q_LINE_RE.fullmatch(line)]
    return lines[:n]


def _expansion_input(query: str, n: int) -> tuple[str, str]:
    from core.prompts.domain_profile import personal_rag_enabled
    from models.inference_engine import local_inference_engine
    from utils.env_utils import OPENAI_BASE_URL

    policy = ""
    if personal_rag_enabled("PERSONAL_RAG_CONTROL_ENABLED"):
        endpoint = (OPENAI_BASE_URL or "http://localhost:11434/v1").rstrip("/")
        engine = local_inference_engine(endpoint)
        if engine:
            policy = f"{engine}@{endpoint}"
    return _multi_query_prompt_template().format(query=query[:300], n=n), policy


def _expanded_queries(query: str, raw: str | None, n: int) -> list[str]:
    if not raw:
        return [query]
    return list(dict.fromkeys([query, *_parse_queries(raw, n)]))[: n + 1]


def multi_query_expand(query: str, n: int = 3) -> list[str]:
    """Generate up to N distinct reformulations, always keeping the original first."""
    raw = _llm_invoke(*_expansion_input(query, n))
    return _expanded_queries(query, raw, n)


async def amulti_query_expand(query: str, n: int = 3) -> list[str]:
    """Expand using the same decoding and result contract as the synchronous entry point."""
    raw = await _allm_invoke(*_expansion_input(query, n))
    return _expanded_queries(query, raw, n)


def _rrf_fuse(document_lists: list[list[Document]], k: int = 60) -> list[Document]:
    """Lightweight RRF over several retrieved lists (reuse score metadata)."""
    import hashlib

    scores: dict = {}
    for docs in document_lists:
        for rank, doc in enumerate(docs, 1):
            did = hashlib.md5(doc.page_content[:500].encode()).hexdigest()[:12]
            s = 1.0 / (k + rank)
            if did in scores:
                scores[did][0] += s
            else:
                scores[did] = [s, doc]
    ordered = sorted(scores.values(), key=lambda x: x[0], reverse=True)
    return [doc for _, doc in ordered]


def multi_query_retrieve(
    query: str,
    retriever,
    n: int = 3,
    top_k: int = 4,
    filter_expr: str | None = None,
) -> list[Document]:
    """
    Expand the query, retrieve for each, RRF-fuse, return top_k.

    ``retriever`` must expose ``retrieve(query, top_k, filter_expr)``.
    Falls back to a single retrieval when expansion fails.
    """
    queries = multi_query_expand(query, n=n)
    if len(queries) == 1:
        return work.run(
            "retrieval", retriever.retrieve, query, top_k=top_k, filter_expr=filter_expr
        )
    lists = []
    for q in queries:
        try:
            lists.append(
                work.run("retrieval", retriever.retrieve, q, top_k=top_k, filter_expr=filter_expr)
            )
        except Exception as e:  # noqa: BLE001
            log.debug(f"multi-query retrieve failed: error_type={type(e).__name__}")
    if not lists:
        return work.run(
            "retrieval", retriever.retrieve, query, top_k=top_k, filter_expr=filter_expr
        )
    fused = _rrf_fuse(lists)
    return fused[:top_k]


async def amulti_query_retrieve(
    query: str,
    retriever,
    n: int = 3,
    top_k: int = 4,
    filter_expr: str | None = None,
) -> list[Document]:
    """Async variant of multi_query_retrieve."""
    queries = await amulti_query_expand(query, n=n)
    if len(queries) == 1:
        return await work.await_run(
            "retrieval", retriever.aretrieve, query, top_k=top_k, filter_expr=filter_expr
        )
    import asyncio

    tasks = [
        work.await_run("retrieval", retriever.aretrieve, q, top_k=top_k, filter_expr=filter_expr)
        for q in queries
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    lists = [r for r in results if isinstance(r, list)]
    if not lists:
        return await work.await_run(
            "retrieval", retriever.aretrieve, query, top_k=top_k, filter_expr=filter_expr
        )
    fused = _rrf_fuse(lists)
    return fused[:top_k]
