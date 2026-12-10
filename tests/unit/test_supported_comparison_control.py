"""Reuse supported comparisons without losing deep-mode checks."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage

from agent.skills.base import SkillContext
from agent.skills.generate.skill import GenerateSkill
from agent.skills.grade.skill import GradeSkill
from core.retrieval.evidence import documents_to_evidence

CASES = json.loads(
    (Path(__file__).parents[1] / "fixtures/comparison_supported_selection.json").read_text()
)


def context_for(index):
    case = CASES[index]
    documents = [
        Document(page_content=item["content"], metadata=item["metadata"])
        for item in case["documents"]
        if item["metadata"]["source"] in case["expected_sources"]
    ]
    return SkillContext(
        messages=[HumanMessage(content=case["question"])],
        shared_state={
            "retrieval_evidence": documents_to_evidence(documents),
            "retrieval_diagnostics": {
                "state": "accept",
                "should_generate": True,
                "degraded": False,
            },
            "max_rerank_prob": 0.9,
            "intent_confidence": 0.9,
        },
    )


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
def test_explicit_missing_measurement_is_relevant_without_model(monkeypatch, asynchronous, enabled):
    monkeypatch.setenv("GRADE_SUPPORTED_COMPARISON_ENABLED", str(enabled).lower())
    skill = GradeSkill()
    skill._grade = Mock(return_value=False)
    skill._agrade = AsyncMock(return_value=False)
    context = context_for(10)
    result = asyncio.run(skill.aexecute(context)) if asynchronous else skill.execute(context)
    assert result.next_action == ("generate" if enabled else "rewrite")
    assert skill._grade.call_count + skill._agrade.call_count == (0 if enabled else 1)
    assert result.state_updates == {}
    if enabled:
        assert result.metadata["comparison_supported"] is True
        assert "is_relevant" not in result.metadata


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("boundary", ["extra", "unknown", "degraded", "no_receipt", "error"])
def test_uncertain_comparison_keeps_original_unknown_grade(monkeypatch, asynchronous, boundary):
    import core.retrieval.comparison_selection as selection

    monkeypatch.setenv("GRADE_SUPPORTED_COMPARISON_ENABLED", "true")
    context = context_for(10)
    if boundary == "extra":
        context.messages[0].content += " Also compare purchase prices."
    elif boundary == "unknown":
        context.shared_state["retrieval_evidence"][0]["score"] = None
        context.shared_state["retrieval_evidence"][0]["metadata"].clear()
    elif boundary == "degraded":
        context.shared_state["retrieval_diagnostics"]["degraded"] = True
    elif boundary == "no_receipt":
        context.shared_state["retrieval_diagnostics"] = None
    else:
        monkeypatch.setattr(selection, "comparison_witness", Mock(side_effect=ValueError("bad")))
    skill = GradeSkill()
    skill._grade = Mock(return_value=None)
    skill._agrade = AsyncMock(return_value=None)
    result = asyncio.run(skill.aexecute(context)) if asynchronous else skill.execute(context)
    assert result.next_action == "rewrite"
    assert result.metadata["is_relevant"] is None
    assert result.metadata["degraded"] is True
    assert skill._grade.call_count + skill._agrade.call_count == 1


@pytest.mark.parametrize("state", ["weak", "conflict", "empty"])
def test_terminal_retrieval_is_not_reopened(monkeypatch, state):
    monkeypatch.setenv("GRADE_SUPPORTED_COMPARISON_ENABLED", "true")
    context = context_for(10)
    context.shared_state["retrieval_diagnostics"].update(state=state, should_generate=False)
    skill = GradeSkill()
    skill._grade = Mock(side_effect=AssertionError("terminal must not grade"))
    result = skill.execute(context)
    assert result.metadata == {"retrieval_terminal": True}
    assert context.shared_state["retrieval_diagnostics"]["should_generate"] is False


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize(
    "index,relation,value", [(1, " < ", "0.225"), (5, " > ", "0.48"), (11, " = ", "1350")]
)
def test_deep_exact_plan_avoids_omission_and_arithmetic_errors_but_still_checks(
    monkeypatch, asynchronous, enabled, index, relation, value
):
    monkeypatch.setenv("DEEP_COMPARISON_PLAN_ENABLED", str(enabled).lower())
    monkeypatch.setenv("DEEP_EVIDENCE_LED_GENERATION_ENABLED", "true")
    monkeypatch.setattr("langgraph.config.get_stream_writer", lambda: lambda _event: None)
    skill = GenerateSkill(llm=SimpleNamespace(openai_api_base="http://127.0.0.1:11434/v1"))
    calls = []

    async def chunks(_values):
        calls.append(True)
        yield "wrong model arithmetic: 2700; no recorded relation"

    skill._chain = SimpleNamespace(astream=chunks)
    skill._invoke_with_reasoning = Mock(return_value=("wrong model arithmetic: 2700", ""))
    skill._grounding_faithfulness = Mock(return_value=None)
    skill._agrounding_faithfulness = AsyncMock(return_value=None)
    context = context_for(index)
    result = asyncio.run(skill.aexecute(context)) if asynchronous else skill.execute(context)
    body = result.messages[0].content
    assert len(calls) + skill._invoke_with_reasoning.call_count == (0 if enabled else 1)
    assert skill._grounding_faithfulness.call_count + skill._agrounding_faithfulness.call_count == 1
    assert result.metadata["grounding_faithfulness"] is None
    assert result.metadata["confidence_degraded"] is True
    if enabled:
        assert relation in body and value in body and "2700" not in body
        assert "[证据1]" in body and "[证据2]" in body
        assert len(result.state_updates["shared_state"]["generation_evidence"]) == 2


@pytest.mark.parametrize(
    "boundary", ["history", "tools", "truncated", "degraded", "removed", "custom", "error"]
)
def test_deep_plan_preserves_full_generation_outside_its_scope(monkeypatch, boundary):
    import agent.skills.generate.skill as generation
    import core.retrieval.comparison_plan as plans
    from core.prompts.domain_profile import DomainProfile

    monkeypatch.setenv("DEEP_COMPARISON_PLAN_ENABLED", "true")
    monkeypatch.setenv("DEEP_EVIDENCE_LED_GENERATION_ENABLED", "true")
    skill = GenerateSkill(llm=SimpleNamespace(openai_api_base="http://127.0.0.1:11434/v1"))
    context = context_for(11)
    question = context.messages[0].content
    prepared = skill._prepare_retrieval_evidence(context, question)
    if boundary == "history":
        context.shared_state["conversation_history"] = [HumanMessage(content="另外比较功率")]
    elif boundary == "tools":
        context.shared_state["tool_evidence"] = [{"content": "other operation"}]
    elif boundary in {"truncated", "degraded"}:
        prepared[boundary] = True
    elif boundary == "removed":
        prepared["evidence"] = prepared["evidence"][:1]
    elif boundary == "custom":
        profile = DomainProfile.general()
        profile.prompts["generate_human"] += "\n请增加说明。"
        monkeypatch.setattr(generation, "get_active_profile", lambda: profile)
    else:
        monkeypatch.setattr(plans, "build_comparison_plan", Mock(side_effect=ValueError("bad")))
    assert skill._comparison_answer(context, question, prepared) is None


def test_sync_plan_uses_actual_sdk_endpoint(monkeypatch):
    monkeypatch.setenv("DEEP_COMPARISON_PLAN_ENABLED", "true")
    monkeypatch.setenv("DEEP_EVIDENCE_LED_GENERATION_ENABLED", "true")
    monkeypatch.setattr("utils.env_utils.OPENAI_BASE_URL", "https://remote.invalid/v1")
    skill = GenerateSkill(llm=SimpleNamespace(openai_api_base="http://127.0.0.1:11434/v1"))
    skill._invoke_with_reasoning = Mock(return_value=("ordinary remote generation", ""))
    skill._grounding_faithfulness = Mock(return_value=None)
    result = skill.execute(context_for(11))
    skill._invoke_with_reasoning.assert_called_once()
    assert result.messages[0].content == "ordinary remote generation"


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "host, model, direct",
    [
        ("https://different.invalid/v1", "qwen3.5:9b", True),
        ("http://127.0.0.1:11434/v1", "another-model", False),
    ],
)
def test_personal_plan_and_prompt_share_client_identity(
    monkeypatch, asynchronous, host, model, direct
):
    from dataclasses import replace

    from langchain_openai import ChatOpenAI

    from utils import env_utils

    monkeypatch.setattr(env_utils, "OPENAI_BASE_URL", host)
    monkeypatch.setattr(env_utils, "LLM_MODEL", "qwen3.5:9b")
    monkeypatch.setattr(
        env_utils,
        "_EMBEDDING_SETTINGS",
        replace(env_utils._EMBEDDING_SETTINGS, provider="local", is_bge_m3=True),
    )
    monkeypatch.setenv("DOMAIN_PROFILE", "general")
    monkeypatch.delenv("RAG_ARCHITECTURE", raising=False)
    monkeypatch.delenv("DEEP_COMPARISON_PLAN_ENABLED", raising=False)
    monkeypatch.setenv("DEEP_EVIDENCE_LED_GENERATION_ENABLED", "true")
    monkeypatch.setattr("langgraph.config.get_stream_writer", lambda: lambda _event: None)
    llm = ChatOpenAI(base_url="http://127.0.0.1:11434/v1", model=model, api_key="test")
    skill = GenerateSkill(llm=llm)
    calls = []

    async def chunks(_values):
        calls.append(True)
        yield "ordinary generation"

    skill._chain = SimpleNamespace(astream=chunks)
    skill._invoke_with_reasoning = Mock(return_value=("ordinary generation", ""))
    skill._grounding_faithfulness = Mock(return_value=None)
    skill._agrounding_faithfulness = AsyncMock(return_value=None)
    result = (
        asyncio.run(skill.aexecute(context_for(11)))
        if asynchronous
        else skill.execute(context_for(11))
    )
    assert (len(calls) + skill._invoke_with_reasoning.call_count == 0) is direct
    assert ("1350" in result.messages[0].content) is direct
