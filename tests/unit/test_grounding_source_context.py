"""Grounding sees only the source identities retained for this generation."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.messages import HumanMessage

from agent.eval.judge import split_claims
from agent.guardrails.grounding_guardrail import GroundingGuardrail
from agent.skills.base import SkillContext, SkillStatus
from agent.skills.generate.skill import GenerateSkill


def prepared(source="a.txt"):
    return {
        "evidence": [
            {"content": "甲设备压力为9 MPa。", "source": source, "title": "甲设备"},
            {"content": "乙设备压力为12 MPa。", "source": "b.txt", "title": "乙设备"},
        ],
        "contexts": ["甲设备压力为9 MPa。", "乙设备压力为12 MPa。"],
        "context": "裁剪掉的文档以及追加的历史不能成为核验依据。",
    }


def test_source_context_keeps_current_numbering_and_excludes_history(monkeypatch):
    monkeypatch.setenv("GROUNDING_SOURCE_CONTEXT_ENABLED", "true")
    expected = json.loads(
        (Path(__file__).parents[1] / "fixtures/grounding_source_context.json").read_text()
    )
    result = GenerateSkill._grounding_contexts(prepared())
    assert result == [expected["context"]]
    assert "历史" not in result[0] and "裁剪" not in result[0]
    assert "second.txt" in GenerateSkill._grounding_contexts(prepared("second.txt"))[0]
    assert "second.txt" not in GenerateSkill._grounding_contexts(prepared())[0]


def test_source_context_off_and_legacy_preserve_existing_input(monkeypatch):
    value = prepared()
    monkeypatch.delenv("GROUNDING_SOURCE_CONTEXT_ENABLED", raising=False)
    assert GenerateSkill._grounding_contexts(value) is value["contexts"]
    monkeypatch.setenv("GROUNDING_SOURCE_CONTEXT_ENABLED", "true")
    value["evidence"] = []
    assert GenerateSkill._grounding_contexts(value) is value["contexts"]


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("render_failure", [False, True])
def test_source_context_preserves_all_claims_and_unknown_on_failure(
    monkeypatch, asynchronous, render_failure
):
    monkeypatch.setenv("GROUNDING_SOURCE_CONTEXT_ENABLED", "true")
    if render_failure:
        monkeypatch.setattr(
            "core.retrieval.evidence.render_untrusted_evidence",
            Mock(side_effect=RuntimeError("unavailable")),
        )
    answer = "甲设备压力为9 MPa。\n依据：[证据1] 来源=a.txt"
    seen = []

    def entail(claim, context):
        seen.append((claim, context))
        return SimpleNamespace(supported=True)

    async def aentail(claim, context):
        return entail(claim, context)

    guard = GroundingGuardrail(SimpleNamespace(available=True, entail=entail, aentail=aentail))
    contexts = GenerateSkill._grounding_contexts(prepared())
    result = (
        asyncio.run(guard.acheck(answer, contexts))
        if asynchronous
        else guard.check(answer, contexts)
    )
    assert result.total == len(split_claims(answer)) == 2
    assert result.judged == (0 if render_failure else 2)
    assert result.unknown == (2 if render_failure else 0)
    assert result.faithfulness == (None if render_failure else 1.0)
    assert result.degraded is render_failure
    assert [claim for claim, _ in seen] == ([] if render_failure else split_claims(answer))
    if seen:
        assert all("[证据1] 来源=a.txt" in context for _, context in seen)


def execution_prepared(source):
    value = prepared(source)
    value.update(sources=[source, "b.txt"], scores=[0.9, 0.9])
    return value


@pytest.mark.parametrize("enabled", [False, True])
def test_execute_passes_current_source_context_to_judge(monkeypatch, enabled):
    monkeypatch.setenv("GROUNDING_SOURCE_CONTEXT_ENABLED", str(enabled).lower())
    value = execution_prepared("sync.txt")
    skill = GenerateSkill()
    monkeypatch.setattr(skill, "_prepare_retrieval_evidence", lambda *_: value)
    answer = "甲设备压力为9 MPa。\n依据：[证据1] 来源=sync.txt"
    generate = Mock(return_value=(answer, ""))
    monkeypatch.setattr(skill, "_invoke_with_reasoning", generate)
    seen = []

    def entail(claim, context):
        seen.append((claim, context))
        return SimpleNamespace(supported=True)

    guard = GroundingGuardrail(SimpleNamespace(available=True, entail=entail))
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.check_grounding", guard.check)
    result = skill.execute(
        SkillContext(messages=[HumanMessage(content="压力")], shared_state={"request": "sync"})
    )
    assert result.status is SkillStatus.SUCCESS
    generate.assert_called_once_with("压力", value["context"])
    assert [claim for claim, _ in seen] == split_claims(answer)
    assert len(seen) == 2
    assert all(("[证据1] 来源=sync.txt" in context) is enabled for _, context in seen)
    state = result.state_updates["shared_state"]
    assert state["retrieved_contexts"] == GenerateSkill._grounding_contexts(value)
    assert state["generation_evidence"] == value["evidence"]
    assert state["grounding_assessment"]["judged"] == 2


def test_one_generate_instance_interleaves_without_source_or_claim_leaks(monkeypatch):
    monkeypatch.setenv("GROUNDING_SOURCE_CONTEXT_ENABLED", "true")
    monkeypatch.setattr("langgraph.config.get_stream_writer", lambda: lambda _event: None)
    skill = GenerateSkill()
    values = {name: execution_prepared(f"{name}.txt") for name in ("first", "second")}
    monkeypatch.setattr(skill, "_prepare_retrieval_evidence", lambda _ctx, q: values[q])
    seen = []
    generation_inputs = []

    async def run():
        both_generating = asyncio.Event()

        async def chunks(value):
            generation_inputs.append(value)
            if len(generation_inputs) == 2:
                both_generating.set()
            await asyncio.wait_for(both_generating.wait(), timeout=5)
            yield f"甲设备压力为9 MPa。\n依据：[证据1] 来源={value['question']}.txt"

        async def entail(claim, context):
            seen.append((claim, context))
            return SimpleNamespace(supported=True)

        guard = GroundingGuardrail(SimpleNamespace(available=True, aentail=entail))
        monkeypatch.setattr("agent.guardrails.grounding_guardrail.acheck_grounding", guard.acheck)
        skill._chain = SimpleNamespace(astream=chunks)
        return await asyncio.wait_for(
            asyncio.gather(
                *(
                    skill.aexecute(
                        SkillContext(
                            messages=[HumanMessage(content=name)], shared_state={"request": name}
                        )
                    )
                    for name in values
                )
            ),
            timeout=5,
        )

    results = asyncio.run(run())
    assert len(generation_inputs) == 2 and len(seen) == 4
    for name, result in zip(values, results, strict=True):
        assert result.status is SkillStatus.SUCCESS
        assert {"question": name, "context": values[name]["context"]} in generation_inputs
        expected = GenerateSkill._grounding_contexts(values[name])
        state = result.state_updates["shared_state"]
        assert state["retrieved_contexts"] == expected
        assert state["grounding_assessment"]["judged"] == 2
        own = [(claim, ctx) for claim, ctx in seen if f"来源={name}.txt" in ctx]
        assert len(own) == 2
        assert [claim for claim, _ in own] == split_claims(result.messages[0].content)
        other = "second" if name == "first" else "first"
        assert all(f"{other}.txt" not in claim + ctx for claim, ctx in own)
