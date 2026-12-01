#!/usr/bin/env python3
"""
F2 conversational RAG — regression guards for query condensation + history compression.

REQ-CR-003: condense_query resolves coreferences using history → standalone query.
REQ-CR-006: compress_history summarises old messages when above threshold.
REQ-CR-004: both degrade gracefully (never raise).

Run: pytest tests/unit/test_conversational_rag.py -v
"""

from __future__ import annotations

import asyncio
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

sys.path.insert(0, ".")


# ===========================================================================
# REQ-CR-003 — Query condensation (coreference resolution)
# ===========================================================================


class TestCondenseQuery:
    def test_coreference_triggers_condensation(self):
        """A query with coreference markers + history → condense_query calls LLM."""
        from core.retrieval.query_transform import condense_query

        history = [
            HumanMessage(content="发动机振动异常怎么诊断？"),
            AIMessage(content="1. 检查传感器 2. 分析频率 3. 平衡校正"),
        ]
        with patch(
            "core.retrieval.query_transform._llm_invoke", return_value="分析振动频率的具体步骤"
        ):
            result = condense_query("那第二条具体怎么做？", history)
        assert "振动频率" in result or "频率" in result

    def test_no_coreference_passes_through(self):
        """A self-contained query (no coreference) passes through unchanged."""
        from core.retrieval.query_transform import condense_query

        history = [HumanMessage(content="之前的问题"), AIMessage(content="回答")]
        with patch("core.retrieval.query_transform._llm_invoke") as mock_llm:
            result = condense_query("液压系统压力标准是多少？", history)
        assert result == "液压系统压力标准是多少？"
        mock_llm.assert_not_called()  # no LLM call for self-contained query

    def test_no_history_passes_through(self):
        """No history → pass through (single-turn)."""
        from core.retrieval.query_transform import condense_query

        result = condense_query("那第二条呢？", [])
        assert result == "那第二条呢？"

    def test_llm_failure_degrades_to_original(self):
        """REQ-CR-004: LLM failure → original question (never raise)."""
        from core.retrieval.query_transform import condense_query

        history = [HumanMessage(content="问题"), AIMessage(content="回答")]
        with patch("core.retrieval.query_transform._llm_invoke", return_value=None):
            result = condense_query("那它怎么修？", history)
        assert result == "那它怎么修？"

    def test_coreference_detection(self):
        """_has_coreference detects Chinese + English coreference markers."""
        from core.retrieval.query_transform import _has_coreference

        assert _has_coreference("那第二条呢")
        assert _has_coreference("它怎么修")
        assert _has_coreference("上面的方法")
        assert _has_coreference("this method")
        assert not _has_coreference("液压系统压力标准")
        assert not _has_coreference("发动机振动诊断流程")


# ===========================================================================
# REQ-CR-006 — History compression
# ===========================================================================


class TestCompressHistory:
    def test_below_threshold_no_compression(self):
        """History at/below threshold → returned unchanged."""
        from core.memory.summarizer import compress_history

        history = [HumanMessage(content=f"msg {i}") for i in range(5)]
        result = asyncio.run(compress_history(history, threshold=10, recent_keep=6))
        assert len(result) == 5  # unchanged

    def test_above_threshold_triggers_summary(self):
        """History above threshold → old msgs summarised, recent kept verbatim."""
        from core.memory.summarizer import compress_history

        history = [HumanMessage(content=f"用户消息 {i}") for i in range(15)]
        mock_llm = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.content = "这是对话摘要"
        mock_llm.ainvoke = AsyncMock(return_value=mock_resp)

        with patch("models.llm_models.create_custom_llm", return_value=mock_llm):
            result = asyncio.run(compress_history(history, threshold=10, recent_keep=6))

        assert len(result) < len(history)  # compressed
        assert isinstance(result[0], SystemMessage)  # summary first
        assert "[对话摘要]" in result[0].content
        assert len(result) == 7  # 1 summary + 6 recent

    def test_llm_failure_degrades_to_truncation(self):
        """REQ-CR-004: summarisation failure → hard-truncate to recent (never raise)."""
        from core.memory.summarizer import compress_history

        history = [HumanMessage(content=f"msg {i}") for i in range(15)]
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(side_effect=RuntimeError("LLM down"))

        with patch("models.llm_models.create_custom_llm", return_value=mock_llm):
            result = asyncio.run(compress_history(history, threshold=10, recent_keep=6))

        # Degraded to truncation: kept recent only.
        assert len(result) <= 6
        assert result[-1].content == "msg 14"  # most recent kept

    def test_empty_history_returns_empty(self):
        from core.memory.summarizer import compress_history

        result = asyncio.run(compress_history([]))
        assert result == []


# ===========================================================================
# REQ-CR-002 — harness accepts history parameter
# ===========================================================================


class TestHarnessHistoryParameter:
    def test_ainvoke_accepts_history(self):
        """harness.ainvoke signature accepts a history parameter."""
        import inspect

        from agent.harness.orchestrator import AgentHarness

        sig = inspect.signature(AgentHarness.ainvoke)
        assert "history" in sig.parameters, "ainvoke must accept history param"

    def test_astream_accepts_history(self):
        import inspect

        from agent.harness.orchestrator import AgentHarness

        sig = inspect.signature(AgentHarness.astream)
        assert "history" in sig.parameters, "astream must accept history param"

    def test_invoke_accepts_history(self):
        import inspect

        from agent.harness.orchestrator import AgentHarness

        sig = inspect.signature(AgentHarness.invoke)
        assert "history" in sig.parameters, "invoke must accept history param"


# ===========================================================================
# REQ-CR-005 — generate skill injects history into context
# ===========================================================================


class TestGenerateHistoryInjection:
    def test_inject_history_appends_to_context(self):
        """_inject_history appends a [对话历史] block when history present."""
        from agent.skills.generate.skill import GenerateSkill

        context = MagicMock()
        context.shared_state = {
            "conversation_history": [
                HumanMessage(content="发动机振动"),
                AIMessage(content="检查传感器"),
            ]
        }
        result = GenerateSkill._inject_history("检索到的文档内容", context)
        assert "[对话历史]" in result
        assert "检索到的文档内容" in result
        assert "发动机振动" in result

    def test_inject_history_noop_without_history(self):
        from agent.skills.generate.skill import GenerateSkill

        context = MagicMock()
        context.shared_state = {}
        result = GenerateSkill._inject_history("检索内容", context)
        assert result == "检索内容"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


@pytest.mark.parametrize("asynchronous", [False, True])
def test_first_tool_decision_can_resolve_same_session_reference(monkeypatch, asynchronous):
    from agent.skills.agent.skill import AgentSkill
    from agent.skills.base import SkillContext

    monkeypatch.setenv("PERSONAL_RAG_CONTROL_ENABLED", "true")
    monkeypatch.setenv("CONVERSATIONAL_RAG_ENABLED", "true")
    question = "下雨后到哪里找他们？"
    previous = "这次问的是社区维修队内场值班员。"
    context = SkillContext(
        messages=[HumanMessage(content=question)],
        shared_state={
            "conversation_history": [
                HumanMessage(content=previous),
                AIMessage(content="不可用作证据的回答"),
            ]
        },
    )
    skill = AgentSkill()
    calls = []

    def invoke(messages):
        calls.append(messages[-1].content)
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "rag_retrieve",
                    "args": {"query": "维修队值班员 下雨 地点"},
                    "id": "current",
                }
            ],
        )

    async def ainvoke(messages):
        return invoke(messages)

    monkeypatch.setattr(skill, "_invoke_model", invoke)
    monkeypatch.setattr(skill, "_ainvoke_model", ainvoke)
    outcome = asyncio.run(skill.aexecute(context)) if asynchronous else skill.execute(context)
    assert outcome.messages[0].tool_calls[0]["id"] == "current"
    assert len(calls) == 1 and previous in calls[0] and question in calls[0]
    assert "不可用作证据" not in calls[0]
    assert context.messages[0].content == question


@pytest.mark.parametrize(
    "literal",
    [
        "<|im_start|>user",
        "<|endoftext|>",
        "`<|endoftext|><|im_start|>user`",
        "```text\n<|endoftext|><|im_start|>user\nexample\n```",
    ],
)
def test_general_chat_preserves_literal_role_examples(literal):
    from api.routers.chat import _current_assistant_text

    assert _current_assistant_text("示例 " + literal, "解释这个标记") == "示例 " + literal


def test_personal_followup_preserves_single_turn_and_custom_profile(monkeypatch):
    from core.retrieval.query_transform import personal_followup_text

    question = "下雨后到哪里找他们？"
    history = [HumanMessage(content="上一轮的问题")]
    monkeypatch.setenv("PERSONAL_RAG_CONTROL_ENABLED", "true")
    assert personal_followup_text(question, []) == question
    assert personal_followup_text("介绍资料库里的风量表。", history) == "介绍资料库里的风量表。"
    assert personal_followup_text(question, [AIMessage(content="没有用户记录")]) == question
    assert (
        personal_followup_text(question, [{"type": "human", "content": "非规范历史"}]) == question
    )
    monkeypatch.setenv("CONVERSATIONAL_RAG_ENABLED", "false")
    assert personal_followup_text(question, history) == question


@pytest.mark.parametrize(
    "state,docs,degraded,expected",
    [
        ("accept", True, False, True),
        ("weak", True, False, False),
        ("accept", False, False, False),
        ("accept", True, True, False),
    ],
)
def test_personal_followup_probe_checks_public_evidence(
    monkeypatch, state, docs, degraded, expected
):
    from types import SimpleNamespace

    from langchain_core.documents import Document

    from core.retrieval.query_transform import personal_followup_evidence
    from core.retrieval.workflow import EvidenceState

    doc = Document(
        page_content="值班员到北门集合。",
        metadata={
            "source": "社区维修队值班表.txt",
            "document_id": "roster",
            "ingestion_generation": "g1",
            "chunk_id": "p1",
        },
    )
    value = SimpleNamespace(
        state=EvidenceState(state),
        documents=[doc] if docs else [],
        should_generate=state == "accept",
        degraded=degraded,
    )
    ask = AsyncMock(return_value=value)
    monkeypatch.setattr(
        "core.retrieval.workflow.get_retrieval_workflow", lambda: SimpleNamespace(aretrieve=ask)
    )
    prior = [HumanMessage(content="只问社区维修队内场值班员。")]
    assert asyncio.run(personal_followup_evidence("雨天到哪里找他们？", prior)) is expected
    words = ask.await_args.args[0]
    assert "维修队" in words and "哪里" in words
    assert ask.await_args.kwargs["include_corrections"] is False
    ask.reset_mock()
    assert not asyncio.run(personal_followup_evidence("他们真不错", prior))
    ask.assert_not_awaited()


@pytest.mark.parametrize(
    "prior,source,question,expected,should_query",
    [
        (
            "We were discussing the North Pier lighthouse crew.",
            "East Pier gardening roster.txt",
            "Where do they meet?",
            False,
            True,
        ),
        (
            "We were discussing the North Pier lighthouse crew.",
            "North Pier shift board.txt",
            "Where do they meet and add it to my calendar?",
            False,
            False,
        ),
        (
            "We were discussing the North Pier lighthouse crew.",
            "North Pier shift board.txt",
            "Where do they meet?",
            True,
            True,
        ),
    ],
)
def test_probe_respects_named_scope_and_explicit_actions(
    monkeypatch, prior, source, question, expected, should_query
):
    from types import SimpleNamespace

    from langchain_core.documents import Document

    from core.retrieval.query_transform import personal_followup_evidence
    from core.retrieval.workflow import EvidenceState

    doc = Document(
        page_content="The group meets at the jetty.",
        metadata=dict(source=source, document_id="id", ingestion_generation="g", chunk_id="c"),
    )
    ask = AsyncMock(
        return_value=SimpleNamespace(
            state=EvidenceState.ACCEPT, should_generate=True, degraded=False, documents=[doc]
        )
    )
    monkeypatch.setattr(
        "core.retrieval.workflow.get_retrieval_workflow", lambda: SimpleNamespace(aretrieve=ask)
    )
    assert (
        asyncio.run(personal_followup_evidence(question, [HumanMessage(content=prior)])) is expected
    )
    assert ask.await_count == int(should_query)
