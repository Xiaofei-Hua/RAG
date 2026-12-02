"""Deterministic checks for annotated facts and their published citations."""

import re
import unicodedata

_CITATION = r"\[(?:证据\s*)?([1-9]\d{0,3})\]"
_TRAILING_CITATIONS = re.compile(r"([。.!?！？])([ \t]*(?:" + _CITATION + r"[ \t]*)+)")


def _normalize(text):
    normalized = unicodedata.normalize("NFKC", text).casefold()
    normalized = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", normalized)
    return " ".join(normalized.split())


def _contains(text, alternatives):
    for value in alternatives:
        term = _normalize(value)
        if not term:
            continue
        pattern = (r"(?<!\d)" if term[0].isdigit() else "") + re.escape(term)
        if term[-1].isdigit():
            pattern += r"(?!\d)"
        if re.search(pattern, text):
            return True
    return False


def _fact(assertion, answer, clauses, evidence):
    terms = assertion["any_of"]
    if _contains(answer, assertion.get("none_of", [])) or not _contains(answer, terms):
        return False
    subject = assertion.get("about")
    cited = assertion.get("source") or assertion.get("chunk_id")
    if not subject and not cited:
        return True
    matched = [
        clause
        for clause in clauses
        if _contains(clause, terms) and (not subject or _contains(clause, subject))
    ]
    if not cited:
        return bool(matched)
    citations = [int(index) - 1 for clause in matched for index in re.findall(_CITATION, clause)]
    if not citations:
        return False
    if evidence is None:
        return None
    for index in citations:
        if index >= len(evidence):
            continue
        item = evidence[index]
        metadata = item.get("metadata") or {}
        if any(
            assertion.get(key) and assertion[key] != (item.get(key) or metadata.get(key))
            for key in ("source", "chunk_id")
        ):
            continue
        text = _normalize(item.get("content") or "")
        if _contains(text, assertion.get("evidence_any_of", terms)):
            return True
    return False


def content_score(case, body, generation_evidence):
    if not body.strip():
        return 0.0
    answer = _normalize(body)
    if not case.answer_assertions:
        if case.reference_answer and answer == _normalize(case.reference_answer):
            return 1.0
        return None
    # 句末标点后的引用仍属于前一句。编号保持实际送入模型时的顺序。
    cited = _TRAILING_CITATIONS.sub(r"\2\1", body)
    clauses = [_normalize(s) for s in re.split(r"[。！？!?，,；;\n]|\.(?=\s|$)", cited)]
    verdicts = [
        _fact(rule, answer, clauses, generation_evidence) for rule in case.answer_assertions
    ]
    if False in verdicts:
        return 0.0
    return None if None in verdicts else 1.0
