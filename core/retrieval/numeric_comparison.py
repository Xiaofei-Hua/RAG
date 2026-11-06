"""Conservative, source-grounded scalar conversion for a single generation."""

import re
from decimal import Decimal, Inexact, localcontext

from core.prompts.answer_task import comparison_instruction_applicable
from core.retrieval.comparison import _attribute_terms, _owned_attribute_clauses, typed_comparison
from utils.log_utils import log

_UNIT = r"(?:m[3³]/[sh]|立方米每(?:秒|小时)|cubic\s+met(?:re|er)s?\s+per\s+(?:second|hour))"
_TARGET_UNIT = (
    r"(?:(?<!\S)|(?<=[(（=:：为成到]))" + _UNIT + r"(?=\s*(?:$|[,.;!?，。；！？、)）\]】]))"
)
_AMBIGUOUS = re.compile(
    r"(?:\band\b|以及|及|和|与|[。！？!?；;，,\n]|\.(?=\s))\s*[+−-]?\d|±|[<>≤≥~～]|"
    r"\d\s*[-–—至到]\s*[+−-]?\d|近似|约|范围|上下界|上限|下限|"
    r"不低于|不高于|至少|至多|或|误差|"
    r"\b(?:or|either|approximately|about|roughly|range|ranges|between|tolerance|"
    r"minimum|maximum|at least|at most|up to|less than|greater than|more than)\b",
    re.IGNORECASE,
)


def _unit(text):
    return "m³/s" if text.endswith(("/s", "每秒", "second")) else "m³/h"


def _phrase(attribute, chinese):
    if chinese:
        return re.escape(attribute.casefold())
    terms = _attribute_terms(attribute)
    return r"\s+".join(
        re.escape(term[:-1]) + "(?:y|ies)" if term.endswith("y") else re.escape(term) + "s?"
        for term in terms
    )


def _build(question, evidence):
    if not comparison_instruction_applicable(question) or re.search(r"M[3³]/", question):
        return None
    targets = {_unit(match[0].lower()) for match in re.finditer(_TARGET_UNIT, question, re.I)}
    if len(targets) != 1:
        return None
    target = targets.pop()
    anchors, attribute = typed_comparison(question)
    chinese = bool(re.search(r"[\u4e00-\u9fff]", attribute))
    terms = (attribute.casefold(),) if chinese else _attribute_terms(attribute)
    phrase = _phrase(attribute, chinese)
    if not terms or not phrase:
        return None
    records = []
    for anchor in anchors:
        candidates = []
        mention = (
            (r"(?<![a-z0-9_])" if anchor[:1].isascii() else "")
            + re.escape(anchor)
            + (r"(?![a-z0-9_])" if anchor[-1:].isascii() else "")
        )
        prefix = (
            "(?:" + re.escape(anchor) + r"\s*(?:的)?\s*)?"
            if chinese
            else r"(?:(?:the\s+)?" + re.escape(anchor) + r"(?:'s)?\s+)?(?:(?:the|a|an)\s+)?"
        )
        scalar = re.compile(
            "^" + prefix + phrase + r"\s*(?:(?:为|是|:|：|=|is|are)\s*)?"
            r"(?P<value>[+−-]?\d+(?:\.\d+)?)\s*(?P<unit>" + _UNIT + r")"
            r"(?P<tail>.*)$",
            re.IGNORECASE,
        )
        for number, item in enumerate(evidence, 1):
            content = item["content"]
            if (
                re.search(mention, content, re.I)
                and re.search(phrase, content, re.I)
                and (_AMBIGUOUS.search(content) or re.search(r"M[3³]/", content))
            ):
                return None
            for clause in _owned_attribute_clauses(content, anchor, attribute, anchors, terms):
                if re.fullmatch(re.escape(anchor) + "风量记录", clause, re.IGNORECASE):
                    continue
                match = scalar.fullmatch(clause)
                if match is None:
                    return None
                tail = match["tail"].strip()
                if tail and not re.match(r"^(?:at\b|under\b|在|当)", tail):
                    return None
                original = match["value"].replace("−", "-")
                value = Decimal(original)
                source_unit = _unit(match["unit"])
                with localcontext() as context:
                    context.traps[Inexact] = True
                    if source_unit != target:
                        value = value * 3600 if target == "m³/h" else value / 3600
                candidates.append(
                    {
                        "entity": anchor,
                        "attribute": attribute,
                        "source_number": number,
                        "original_value": original,
                        "original_unit": match["unit"],
                        "converted_value": format(value, "f"),
                        "unit": target,
                    }
                )
        if len(candidates) != 1:
            return None
        records.append(candidates[0])
    left, right = (Decimal(record["converted_value"]) for record in records)
    relation = ">" if left > right else "<" if left < right else "="
    return {
        "attribute": attribute,
        "unit": target,
        "relation": relation,
        "records": records,
        "record_value_relation": f" {relation} ".join(
            f"{record['entity']}: {record['converted_value']} {target} "
            f"[证据{record['source_number']}]"
            for record in records
        ),
    }


def numeric_comparison(question: str, evidence: list[dict]) -> dict | None:
    """Return an exact record-value relation, or retain the original generation."""
    try:
        return _build(question, evidence)
    except Exception as exc:
        log.warning("Numeric comparison unavailable: {}", type(exc).__name__)
        return None
