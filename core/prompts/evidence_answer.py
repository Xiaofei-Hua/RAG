"""Shared evidence-led answer construction without model or retrieval calls."""

import re

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableBranch, RunnableLambda

from utils.log_utils import log


def correction_prompt_options(metadata):
    """Request separate attribution only when the retained documents include both source types."""
    kinds = {bool(item.get("correction_id")) for item in metadata if not item.get("tool_call_id")}
    return {"fast_mixed_corrections": True} if len(kinds) == 2 else {}


def build_evidence_answer_prompt(*, enabled, compact, numeric, fallback, **model_identity):
    """Use more evidence scaffolding for comparative and verbatim answers."""
    ordinary = _build(enabled=enabled, compact=compact, numeric=numeric, fallback=fallback)
    from core.prompts.answer_task import comparison_instruction_applicable
    from core.prompts.domain_profile import personal_rag_enabled

    if not enabled.get("fast_evidence_led_rules") or not personal_rag_enabled(
        "PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", **model_identity
    ):
        return ordinary
    full = (
        _build(enabled=enabled, compact=False, numeric=numeric, fallback=fallback)
        if compact
        else ordinary
    )
    brief = (
        ordinary
        if compact
        else _build(enabled=enabled, compact=True, numeric=numeric, fallback=fallback)
    )

    def needs_evidence(values):
        question = values["question"]
        return comparison_instruction_applicable(question) or bool(
            re.search(
                r"原文|逐字|逐句|引文|引用原句|\b(?:quot(?:e|ation)s?|verbatim)\b", question, re.I
            )
        )

    def correction_prompt(values):
        from core.prompts.domain_profile import get_active_profile

        rendered = full[0].invoke(values)
        rendered.messages[-1].content += (
            "\n\n" + get_active_profile().prompts["personal_correction_rules"]
        )
        return rendered

    return RunnableBranch(
        (lambda values: values.get("fast_mixed_corrections") is True, correction_prompt),
        (needs_evidence, full[0]),
        brief[0],
    ), full[1] and brief[1]


def _build(*, enabled, compact, numeric, fallback):
    """Build explicit answer rules or return the caller's original prompt."""
    if not any(enabled.values()):
        return fallback, False
    try:
        from core.prompts.domain_profile import get_active_profile

        profile = get_active_profile()
        rules = {key: profile.prompts.get(key) for key, active in enabled.items() if active}
        if any(not isinstance(rule, str) or not rule.strip() for rule in rules.values()):
            return fallback, False
        if enabled["fast_evidence_led_rules"] and compact:
            try:
                candidate = profile.prompts.get("fast_compact_evidence_rules")
                if isinstance(candidate, str) and candidate.strip():
                    candidate.format(
                        question="",
                        context="",
                        fast_response_language="",
                        fast_comparison_guidance="",
                    )
                    rules["fast_evidence_led_rules"] = candidate
            except Exception as exc:
                log.warning("Fast compact rules unavailable: {}", type(exc).__name__)
        if "fast_evidence_comparison_rules" in rules:
            rules["fast_evidence_comparison_rules"].format()
        system = profile.prompts["generate_system"]
        human = profile.prompts["generate_human"].rstrip()
        for key in ("fast_citation_rules",):
            if key in rules:
                system += "\n\n" + rules[key]
        for key in ("fast_query_reread", "fast_evidence_led_rules"):
            if key in rules:
                human += "\n\n" + rules[key]
        prompt = ChatPromptTemplate.from_messages(
            [("system", system), ("human", human + "\n\n/no_think")]
        )
        prompt.format_messages(
            question="", context="", fast_response_language="", fast_comparison_guidance=""
        )
        numeric_rules = None
        if enabled["fast_evidence_led_rules"] and numeric:
            try:
                candidate = profile.prompts.get("fast_numeric_comparison_rules")
                if isinstance(candidate, str) and candidate.strip():
                    numeric_rules = candidate.format()
            except Exception as exc:
                log.warning("Fast numeric rules unavailable: {}", type(exc).__name__)
        contract_enabled = "fast_answer_contract" in rules
        evidence_enabled = "fast_evidence_led_rules" in rules
        if not contract_enabled and not evidence_enabled:
            return prompt, enabled["fast_citation_rules"]
        guided = prompt
        if contract_enabled:
            guided = ChatPromptTemplate.from_messages(
                [
                    ("system", system + "\n\n" + rules["fast_answer_contract"]),
                    ("human", human + "\n\n/no_think"),
                ]
            )
            guided.format_messages(
                question="", context="", fast_response_language="", fast_comparison_guidance=""
            )

        def render(values):
            selected = prompt
            if contract_enabled:
                try:
                    from core.retrieval.comparison import condition_guidance_needed

                    if condition_guidance_needed(values["question"], values["context"]):
                        selected = guided
                except Exception as exc:
                    log.warning("Fast condition guidance unavailable: {}", type(exc).__name__)
            if evidence_enabled:
                language = "原问题明确指定的语言；未指定时用原问题的主要语言"
                try:
                    from core.prompts.answer_language import answer_language_hint

                    language = answer_language_hint(values["question"]) or language
                except Exception as exc:
                    log.warning("Fast language hint unavailable: {}", type(exc).__name__)
                comparison = ""
                try:
                    from core.prompts.answer_task import comparison_instruction_applicable

                    if comparison_instruction_applicable(values["question"]):
                        comparison = rules["fast_evidence_comparison_rules"]
                except Exception as exc:
                    log.warning("Fast comparison instruction unavailable: {}", type(exc).__name__)
                values = {
                    **values,
                    "fast_response_language": language,
                    "fast_comparison_guidance": comparison,
                }
            result = selected.invoke(values)
            if numeric_rules and values.get("fast_kept_evidence"):
                try:
                    import json

                    from core.retrieval.numeric_comparison import numeric_comparison

                    derived = numeric_comparison(values["question"], values["fast_kept_evidence"])
                    if derived is not None:
                        result.messages[-1].content += (
                            "\n\n"
                            + numeric_rules
                            + "\n<<<DERIVED_RECORD_VALUES>>>\n"
                            + json.dumps(derived, ensure_ascii=False)
                            + "\n<<<END_DERIVED_RECORD_VALUES>>>"
                        )
                except Exception as exc:
                    log.warning("Fast numeric guidance unavailable: {}", type(exc).__name__)
            return result

        async def arender(values):
            return render(values)

        return RunnableLambda(render, afunc=arender), enabled["fast_citation_rules"]
    except Exception as exc:
        log.warning("Fast answer prompt unavailable: {}", type(exc).__name__)
        return fallback, False
