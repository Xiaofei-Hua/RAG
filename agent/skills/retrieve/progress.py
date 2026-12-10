"""Compare adjacent, complete Thinking retrieval rounds within one request."""

from agent.mcp.tool_calls import current_tool_calls
from agent.skills.base import SkillContext, SkillResult
from core.retrieval.coverage import evidence_relevance
from core.retrieval.evidence import evidence_to_document
from core.retrieval.scoring import finite_real, probability, rerank_probability
from core.retrieval.settings import env_enabled
from utils.log_utils import log

_SCOPE = (
    "retrieval_identity",
    "filter_kind",
    "filter_fingerprint",
    "plan",
    "primary_channel_status",
    "optional_channel_status",
    "retry_action",
)


def _comparable(context, first, records, info):
    calls = current_tool_calls(context.messages)
    if (
        len(calls) != 1
        or calls[0]["name"] not in {"rag_retrieve", "rag_retriever"}
        or calls[0]["args"].get("transform")
        or any(
            context.shared_state.get(key)
            for key in (
                "document_action",
                "tool_evidence",
                "conversation_history",
                "relevant_memories",
            )
        )
    ):
        return False
    plan = info.get("plan") or {}
    # 合并会解封再封装，纠错会改写条数。先检查原始数量与首遍截断位。
    raw = first.get("retrieval_diagnostics") or {}
    initial = first.get("retrieval_evidence") or []
    size = len(records)
    if not (0 < size < plan.get("budgets", {}).get("final_k", 0)):
        return False
    return (
        raw.get("degraded") is False
        and info.get("state") == "accept"
        and info.get("should_generate") is True
        and info.get("degraded") is False
        and info.get("filter_kind") in {"none", "source_set", "milvus_expression"}
        and bool(info.get("filter_fingerprint"))
        and plan.get("query_type") in {"semantic", "exact"}
        and plan.get("degraded") is False
        and plan.get("facet_count") == 0
        and not plan.get("facet_ids")
        and not info.get("uncovered_facets")
        and not (info.get("corrections") or {}).get("matched")
        and not info.get("publication")
        and probability(info.get("max_relevance")) is not None
        and size == len(initial) == raw.get("document_count")
        and not any(item.get("degraded") for item in initial)
    )


def _no_gain(old, new, *, reranked=False):
    if (
        old.get("degraded")
        or new.get("degraded")
        or not new["content"].strip()
        or new["source"].strip().lower() in {"", "unknown"}
        or any(old[k] != new[k] for k in ("source", "title", "content"))
    ):
        return False
    before, after = evidence_to_document(old), evidence_to_document(new)
    if evidence_relevance(before) is None or evidence_relevance(after) is None:
        return False
    # 仅在临时副本上剥离排名信号。独立分必须同源且无上升，其他支撑元数据逐项保留。
    left, right = before.metadata, after.metadata
    for meta in (left, right):
        meta.pop("score", None)
        meta.pop("rrf_score", None)
        meta.pop("retrieval_score", None)
    keys = (
        ("rerank_score",)
        if reranked
        else ("rerank_score", "rerank_probability", "rerank_prob", "grade_score")
    )
    for key in keys:
        if left.get(key) != right.get(key):
            decode = finite_real if key == "rerank_score" else probability
            a, b = decode(left.pop(key, None)), decode(right.pop(key, None))
            if a is None or b is None or (not reranked and b > a):
                return False
    if "child_evidence" in left or "child_evidence" in right:
        a, b = left.pop("child_evidence", None), right.pop("child_evidence", None)
        if not a or not b or not _no_gain(a, b, reranked=reranked):
            return False
    return left == right


def record_progress(
    context: SkillContext, previous_info, previous_records, results, result: SkillResult
):
    shared = result.state_updates.get("shared_state", {})
    info = shared.get("retrieval_diagnostics")
    if not isinstance(info, dict):
        return
    # 只信任本节点本轮计算的进度，不能从 MCP 透传。
    info.pop("thinking_progress", None)
    if (
        len(results) != 1
        or context.mode != "thinking"
        or context.is_rewrite_limit_reached
        or not context.shared_state.get("correction_original_question")
        or not env_enabled("THINKING_RETRIEVAL_EARLY_STOP_ENABLED", default=True)
    ):
        return
    try:
        records = shared["retrieval_evidence"]
        if not _comparable(context, results[0].state_updates["shared_state"], records, info):
            return
        count = context.rewrite_count
        adjacent = (
            count > 0
            and context.shared_state.get("thinking_rewrite_round") == count
            and (previous_info or {}).get("thinking_progress", {}).get("round") == count - 1
            and all(previous_info.get(key) == info.get(key) for key in _SCOPE)
            and len(previous_records) == len(records)
        )
        progress = {"round": count, "stalled": False}
        if adjacent and info["max_relevance"] <= previous_info["max_relevance"]:
            progress["stalled"] = all(
                _no_gain(old, new) for old, new in zip(previous_records, records)
            )
        elif adjacent and count == 1 and len(records) == 1:
            # 重排分随查询措辞上升，只有同一实测信号变化才允许后续检查具名全文。
            old, new = previous_records[0], records[0]
            if (
                previous_info["max_relevance"] == rerank_probability(old["metadata"])
                and info["max_relevance"] == rerank_probability(new["metadata"])
                and _no_gain(old, new, reranked=True)
            ):
                progress["reranked_only"] = True
        info["thinking_progress"] = progress
    except Exception as exc:
        log.debug("Retrieval progress unavailable: {}", type(exc).__name__)


def stalled_question(context: SkillContext) -> str | None:
    """Keep the user's constraints when a rewrite reproduced the same evidence."""
    shared = context.shared_state
    info = shared.get("retrieval_diagnostics") or {}
    progress = info.get("thinking_progress") if isinstance(info, dict) else None
    if (
        isinstance(progress, dict)
        and progress.get("stalled") is True
        and progress.get("round") == context.rewrite_count > 0
        and shared.get("thinking_rewrite_round") == context.rewrite_count
    ):
        return shared.get("correction_original_question")
    return None
