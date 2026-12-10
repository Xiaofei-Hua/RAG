"""Deliver complete, narrowly recognized measurement comparisons without a model."""

import re
from dataclasses import dataclass
from decimal import Decimal

from core.prompts.answer_task import comparison_instruction_applicable
from core.retrieval.numeric_comparison import _UNIT, _phrase, _unit, numeric_comparison
from utils.log_utils import log

_NUMBER = r"[+−-]?\d+(?:\.\d+)?"
_ENTITY = r"[\w\u4e00-\u9fff -]{1,80}?"
_CN_ATTRIBUTE = r"(?:标称风量|记录风量|风量)"
_EN_ATTRIBUTE = r"(?:recorded airflow rates?|nominal flow rates?)"
_QUESTIONS = (
    (
        "zh",
        rf"(?:将单位统一为(?P<before>{_UNIT})[，,]\s*)?"
        rf"(?:请\s*)?(?:比较|对比)\s*(?P<a>{_ENTITY})(?:和|与)(?P<b>{_ENTITY})"
        rf"(?:记录)?的(?P<attribute>{_CN_ATTRIBUTE})"
        rf"(?:[，,]\s*统一为(?P<after>{_UNIT}))?"
        r"(?P<condition>[，,]\s*并说明能否据此判断相同静压下谁的风量更大)?[。.!?？]?",
    ),
    (
        "en",
        rf"compare\s+(?:the\s+)?(?P<attribute>{_EN_ATTRIBUTE})\s+of\s+"
        rf"(?:the\s+)?(?P<a>{_ENTITY})\s+and\s+(?:the\s+)?(?P<b>{_ENTITY})"
        rf",\s*express both in (?P<after>{_UNIT})"
        r"(?P<condition>,\s*and state whether these records establish which "
        r"(?:fan|blower|device|one) has greater airflow at the same static pressure)?[.!?]?",
    ),
)


@dataclass(frozen=True)
class Measurement:
    entity: str
    original_value: str
    original_unit: str
    converted_value: str
    unit: str
    source_number: int
    pressure: str | None
    missing_pressure: str | None
    evidence_text: str


@dataclass(frozen=True)
class ComparisonPlan:
    language: str
    attribute: str
    relation: str
    records: tuple[Measurement, Measurement]
    same_pressure_requested: bool


def _record(text, entity, attribute, chinese):
    name = re.escape(entity)
    phrase = _phrase(attribute, chinese)
    value = rf"(?P<value>{_NUMBER})\s*(?P<unit>{_UNIT})"
    pressure = rf"(?P<pressure>{_NUMBER})\s*Pa"
    missing = rf"(?P<missing>{_NUMBER})\s*Pa"
    if chinese:
        pattern = (
            rf"{name}(?:风量记录。\s*|的?\s*)"
            rf"(?:测试静压为{pressure}时[，,]\s*)?{phrase}\s*为\s*{value}。?"
            rf"(?:\s*此记录未提供{missing}静压下的风量。?)?"
        )
    else:
        pattern = (
            rf"{name}(?:(?:\s+airflow)?\s+measurement record\.\s*(?:the\s+)?|\s+)"
            rf"{phrase}\s+(?:is|are)\s+{value}"
            rf"(?:\s+at a static pressure of {pressure})?\.?"
            rf"(?:\s*This record contains no airflow measurement at {missing}\.?)?"
        )
    return re.fullmatch(pattern, text.strip(), re.IGNORECASE)


def comparison_task(question):
    """Match the complete supported calculation, including its target unit."""
    text = " ".join(question.strip().split())
    if re.search(r"M[3³]/", text):
        return None
    for language, pattern in _QUESTIONS:
        task = re.fullmatch(pattern, text, re.IGNORECASE)
        if task:
            fields = task.groupdict()
            if bool(fields.get("before")) != bool(
                fields.get("after")
            ) and comparison_instruction_applicable(text):
                return language, task
    return None


def comparison_profile_supported(profile):
    from core.prompts.domain_profile import general_prompts

    return (
        profile.name == "general"
        and not profile.section_template
        and profile.prompts == general_prompts()
    )


def calculation_retrieval_applies(question):
    """Keep ordinary retrieval when the task or domain cannot use the calculator."""
    from core.prompts.domain_profile import get_active_profile

    try:
        return comparison_task(question) is not None and comparison_profile_supported(
            get_active_profile()
        )
    except Exception as exc:
        log.warning("Comparison routing unavailable: {}", type(exc).__name__)
        return False


def _build(question, evidence):
    parsed = comparison_task(question)
    if parsed is None:
        return None
    language, task = parsed
    anchors = (task["a"].strip(), task["b"].strip())
    derived = numeric_comparison(question, evidence)
    if derived is None or [r["entity"] for r in derived["records"]] != list(anchors):
        return None
    records = []
    seen = set()
    for number, item in enumerate(evidence, 1):
        content = item["content"]
        owners = [
            entity
            for entity in anchors
            if re.search(
                (r"(?<![a-z0-9_])" if entity[0].isascii() else "")
                + re.escape(entity)
                + (r"(?![a-z0-9_])" if entity[-1].isascii() else ""),
                content,
                re.IGNORECASE,
            )
        ]
        if not owners:
            continue
        if len(owners) != 1 or owners[0] in seen or item.get("degraded"):
            return None
        entity = owners[0]
        match = _record(content, entity, task["attribute"], language == "zh")
        if match is None:
            return None
        computed = derived["records"][anchors.index(entity)]
        if (
            computed["source_number"] != number
            or computed["original_value"] != match["value"].replace("−", "-")
            or computed["original_unit"] != match["unit"].casefold()
        ):
            return None
        pressure, missing = match["pressure"], match["missing"]
        if task["condition"] and pressure is None:
            return None
        if pressure is not None and missing is not None:
            if Decimal(pressure.replace("−", "-")) == Decimal(missing.replace("−", "-")):
                return None
        records.append(
            Measurement(
                entity,
                match["value"],
                match["unit"],
                computed["converted_value"],
                computed["unit"],
                number,
                pressure,
                missing,
                content,
            )
        )
        seen.add(entity)
    if len(records) != 2:
        return None
    records.sort(key=lambda record: anchors.index(record.entity))
    return ComparisonPlan(
        language, task["attribute"], derived["relation"], tuple(records), bool(task["condition"])
    )


def build_comparison_plan(question: str, evidence: list[dict]) -> ComparisonPlan | None:
    """Return a fully covered plan, otherwise preserve ordinary generation."""
    try:
        return _build(question, evidence)
    except Exception as exc:
        log.warning("Comparison plan unavailable: {}", type(exc).__name__)
        return None


def render_comparison_plan(plan: ComparisonPlan) -> str:
    """Render only source-bound facts and exact arithmetic from the plan."""
    chinese = plan.language == "zh"
    facts, expressions, citations = [], [], []
    for record in plan.records:
        citation = f"[证据{record.source_number}]"
        citations.append(citation)
        original = f"{record.original_value} {record.original_unit}"
        converted = f"{record.converted_value} {record.unit}"
        fact = (
            f"- {record.entity}：原记录为 {original}"
            if chinese
            else f"- {record.entity}: recorded {original}"
        )
        if _unit(record.original_unit.casefold()) != record.unit:
            fact += f"，换算为 {converted}" if chinese else f", converted to {converted}"
        if record.pressure is not None:
            fact += (
                f"；静压为 {record.pressure} Pa"
                if chinese
                else f"; static pressure: {record.pressure} Pa"
            )
        fact += f"。{citation}" if chinese else f". {citation}"
        if record.missing_pressure is not None:
            fact += (
                f" 此记录未提供 {record.missing_pressure} Pa 静压下的风量。{citation}"
                if chinese
                else f" This record contains no airflow measurement at {record.missing_pressure} Pa. {citation}"
            )
        facts.append(fact)
        expressions.append(f"{record.entity}: {converted} {citation}")
    relation = f" {plan.relation} ".join(expressions)
    comparison = (
        f"记录值比较：{relation}。" if chinese else f"Recorded-value comparison: {relation}."
    )
    if plan.same_pressure_requested:
        a, b = plan.records
        if Decimal(a.pressure.replace("−", "-")) == Decimal(b.pressure.replace("−", "-")):
            conclusion = (
                f"在记录的 {a.pressure} Pa 静压下，上述数值关系成立；不能据此认定其它工况相同或整体性能优劣。"
                if chinese
                else f"The relation holds at the recorded static pressure of {a.pressure} Pa; "
                "this does not establish equality of other conditions or overall performance superiority. "
            )
        else:
            conclusion = (
                "两条记录的静压不同，不能据此判断相同静压下谁的风量更大。"
                if chinese
                else "These records were measured at different static pressures and do not establish "
                "which has greater airflow at the same static pressure. "
            )
        conclusion += "".join(citations)
    else:
        conclusion = (
            "该结论仅比较记录中的数值，不表示整体性能优劣。"
            if chinese
            else "Only the recorded values are compared; this does not establish overall performance superiority."
        )
    return "\n\n".join((plan.attribute, "\n".join(facts), comparison, conclusion))
