"""Reduce unowned backfill only for fully scoped comparison questions."""

import re

from core.rag_architecture import enabled as rag_enabled
from core.retrieval.authority import structured_version_conflict
from core.retrieval.comparison import (
    _attribute_terms,
    comparison_witness,
    typed_comparison,
    value_presentation_clause,
)
from core.retrieval.coverage import evidence_relevance
from core.retrieval.numeric_comparison import _UNIT
from utils.log_utils import log

_REFERENCES = re.compile(
    r"\b(?:see|refer\w*)\b|\baccording\s+to\b|参见|参考|详见|见附|依据|按照"
    r"|\[\d+(?:\s*[,–-]\s*\d+)*\]",
    re.IGNORECASE,
)
_SCOPED_FIELD = re.compile(
    r"[（(]\s*(?:限|据|以|来源|参考|根据)|附录|仅用|以.{1,48}为准|参见|详见|见附|依据|按照|"
    r"(?:参考|根据)(?:资料|文档|附件|手册|版本|报告)|\[\d+(?:\s*[,–-]\s*\d+)*\]|"
    r"\b(?:appendix|see|according\s+to|refer(?:ring)?\s+to|(?:with\s+)?reference\s+to)\b|"
    r"\b(?:from|using|in)\b.*\b(?:manual|reports?|notes|edition|appendix)\b",
    re.IGNORECASE,
)


def comparison_request_is_closed(question, anchors, attribute):
    """Check that a typed comparison covers the complete original request."""
    text = " ".join(question.strip().split()).rstrip(".!?。！？")
    if any(_SCOPED_FIELD.search(part) for part in (*anchors, attribute)):
        return False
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
            if value_presentation_clause(clause):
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
    tail = re.search(r"[，,]([^，,]*)$", text)
    if tail and value_presentation_clause(tail[1]):
        if re.search(r"[和与、及]", attribute) and {"和", "与", "、", "及", "以及"}.intersection(
            _attribute_terms(attribute)
        ):
            return False
        text = text[: tail.start()]
    return bool(
        re.fullmatch(
            rf"(?:将单位统一为{_UNIT}[，,]\s*)?(?:请\s*)?(?:比较|对比)\s*"
            rf"{a}(?:和|与){b}(?:记录)?的{field}"
            rf"(?:[，,]\s*统一为{_UNIT})?"
            r"(?:[，,]\s*并说明能否据此判断相同静压下谁的风量更大)?",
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
    if not rag_enabled("RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED"):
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
