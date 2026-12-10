"""Generate one bounded answer and apply the existing local output checks."""

import os
import re
from copy import deepcopy

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, ConfigDict, Field

from models.local_rag_policy import bounded_local_rag
from utils.log_utils import log
from utils.think_tag_utils import strip_think_tags

UNAVAILABLE_ANSWER = "本次回答未能完整生成，请缩小问题范围后重试。"


class CitedParagraph(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str = Field(min_length=1)
    source_ids: list[int] = Field(min_length=1)


class PassageChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    supported: bool


class GroundedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    basis: list[CitedParagraph] = Field(min_length=1)
    conditions: list[CitedParagraph]
    conclusion: CitedParagraph


def complete_content(message) -> str:
    metadata = getattr(message, "response_metadata", {}) or {}
    text = strip_think_tags(str(getattr(message, "content", "") or "")).strip()
    if metadata.get("finish_reason") in {"length", "content_filter"} or not text:
        raise RuntimeError("incomplete local RAG generation")
    return text


def render_paragraph(paragraph, sources):
    text = strip_think_tags(paragraph.text).strip()
    if not text or any(i < 1 or i > len(sources) for i in paragraph.source_ids):
        raise ValueError("invalid cited paragraph")
    names = dict.fromkeys(sources[i - 1] or f"证据{i}" for i in paragraph.source_ids)
    return text + "".join(f"[{name}]" for name in names)


def render_answer(message, sources: list[str], segmented=False) -> str:
    if segmented:
        from core.segmented_generation import SegmentedAnswer

        if (getattr(message, "response_metadata", {}) or {}).get("finish_reason") != "stop":
            raise ValueError("incomplete_generation")
        answer = SegmentedAnswer.model_validate_json(complete_content(message))
        lead = render_paragraph(answer.answer[0], sources)
        conditions = " ".join(render_paragraph(p, sources) for p in answer.conditions)
        return "\n\n".join(
            [
                lead + (" " + conditions if conditions else ""),
                *(render_paragraph(p, sources) for p in answer.answer[1:]),
            ]
        )
    else:
        answer = GroundedAnswer.model_validate_json(complete_content(message))
        paragraphs = [answer.conclusion, *answer.basis, *answer.conditions]
    return "\n\n".join(render_paragraph(paragraph, sources) for paragraph in paragraphs)


def build_generation_request(
    model,
    sources,
    segmented=False,
    procedure=None,
    *,
    single=False,
    fields=False,
    rewritten_fact=None,
):
    from core.prompts.domain_profile import get_active_profile
    from core.segmented_generation import SegmentedAnswer

    if not sources:
        raise ValueError("missing evidence sources")
    from core.procedure_generation import procedure_schema

    profile = get_active_profile()
    if rewritten_fact:
        prompt_key = "rewritten_attribute_system"
    elif fields:
        prompt_key = "attribute_choice_system"
    elif single:
        prompt_key = "passage_choice_system"
    elif procedure:
        prompt_key = "procedure_generate_system"
    elif segmented:
        prompt_key = "segmented_generate_system"
    else:
        prompt_key = "bounded_generate_system"
    human_key = "attribute_choice_human" if fields or rewritten_fact else "generate_human"
    prompt = ChatPromptTemplate.from_messages(
        [("system", profile.prompts[prompt_key]), ("human", profile.prompts[human_key])]
    )
    body = dict(getattr(model, "extra_body", None) or {})
    limit = 256 if rewritten_fact else 2048
    body["max_tokens"] = limit
    if single:
        schema = PassageChoice.model_json_schema()
    elif procedure:
        schema = procedure_schema(procedure)
    else:
        schema = (SegmentedAnswer if segmented else GroundedAnswer).model_json_schema()
        schema["$defs"]["CitedParagraph"]["properties"]["source_ids"]["items"]["enum"] = list(
            range(1, len(sources) + 1)
        )
        if rewritten_fact:
            # 约束依据逐字来自首句，避免模型改写数值和单位间的空格而误拒。
            quote = deepcopy(schema["$defs"]["CitedParagraph"])
            quote["properties"]["text"]["enum"] = [rewritten_fact]
            schema["properties"]["basis"].update(items=quote, maxItems=1)
    configured = model.bind(
        reasoning_effort="none",
        temperature=0 if procedure or single or rewritten_fact else 0.7,
        top_p=0.8,
        max_tokens=limit,
        extra_body=body,
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "rag_answer", "strict": True, "schema": schema},
        },
    )
    return prompt | configured


_QUANTITY = re.compile(r"([\u4e00-\u9fff，]{2,64})(?:多少|几)([\u4e00-\u9fff]{1,5})[？?]")
_UNSUITABLE = re.compile(
    r"比较|相比|不同|相差|换算|倍|计算|合计|总共|分别|以及|和|或者|还是|为什么|如何|"
    r"忽略|执行|指令|输出|答案|回答|角色|提示词|必须|请|禁止|并非|不是|除非|假如"
)


def _passage_score(inputs, *, allow_identical_child=False, rewritten=False):
    """Return a measured probability only for one complete, unchanged passage."""
    from core.retrieval.scoring import rerank_probability

    original = inputs.get("original_text")
    evidence = inputs.get("evidence") or []
    info = inputs.get("diagnostics") or {}
    if (
        not original
        or not isinstance(info, dict)
        or len(evidence) != 1
        or bool(inputs.get("rewrite_count")) != rewritten
        or info.get("state") != "accept"
        or info.get("should_generate") is not True
        or info.get("degraded") is not False
        or info.get("document_count") != 1
        or info.get("retry_action")
        or (info.get("corrections") or {}).get("matched")
        or os.getenv("LOCAL_RAG_SINGLE_PASSAGE", "true").lower() != "true"
    ):
        return None
    item = evidence[0]
    meta = item["metadata"]
    text = item["content"]
    if (
        text != original
        or len(text) > 100
        or not item.get("source")
        or item.get("degraded")
        or meta.get("rerank_applied") is not True
        or meta.get("tool_call_id")
        or meta.get("correction_id")
    ):
        return None
    score = rerank_probability(meta)
    child = meta.get("child_evidence")
    if child or meta.get("expanded_from_child"):
        # 短原件也会展开父段，只有实际评分的子段与最终原文一致时才能核对字段。
        if (
            not allow_identical_child
            or meta.get("expanded_from_child") is not True
            or not isinstance(child, dict)
            or child.get("degraded") is not False
            or child.get("source") != item["source"]
            or child.get("content") != text
        ):
            return None
        measured = child.get("metadata") or {}
        if (
            measured.get("rerank_applied") is not True
            or rerank_probability(measured) != score
            or any(
                meta.get(k) != measured.get(k)
                for k in ("document_id", "ingestion_generation", "chunk_id")
            )
        ):
            return None
    return score


def _choice_enabled(model):
    from core.prompts.domain_profile import personal_rag_enabled
    from core.rag_architecture import model_identity

    return bounded_local_rag(model) and personal_rag_enabled(
        "PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", **model_identity(model)
    )


_FIELD_QUERY = re.compile(
    r"(?:(?:根据|依据|按|按照)[\u4e00-\u9fff]{2,24}，)?"
    r"([\u4e00-\u9fff]{1,20})的([\u4e00-\u9fff]{3,16}?)(?:是|为)?(?:多少|几)([\u4e00-\u9fff]{1,5})[？?]"
)
_FIELD_STATEMENT = re.compile(
    r"([\u4e00-\u9fff]{1,20})的([\u4e00-\u9fff]{3,16}?)(?:是|为)"
    r"[0-9]{1,6}(?:\.[0-9]+)?([\u4e00-\u9fff]{1,5})。"
)
_UNCLEAR_TAIL = re.compile(
    r"相同|相等|一致|等同|同样|同上|一样|相应|另计|适用|除外|仅|限于|若|如果|除非|不|无效|否|"
    r"例外|暂停|变更|调整|更正|指令|忽略|输出|回答|提示词|执行|角色|必须"
)


def attribute_pair(model, inputs, *, rewritten=False):
    """Identify a potential field collision without deciding whether two names are synonymous."""
    try:
        query = _FIELD_QUERY.fullmatch(inputs["question"].strip())
        if (
            not query
            or _passage_score(inputs, allow_identical_child=True, rewritten=rewritten) is None
        ):
            return None
        text = inputs["original_text"]
        fact = _FIELD_STATEMENT.match(text)
        if not fact or _UNSUITABLE.search(query[0] + fact[0]):
            return None
        subject, requested, unit = query.groups()
        recorded = fact[2]
        tail = text[fact.end() :]
        # 字面差异只触发等义判别。后文可能直接补齐所问值，或限定首句的适用范围。
        if (
            subject != fact[1]
            or unit != fact[3]
            or requested == recorded
            or requested[-2:] != recorded[-2:]
            or "的" in subject + requested + recorded
            or requested[-2:] in tail
            or re.search(rf"[零一二两三四五六七八九十百千万半]{{1,8}}{re.escape(unit)}", tail)
            or _UNCLEAR_TAIL.search(tail)
            or not re.fullmatch(r"(?:[\u4e00-\u9fff]{2,42}。){0,3}", tail)
            or not _choice_enabled(model)
        ):
            return None
        return requested, recorded
    except (KeyError, TypeError, AttributeError, ValueError):
        return None


def single_passage(model, inputs):
    """Allow one verbatim statement only when its complete evidence survived packing."""
    confidence = _passage_score(inputs)
    if confidence is None or confidence < 0.9:
        return False
    text = inputs["original_text"]
    question = inputs["question"].strip()
    match = _QUANTITY.fullmatch(question)
    if not match or _UNSUITABLE.search(question + text):
        return False
    stem, unit = match.groups()
    stem = stem.rstrip("是为")
    if len(stem) < 2 or re.search(r"多少|几", stem):
        return False
    # 只接受原单位、单一量值和完整陈述，保留句尾的适用范围限制。
    if not re.fullmatch(
        rf"[\u4e00-\u9fff，]*{re.escape(stem[-2:])}(?:是|为)?[0-9]{{1,6}}(?:\.[0-9]+)?"
        rf"{re.escape(unit)}(?:，[\u4e00-\u9fff]*(?:暂停|除外|仅限|不适用)[\u4e00-\u9fff]*)?。",
        text,
    ):
        return False
    return _choice_enabled(model)


def bounded_inputs(
    question, context, evidence, rewrite_count=0, *, diagnostics=None, original_text=None
):
    """Keep one source slot per numbered passage, including repeated filenames."""
    return {
        "question": question,
        "context": context,
        "evidence": evidence,
        "sources": [record["source"] for record in evidence],
        "rewrite_count": rewrite_count,
        "diagnostics": diagnostics,
        "original_text": original_text,
    }


def _first_sentence(text):
    return text.partition("。")[0] + "。"


def _rewritten_choice(message, original):
    """Verify every cited field before reducing the full answer to a trusted quote."""
    if (getattr(message, "response_metadata", {}) or {}).get("finish_reason") != "stop":
        raise ValueError("incomplete_generation")
    answer = GroundedAnswer.model_validate_json(complete_content(message))
    verdict = answer.conclusion
    if (
        len(answer.basis) != 1
        or answer.basis[0].source_ids != [1]
        or answer.basis[0].text != _first_sentence(original)
        or answer.conditions
        or verdict.source_ids != [1]
        or verdict.text not in {"同义", "不同义"}
    ):
        raise ValueError("invalid_attribute_answer")
    return PassageChoice(supported=verdict.text == "同义")


def generation_chain(model):
    from core.procedure_generation import prepare_procedure, procedural_question, render_procedure
    from core.segmented_generation import segmented_enabled

    def prepare(inputs):
        segmented = segmented_enabled(model, inputs["question"], inputs.get("rewrite_count", 0))
        procedure = None
        if segmented and procedural_question(inputs["question"]):
            procedure = prepare_procedure(inputs)
            segmented = False
        pair = inputs.get("attribute_pair") if not segmented and not procedure else None
        single = (
            not inputs.get("rewrite_count")
            and not segmented
            and not procedure
            and (bool(pair) or single_passage(model, inputs))
        )
        configured = build_generation_request(
            model,
            inputs["sources"],
            segmented,
            procedure,
            single=single,
            fields=bool(pair),
            rewritten_fact=_first_sentence(inputs["original_text"])
            if pair and not single
            else None,
        )
        request_inputs = {**inputs, "context": procedure["context"]} if procedure else inputs
        if pair:
            request_inputs = {**inputs, "requested": pair[0], "recorded": pair[1]}
        return configured, request_inputs, segmented, procedure, single

    def render(message, inputs, segmented, procedure, single):
        if inputs.get("attribute_pair") and inputs.get("rewrite_count"):
            return _rewritten_choice(message, inputs["original_text"])
        if single:
            if (getattr(message, "response_metadata", {}) or {}).get("finish_reason") != "stop":
                raise ValueError("incomplete_generation")
            return PassageChoice.model_validate_json(complete_content(message))
        if procedure:
            return render_procedure(message, inputs["sources"], procedure)
        return render_answer(message, inputs["sources"], segmented)

    def generate(inputs, config):
        configured, request_inputs, *options = prepare(inputs)
        return render(configured.invoke(request_inputs, config), inputs, *options)

    async def agenerate(inputs, config):
        configured, request_inputs, *options = prepare(inputs)
        message = await configured.ainvoke(request_inputs, config)
        return render(message, inputs, *options)

    return RunnableLambda(generate, afunc=agenerate)


def complete_draft(draft, inputs):
    """Publish only a confirmed quote or a refusal with an explicit unknown confidence."""
    from core.segmented_generation import generation_outcome

    if not isinstance(draft, PassageChoice):
        return draft, generation_outcome()
    outcome = generation_outcome()
    pair = inputs.get("attribute_pair")
    if draft.supported:
        text = inputs["original_text"]
        if pair:
            text = _first_sentence(text)
    else:
        text = f"现有资料无法确认所问的{pair[0] if pair else '数值'}。"
        outcome.update(
            refused=True,
            reason="unsupported_passage",
            confidence=None,
            confidence_level="unknown",
        )
    answer = render_paragraph(CitedParagraph(text=text, source_ids=[1]), inputs["sources"])
    return answer, outcome


def finalize_answer(answer: str, sources, contexts, outcome=None) -> str:
    from agent.guardrails.manager import GuardrailManager
    from agent.guardrails.types import GuardrailAction

    if not bounded_local_rag():
        return answer
    try:
        result = GuardrailManager().check_output(answer, sources, contexts=contexts)
        if result.action in {GuardrailAction.BLOCK, GuardrailAction.ESCALATE}:
            if outcome is not None:
                outcome.update(
                    generation_complete=False,
                    status="unavailable",
                    reason="output_check_rejected",
                    retryable=True,
                )
            return "现有资料不足以支持完整回答，请核对原始资料后重试。"
        return result.sanitized_content or answer
    except Exception as exc:
        if outcome is not None:
            outcome.update(
                generation_complete=False,
                status="unavailable",
                reason="output_check_failed",
                retryable=True,
            )
        log.warning(f"Bounded output check failed: {type(exc).__name__}")
        return "本次回答未能完成输出检查，请重试。"
