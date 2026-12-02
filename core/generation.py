"""Generation decisions shared by Fast and Thinking at the evidence boundary."""

import re

from core.intent.document_request import mentions_source
from core.prompts.answer_language import answer_language_hint
from core.prompts.domain_profile import personal_rag_enabled
from utils.log_utils import log


def _requested_detail(question):
    if re.search(r"\bwhen\b|\bwhat time\b|\b(?:clock|opening) (?:time|hour)\b", question, re.I):
        return "the requested time"
    match = re.search(
        r"\b(?:what|which)\s+(?:(?:is|are)\s+)?(?:the\s+)?"
        r"([A-Za-z][A-Za-z -]{1,70}?)\s+(?:of|for|is|are)\s",
        question,
        re.I,
    )
    return "the " + match[1].strip().lower() if match else "the requested information"


def action_language(question):
    target = answer_language_hint(question)
    if target:
        return target
    if re.match(r"(?:por favor[, ]+)?(?:consulta|lee|revisa|según|comprueba)\b", question, re.I):
        return "西班牙语"
    if re.search(r"[\u3400-\u9fff]", question):
        return "中文"
    if re.match(
        r"(?:please\s+)?(?:read|consult|check|look up|according to|use|from|in)\b", question, re.I
    ):
        return "英语"
    return None


def _named_evidence(question, evidence):
    from core.retrieval.evidence import normalize_evidence_list

    records, _ = normalize_evidence_list(evidence)
    return [
        item
        for item in records or []
        if isinstance(item.get("source"), str)
        and mentions_source(question, item["source"])
        and all(
            item["metadata"].get(k)
            for k in ("document_id", "file_hash", "chunk_id", "ingestion_generation")
        )
        and not item["metadata"].get("correction_id")
    ]


def unfiltered_read(diagnostics, shared):
    return (
        isinstance(diagnostics, dict)
        and diagnostics.get("filter_fingerprint") == "none"
        and not shared.get("filter_expr")
        and diagnostics.get("degraded") is False
        and (diagnostics.get("publication") or {}).get("available") is not False
        and not (diagnostics.get("publication") or {}).get("reason")
    )


def source_before_rewrite(context):
    """Keep one earlier source for a scoped refusal within this question."""
    shared = context.shared_state
    diag = shared.get("retrieval_diagnostics") or {}
    question = shared.get("correction_original_question")
    if (
        not question
        or diag.get("state") != "accept"
        or not unfiltered_read(diag, shared)
        or not personal_rag_enabled("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED")
    ):
        return None
    try:
        matches = _named_evidence(question, shared.get("retrieval_evidence", []))
        identities = {(item["source"], item["metadata"]["document_id"]) for item in matches}
        return matches[0] if len(identities) == 1 else None
    except Exception as exc:
        log.debug("Earlier original source unavailable: {}", type(exc).__name__)
        return None


def terminal_notice(question, state, diagnostics, evidence, *, empty, weak, token_budget=2048):
    """Return a refusal and optionally the exact published evidence used in it."""
    unavailable = (diagnostics.get("publication") or {}).get("available") is False
    kind = "unavailable" if unavailable else state
    default = {
        "weak": weak,
        "conflict": "检索到的资料存在无法自动消解的版本冲突，请指定适用版本或权威来源后重试。",
        "unavailable": "文档可用状态暂时无法核验，请稍后重试。",
    }.get(kind, empty)
    if not personal_rag_enabled("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED"):
        return default, None, unavailable
    language = answer_language_hint(question)
    if language not in {"英语", "西班牙语"}:
        return default, None, unavailable
    english = language == "英语"
    if kind == "conflict":
        return (
            (
                "The retrieved records conflict. Please specify the applicable version or authority."
                if english
                else "Las fuentes discrepan. Indique la versión o la fuente aplicable."
            ),
            None,
            False,
        )
    unavailable_text = (
        "I could not verify the availability of the source. Please try again."
        if english
        else "No pude comprobar la disponibilidad de la fuente. Vuelva a intentarlo."
    )
    if unavailable:
        return unavailable_text, [], True
    if kind != "weak":
        return (
            (
                "I could not find relevant evidence in the available records."
                if english
                else "No encontré evidencia pertinente en las fuentes disponibles."
            ),
            [],
            False,
        )
    from core.retrieval.evidence import prepare_evidence

    try:
        named = _named_evidence(question, evidence)
        prepared = prepare_evidence(named, token_budget=token_budget) if named else {}
        if (prepared.get("publication") or {}).get("available") is False:
            return unavailable_text, [], True
        cited = prepared.get("evidence", [])[:1]
    except Exception as exc:
        log.warning("Source verification unavailable: {}", type(exc).__name__)
        return unavailable_text, [], True
    detail = _requested_detail(question)
    content = (
        f"The retrieved material does not establish {detail}."
        if english
        else "La información solicitada no se puede confirmar con el material recuperado."
    )
    return content + (" [证据1]" if cited else ""), cited, False


def coverage_after_packing(documents, diagnostics, publication):
    from core.retrieval.coverage import recheck_coverage

    checked = recheck_coverage(documents, diagnostics)
    if publication and publication.get("reason"):
        return {
            **(checked or {}),
            "state": "weak" if documents else "empty",
            "should_generate": False,
            "degraded": True,
            "max_relevance": None,
            "publication": publication,
        }
    return checked
