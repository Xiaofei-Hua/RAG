"""Reduce unowned backfill only for fully scoped comparison questions."""

import os
import re

from core.retrieval.authority import structured_version_conflict
from core.retrieval.comparison import comparison_witness, typed_comparison
from core.retrieval.coverage import evidence_relevance
from core.retrieval.numeric_comparison import _UNIT
from utils.log_utils import log

_REFERENCES = re.compile(
    r"\b(?:see|refer\w*)\b|\baccording\s+to\b|参见|参考|详见|见附|依据|按照"
    r"|\[\d+(?:\s*[,–-]\s*\d+)*\]",
    re.IGNORECASE,
)


def comparison_request_is_closed(question, anchors, attribute):
    """Check that a typed comparison covers the complete original request."""
    text = " ".join(question.strip().split()).rstrip(".!?。！？")
    a, b = map(re.escape, anchors)
    field = re.escape(attribute)
    english = re.match(
        rf"compare\s+(?:the\s+)?{field}\s+of\s+(?:the\s+)?{a}" rf"\s+and\s+(?:the\s+)?{b}(?=$|,)",
        text,
        re.IGNORECASE,
    )
    if english:
        tail = text[english.end() :]
        for clause in tail.split(",")[1:]:
            clause = clause.strip()
            if clause.casefold() == "giving each value":
                continue
            units = re.fullmatch(
                rf"(?:express both|expressing (?P<field>.+?)) in {_UNIT}", clause, re.IGNORECASE
            )
            if units:
                target = units["field"]
                if target and not re.search(rf"\b{re.escape(target)}\b", attribute, re.IGNORECASE):
                    return False
                continue
            if re.fullmatch(
                r"and (?:say|state) which has the (?:larger|smaller|higher|lower) value "
                r"for each (?:property|attribute)",
                clause,
                re.IGNORECASE,
            ):
                continue
            if re.fullmatch(
                r"and state whether these records establish which (?:fan|blower|device|one) "
                r"has greater airflow at the same static pressure",
                clause,
                re.IGNORECASE,
            ):
                continue
            return False
        return True
    return bool(
        re.fullmatch(
            rf"(?:将单位统一为{_UNIT}[，,]\s*)?(?:请\s*)?(?:比较|对比)\s*"
            rf"{a}(?:和|与){b}(?:记录)?的{field}"
            rf"(?:[，,]\s*统一为{_UNIT})?"
            r"(?:[，,]\s*(?:并说明能否据此判断相同静压下谁的风量更大|"
            r"并分别给出数值|并列出文档给出的数值))?",
            text,
            re.IGNORECASE,
        )
    )


def comparison_is_supported(question, documents):
    """Recognize relevant evidence, including explicit absence, for a closed question."""
    try:
        parsed = typed_comparison(question)
        if not parsed:
            return False
        anchors, attribute = parsed
        if not comparison_request_is_closed(question, anchors, attribute):
            return False
        # 版本冲突由元数据定义，正文不含对象名也不能被筛除。
        if structured_version_conflict(documents):
            return False
        scores = [evidence_relevance(document) for document in documents]
        if any(score is None for score in scores):
            return False
        return all(
            any(
                score >= 0.35
                and comparison_witness(document.page_content, anchor, attribute, anchors)
                for document, score in zip(documents, scores)
            )
            for anchor in anchors
        )
    except Exception as exc:
        log.warning("Comparison relevance unavailable: {}", type(exc).__name__)
        return False


def select_supported_comparison(question, documents, plan):
    """Return a stable subset, or the original evidence when scope is uncertain."""
    if os.getenv("RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED", "false").lower() != "true":
        return documents
    try:
        parsed = typed_comparison(question)
        if not parsed or parsed != (plan.facet_anchors, plan.facet_attribute):
            return documents
        if not comparison_is_supported(question, documents):
            return documents
        anchors, _attribute = parsed
        names = [
            re.compile(
                (r"(?<![a-z0-9_])" if name[:1].isascii() else "")
                + re.escape(name.casefold())
                + (r"(?![a-z0-9_])" if name[-1:].isascii() else "")
            )
            for name in anchors
        ]
        kept = [
            document
            for document in documents
            if any(name.search(document.page_content.casefold()) for name in names)
        ]
        if any(_REFERENCES.search(document.page_content) for document in kept):
            return documents
        return kept
    except Exception as exc:
        log.warning("Comparison evidence selection unavailable: {}", type(exc).__name__)
        return documents
