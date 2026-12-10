"""Qualify a repeated lookup against the user's original field and the retained text."""

import re
from functools import partial
from pathlib import PurePath

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from core.local_rag_generation import attribute_pair, bounded_inputs
from utils.log_utils import log


def rewritten_attributes(context, model, inputs):
    """Keep rewritten lookups separate from first-turn and mixed conversations."""
    shared = context.shared_state
    original = shared.get("correction_original_question")
    messages = context.messages
    if (
        context.mode != "thinking"
        or context.rewrite_count <= 0
        or len(messages) != 3 * (context.rewrite_count + 1)
        or not isinstance(original, str)
        or inputs["question"] != original
        or any(
            shared.get(k)
            for k in (
                "conversation_history",
                "relevant_memories",
                "document_action",
                "tool_evidence",
                "query_transform",
                "filter_expr",
            )
        )
    ):
        return None
    pair = attribute_pair(model, inputs, rewritten=True)
    if not pair:
        return None
    # 每次改写也写入 HumanMessage。只有保留完整原问的纯检索轨迹可沿用原问限定。
    focused = original.rsplit("，", 1)[-1].rstrip("？?")
    for i in range(0, len(messages), 3):
        human, ai, tool = messages[i : i + 3]
        if not (
            isinstance(human, HumanMessage)
            and human.content == original
            and isinstance(ai, AIMessage)
            and len(ai.tool_calls) == 1
            and not ai.invalid_tool_calls
            and isinstance(tool, ToolMessage)
            and tool.status == "success"
        ):
            return None
        call = ai.tool_calls[0]
        args = call.get("args") or {}
        if (
            call.get("name") not in {"rag_retrieve", "rag_retriever"}
            or not call.get("id")
            or tool.tool_call_id != call["id"]
            or (tool.name and tool.name != call["name"])
            or not isinstance(args, dict)
            or set(args) != {"query"}
            or args["query"] not in (original, focused)
        ):
            return None
    return pair


def _covers_title(item, title):
    from documents.document_registry import get_document_registry

    try:
        meta = item["metadata"]
        return get_document_registry().covers_published_file(
            item["source"],
            meta["document_id"],
            meta["file_hash"],
            meta["ingestion_generation"],
            {meta["chunk_id"]: item["content"]},
            title=title,
        )
    except Exception as exc:
        log.debug("Document coverage unavailable: {}", type(exc).__name__)
        return False


def repeated_source_check(context, model, relevant):
    """Return a deferred local read only for a denied, repeated, named field lookup."""
    if relevant is not False or context.rewrite_count != 1:
        return None
    shared = context.shared_state
    info = shared.get("retrieval_diagnostics") or {}
    try:
        progress = info.get("thinking_progress") or {}
        if (
            progress.get("reranked_only") is not True
            or progress.get("round") != 1
            or shared.get("thinking_rewrite_round") != 1
            or info.get("filter_kind") != "none"
            or (info.get("plan") or {}).get("query_transform")
        ):
            return None
        question = shared["correction_original_question"]
        match = re.match(r"^(?:根据|依据|按照|按)([\u4e00-\u9fff]{2,24})，", question)
        records = shared["retrieval_evidence"]
        (item,) = records
        if not match or PurePath(item["source"]).stem != match[1]:
            return None
        inputs = bounded_inputs(
            question,
            "",
            records,
            context.rewrite_count,
            diagnostics=info,
            original_text=item["content"],
        )
        if rewritten_attributes(context, model, inputs):
            return partial(_covers_title, item, match[1])
    except (TypeError, ValueError, KeyError, AttributeError):
        return None
    return None
