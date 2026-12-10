from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage

from agent.harness.orchestrator import _build_request_shared_state
from agent.skills.base import SkillContext
from agent.skills.grade.skill import GradeSkill
from agent.skills.retrieve.skill import RetrieveSkill
from agent.skills.rewrite.skill import RewriteSkill, RewriteSkillConfig
from core.retrieval.evidence import document_to_evidence
from core.retrieval.planner import safe_default_plan

QUESTION = "根据使用指南，冬季限额是多少？"


def _round(context, *, mixed=False, content="夏季限额为六件。", meta=None, info=None):
    calls = [{"name": "rag_retrieve", "id": "r", "args": {"query": context.question}}]
    if mixed:
        calls.append({"name": "calculator", "id": "c", "args": {}})
    context.messages.append(AIMessage(content="", tool_calls=calls))
    document = Document(
        page_content=content,
        metadata={"source": "使用指南.txt", "rerank_probability": 0.9, **(meta or {})},
    )
    result = SimpleNamespace(
        documents=[document],
        diagnostics={
            "plan": safe_default_plan(4).to_metadata(),
            "state": "accept",
            "degraded": False,
            "should_generate": True,
            "filter_fingerprint": "none",
            "filter_kind": "none",
            "max_relevance": 0.9,
            "document_count": 1,
            "primary_channel_status": {},
            "retry_action": None,
            **(info or {}),
        },
    )
    skill = RetrieveSkill()
    skill._workflow = SimpleNamespace(retrieve=Mock(return_value=result))
    output = skill.execute(context)
    context.shared_state.update(output.state_updates["shared_state"])
    context.messages.extend(output.messages)


def _pair(monkeypatch, first=None, second=None, *, failed=False):
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    ctx = SkillContext(
        messages=[HumanMessage(content=QUESTION)],
        shared_state=_build_request_shared_state(question=QUESTION),
    )
    _round(ctx, **(first or {}))
    grade = GradeSkill()
    grade._grade = Mock(return_value=False)
    assert grade.execute(ctx).next_action == "rewrite"
    rewrite = RewriteSkill(RewriteSkillConfig(max_retries=0))
    rewrite._chain = Mock()
    if failed:
        rewrite._chain.invoke.side_effect = RuntimeError("unavailable")
    else:
        rewrite._chain.invoke.return_value = "查询使用指南中的限额"
    result = rewrite.execute(ctx)
    ctx.rewrite_count = result.state_updates["rewrite_count"]
    ctx.shared_state.update(result.state_updates.get("shared_state", {}))
    ctx.messages.extend(result.messages)
    _round(ctx, **(second or {}))
    return grade, ctx


@pytest.mark.anyio
async def test_stalled_grade_preserves_negative_and_unknown(monkeypatch):
    grade, ctx = _pair(monkeypatch)
    result = grade.execute(ctx)
    assert result.next_action == "generate"
    assert result.metadata["is_relevant"] is False and result.metadata["early_stop"] is True
    assert grade._grade.call_args.args[0] == QUESTION
    assert not result.state_updates and not result.messages
    grade._agrade = AsyncMock(return_value=False)
    assert (await grade.aexecute(ctx)).next_action == "generate"
    grade._agrade.return_value = None
    result = await grade.aexecute(ctx)
    assert result.next_action == "rewrite" and result.metadata["is_relevant"] is None
    assert result.metadata["degraded"]
    grade._agrade.return_value = True
    assert not (await grade.aexecute(ctx)).metadata.get("early_stop")


@pytest.mark.parametrize("side", ["first", "second"])
@pytest.mark.parametrize(
    "change",
    [
        {"mixed": True},
        {"info": {"document_count": 4}},
        {"info": {"filter_fingerprint": "another"}},
        {"info": {"filter_fingerprint": None}},
        {"info": {"plan": safe_default_plan(3).to_metadata()}},
        {"info": {"degraded": True}},
        {"info": {"max_relevance": None}},
        {"info": {"primary_channel_status": {"dense": "unavailable_or_no_match"}}},
        {"info": {"retry_action": "increase_sparse_budget"}},
        {"meta": {"rerank_probability": None, "rerank_score": 4.0, "rrf_score": 1 / 61}},
        {"meta": {"source": "unknown"}},
        {"meta": {"revision": 2, "applicability": "南区"}},
        {"meta": {"support_quote": "限额为六件"}},
        {"content": "冬季限额为三件。"},
    ],
)
def test_changed_or_incomplete_round_keeps_rewrite(monkeypatch, side, change):
    grade, ctx = _pair(monkeypatch, **{side: change})
    assert grade.execute(ctx).next_action == "rewrite"


def test_first_encoding_truncation_survives_round_trip(monkeypatch):
    prefix = "甲" * 4000
    grade, ctx = _pair(monkeypatch, {"content": prefix + "一"}, {"content": prefix + "二"})
    assert grade.execute(ctx).next_action == "rewrite"


def test_stronger_support_or_failed_rewrite_keeps_opportunity(monkeypatch):
    for options in ({"second": {"meta": {"rerank_probability": 0.95}}}, {"failed": True}):
        grade, ctx = _pair(monkeypatch, **options)
        assert grade.execute(ctx).next_action == "rewrite"
    monkeypatch.setenv("THINKING_RETRIEVAL_EARLY_STOP_ENABLED", "false")
    grade, ctx = _pair(monkeypatch)
    assert grade.execute(ctx).next_action == "rewrite"


def test_new_request_resets_progress():
    shared = _build_request_shared_state(
        {
            "thinking_rewrite_round": 1,
            "retrieval_diagnostics": {"thinking_progress": {"stalled": True}},
        }
    )
    assert shared["thinking_rewrite_round"] is None and shared["retrieval_diagnostics"] is None


@pytest.mark.parametrize("score, action", [(2.0, "generate"), (4.0, "rewrite")])
def test_published_child_changes_only_in_relevance(monkeypatch, score, action):
    def passage(logit):
        content = "夏季限额为六件。"
        meta = {
            "source": "使用指南.txt",
            "rerank_probability": None,
            "rerank_applied": True,
            "rerank_score": logit,
            "chunk_id": "summer",
        }
        child = document_to_evidence(Document(page_content=content, metadata=meta))
        return {"meta": dict(meta, expanded_from_child=True, child_evidence=child)}

    grade, ctx = _pair(monkeypatch, passage(3.0), passage(score))
    assert grade.execute(ctx).next_action == action


def test_missing_measurement_on_both_rounds_cannot_stop(monkeypatch):
    unknown = {"meta": {"rerank_probability": None, "rerank_score": 4.0, "rrf_score": 1 / 61}}
    grade, ctx = _pair(monkeypatch, unknown, unknown)
    assert grade.execute(ctx).next_action == "rewrite"
    assert ctx.shared_state["retrieval_evidence"][0]["metadata"]["rerank_probability"] is None


def test_broken_progress_comparison_returns_to_rewrite(monkeypatch):
    monkeypatch.setattr(
        "agent.skills.retrieve.progress.evidence_relevance", Mock(side_effect=ValueError)
    )
    grade, ctx = _pair(monkeypatch)
    assert grade.execute(ctx).next_action == "rewrite"
    assert ctx.shared_state["retrieval_diagnostics"]["should_generate"] is True


@pytest.mark.parametrize(
    "key", ["tool_evidence", "document_action", "relevant_memories", "conversation_history"]
)
def test_uncertain_request_context_never_shortcuts(monkeypatch, key):
    grade, ctx = _pair(monkeypatch)
    ctx.shared_state[key] = {"query": QUESTION} if key == "document_action" else ["extra"]
    ctx.rewrite_count += 1
    ctx.shared_state["thinking_rewrite_round"] = ctx.rewrite_count
    _round(ctx)
    assert grade.execute(ctx).next_action == "rewrite"
