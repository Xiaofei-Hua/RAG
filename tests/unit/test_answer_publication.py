"""Regression contracts for checked answers at the publication boundary."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage

from agent.guardrails.manager import GuardrailBlockError, GuardrailManager
from agent.guardrails.types import GuardrailConfig
from agent.skills.base import SkillContext, SkillResult, SkillStatus

CASES = json.loads((Path(__file__).parents[1] / "fixtures/answer_publication.json").read_text())
RAW = "联系 user@example.com，压力为99 MPa。"


def manager():
    return GuardrailManager(
        GuardrailConfig(enable_safety_check=False, enable_structure_check=False)
    )


def assessment(case):
    return {
        key: case[key]
        for key in ("raw_score", "total", "judged", "unknown", "coverage", "degraded")
    }


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["name"])
def test_publication_golden_preserves_grounding(case, monkeypatch):
    forbidden = Mock(side_effect=AssertionError("must reuse assessment"))
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.check_grounding", forbidden)
    context = SkillContext(shared_state={"grounding_assessment": assessment(case)})
    result = SkillResult(messages=[AIMessage(content="压力为99 MPa。")])
    manager().create_after_hook()("generate", context, result)
    receipt = result.state_updates["shared_state"]["answer_validation"]
    assert receipt["action"] == case["action"]
    assert receipt["grounding"] == assessment(case)
    assert receipt["degraded"] is case["degraded"]
    assert case["notice"] in result.messages[-1].content
    forbidden.assert_not_called()


def test_output_failure_cannot_publish_draft_or_exception(monkeypatch):
    guard = manager()
    monkeypatch.setattr(guard, "check_output", Mock(side_effect=ValueError(RAW)))
    result = SkillResult(messages=[AIMessage(content=RAW)])
    guard.create_after_hook()("generate", SkillContext(), result)
    assert "user@example.com" not in str(result)
    assert result.state_updates["shared_state"]["answer_validation"]["degraded"] is True


def test_empty_failed_generation_stays_empty():
    result = SkillResult(status=SkillStatus.FAILURE, messages=[AIMessage(content="")])
    manager().create_after_hook()("generate", SkillContext(), result)
    assert result.messages[-1].content == ""
    assert not result.state_updates


@pytest.mark.parametrize("store_fails", [False, True])
def test_escalation_is_visible_and_preserves_message_fields(monkeypatch, store_fails):
    from agent.feedback.lifecycle import create_escalation_hook
    from agent.feedback.types import EscalationLevel

    store = Mock(side_effect=OSError("unavailable") if store_fails else None)
    monkeypatch.setattr(
        "agent.feedback.lifecycle.get_escalation_manager",
        lambda: SimpleNamespace(
            assess_confidence=lambda meta: EscalationLevel.CRITICAL
            if meta["hallucination_flag"]
            else EscalationLevel.NONE,
            create_escalation=store,
        ),
    )
    context = SkillContext(
        session_id="request-a", shared_state={"grounding_assessment": assessment(CASES[-1])}
    )
    original = AIMessage(
        content=RAW, id="answer-id", additional_kwargs={"confidence": 0.4, "refused": False}
    )
    result = SkillResult(messages=[original])
    manager().create_after_hook()("generate", context, result)
    create_escalation_hook()("generate", context, result)
    assert "人工复核" in result.messages[-1].content
    assert "user@example.com" not in str(result)
    assert result.messages[-1].id == "answer-id"
    assert result.messages[-1].additional_kwargs == original.additional_kwargs
    store.assert_called_once()
    assert store.call_args.kwargs["session_id"] == "request-a"


def test_source_mismatch_does_not_leak_citation_in_logs_or_metadata(monkeypatch):
    logs = []
    monkeypatch.setattr(
        "agent.guardrails.output_guardrails.log.warning", lambda *args: logs.append(str(args))
    )
    monkeypatch.setattr(
        "agent.guardrails.output_guardrails.log.info", lambda *args: logs.append(str(args))
    )
    result = SkillResult(messages=[AIMessage(content="依据来源：《user@example.com》")])
    manager().create_after_hook()(
        "generate", SkillContext(shared_state={"sources": ["manual"]}), result
    )
    assert "user@example.com" not in str(logs)
    assert "user@example.com" not in str(result)


def test_explicit_policy_block_propagates_but_optional_hook_failure_does_not():
    from agent.harness.lifecycle import LifecycleManager

    lifecycle = LifecycleManager()
    lifecycle.on_before_skill(Mock(side_effect=RuntimeError("optional")), name="optional")
    lifecycle.on_before_skill(Mock(side_effect=GuardrailBlockError("policy")), name="block")
    with pytest.raises(GuardrailBlockError):
        lifecycle.fire_before_skill("agent", SkillContext())


def test_generate_emits_progress_without_unchecked_tokens(monkeypatch):
    from agent.skills.generate.skill import GenerateSkill
    from core.retrieval.evidence import documents_to_evidence

    emitted = []

    async def chunks(_values):
        yield "联系 user@"
        yield "example.com。"

    skill = GenerateSkill()
    skill._chain = SimpleNamespace(astream=chunks)
    monkeypatch.setattr(skill, "_agrounding_faithfulness", AsyncMock(return_value=1.0))
    monkeypatch.setattr("langgraph.config.get_stream_writer", lambda: emitted.append)
    context = SkillContext(
        messages=[HumanMessage(content="查询资料")],
        shared_state={
            "retrieval_evidence": documents_to_evidence(
                [Document(page_content="资料", metadata={"grade_score": 0.9})]
            )
        },
    )
    result = asyncio.run(skill.aexecute(context))
    assert result.status == SkillStatus.SUCCESS
    assert emitted and all(event["type"] == "status" for event in emitted)
    assert "user@example.com" not in str(emitted)


@pytest.mark.parametrize("mode", ["sync", "async", "stream"])
@pytest.mark.parametrize("constructor_fails", [False, True])
def test_fast_checks_locally_without_judge(monkeypatch, mode, constructor_fails):
    import core.fast_mode as fast

    docs = [
        Document(page_content="压力限制为99 MPa。", metadata={"source": "manual", "score": 0.9})
    ]
    monkeypatch.setattr(fast, "_retrieve_sync", lambda *_args: (docs, None))
    monkeypatch.setattr(fast, "_retrieve_async", AsyncMock(return_value=(docs, None)))
    forbidden = Mock(side_effect=AssertionError("fast must not invoke judge"))
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.check_grounding", forbidden)
    monkeypatch.setattr("models.llm_models.get_llm", lambda: object())

    async def chunks(_values):
        for text in ("联系 user@", "example.com，压力为99 MPa。"):
            yield AIMessage(content=text)

    chain = SimpleNamespace(
        invoke=Mock(return_value=RAW), ainvoke=AsyncMock(return_value=RAW), astream=chunks
    )
    monkeypatch.setattr(fast, "_get_chain", lambda _llm: chain)

    class Prompt:
        def __or__(self, _llm):
            return chain

    monkeypatch.setattr(fast, "_stream_prompt", Prompt())
    if constructor_fails:
        monkeypatch.setattr(
            "agent.guardrails.manager.InputGuardrail.__init__",
            Mock(side_effect=ValueError("private initialization")),
        )
    if mode == "stream":

        async def collect():
            return [event async for event in fast.fast_generate_stream("查询资料")]

        events = asyncio.run(collect())
        answer = "".join(event.get("content", "") for event in events if event["type"] == "token")
        assert events[-1]["full_response"] == answer
        receipt = events[-1]["answer_validation"]
    else:
        result = (
            fast.fast_generate("查询资料")
            if mode == "sync"
            else asyncio.run(fast.fast_generate_async("查询资料"))
        )
        answer, receipt = result.answer, result.answer_validation
    assert "user@example.com" not in answer
    if constructor_fails:
        assert "未能完成必要检查" in answer
        assert receipt["grounding"] is None
    else:
        assert "尚未完成" in answer
        assert receipt["grounding"]["raw_score"] is None
        assert receipt["grounding"]["coverage"] is None
    assert receipt["degraded"] is True
    forbidden.assert_not_called()


@pytest.mark.parametrize("mode", ["sync", "async"])
@pytest.mark.parametrize("construction_times_out", [False, True])
def test_fast_generation_clock_and_chain_budget(monkeypatch, mode, construction_times_out):
    import core.fast_mode as fast

    elapsed_ms = 0
    docs = [Document(page_content="依据", metadata={"source": "manual"})]
    monkeypatch.setattr(fast, "time", SimpleNamespace(perf_counter=lambda: elapsed_ms / 1000))
    monkeypatch.setattr(fast, "_retrieve_sync", lambda *_: (docs, None))
    monkeypatch.setattr(fast, "_retrieve_async", AsyncMock(return_value=(docs, None)))
    monkeypatch.setattr("models.llm_models.get_llm", lambda: object())

    def generate(_values):
        nonlocal elapsed_ms
        elapsed_ms += 11
        return "<think>草稿</think>正文"

    def build_chain(_llm):
        nonlocal elapsed_ms
        elapsed_ms += 7
        if construction_times_out:
            raise fast.work.BudgetExceeded("deadline")
        return SimpleNamespace(invoke=generate, ainvoke=AsyncMock(side_effect=generate))

    def finalize(answer, _docs):
        nonlocal elapsed_ms
        elapsed_ms += 3
        return SimpleNamespace(sanitized_content=answer, metadata={"answer_validation": {}})

    monkeypatch.setattr(fast, "_get_chain", build_chain)
    monkeypatch.setattr(fast, "_finalize_answer", finalize)
    if mode == "sync" and construction_times_out:
        with pytest.raises(fast.work.BudgetExceeded):
            fast.fast_generate("查询")
        return
    if mode == "sync":
        result = fast.fast_generate("查询")
        expected_ms = 14
    else:
        result = asyncio.run(fast.fast_generate_async("查询"))
        expected_ms = 10 if construction_times_out else 21
    assert result.answer == (fast.work.SAFE_BUDGET_MESSAGE if construction_times_out else "正文")
    assert result.generation_time_ms == pytest.approx(expected_ms)
    assert [source["source"] for source in result.sources] == ["manual"]
