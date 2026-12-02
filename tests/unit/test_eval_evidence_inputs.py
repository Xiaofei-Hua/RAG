"""Structured evaluation evidence supersedes legacy tool payloads."""

from types import SimpleNamespace

from langchain_core.messages import AIMessage, ToolMessage

from agent.eval.capture import _sources_to_docs
from agent.eval.runner import EvalRunner


def test_legacy_capture_source_without_a_score_is_unknown():
    assert _sources_to_docs([SimpleNamespace(content="原件")])[0]["score"] is None


def test_explicit_retrieval_evidence_does_not_parse_unrelated_legacy_tool_payload():
    result = {
        "messages": [
            ToolMessage(content=[{"type": "object", "text": {"value": 5}}], tool_call_id="tool"),
            AIMessage(content="已核对。"),
        ],
        "shared_state": {
            "retrieval_evidence": [{"content": "原件", "source": "record", "chunk_id": "record-1"}]
        },
    }
    assert EvalRunner._extract_result(result) == ("已核对。", "", 1, ["原件"], ["record-1"])


def test_composite_judge_shares_one_verdict_per_answer_claim(tmp_path, monkeypatch):
    from agent.eval.judge import JudgeVerdict, LLMJudge

    judge = LLMJudge(cache_path=str(tmp_path / "judge.db"))
    seen = []

    def verdict(claim, context):
        seen.append((claim, context))
        return JudgeVerdict("甲" in claim)

    try:
        monkeypatch.setattr(judge, "_entail", verdict)
        monkeypatch.setattr(judge, "answer_relevancy", lambda *_: None)
        monkeypatch.setattr(judge, "context_precision", lambda *_: (None, ""))
        metrics = judge.evaluate(
            "原件怎么说？", "甲的温度是十度。乙的温度是六度。", ["甲的温度是十度。"]
        )
        assert metrics.faithfulness == metrics.hallucination_score == 0.5
        assert len(seen) == len(set(seen)) == 2
    finally:
        judge.close()
