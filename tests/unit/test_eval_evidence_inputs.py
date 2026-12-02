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


def test_known_empty_retrieval_preserves_zero_recall_and_unknown_precision():
    from agent.eval.scorer import EvalScorer
    from agent.eval.types import EvalCase

    result = EvalScorer(use_judge=False).score(
        EvalCase(id="missing", expected_context_ids=["target"]),
        "",
        "rag_query",
        0,
        retrieved_context_ids=[],
    )
    assert result.context_recall == 0.0
    assert result.context_precision is None
    unobserved = EvalScorer(use_judge=False).score(
        EvalCase(id="unobserved", expected_context_ids=["target"]), "", "rag_query", 0
    )
    assert unobserved.context_recall is None and unobserved.context_precision is None


def test_bounded_async_evaluation_allows_graph_io_while_scoring(monkeypatch):
    import asyncio
    import threading
    from types import SimpleNamespace

    from agent.eval.runner import EvalRunner
    from agent.eval.types import EvalCase, EvalResult

    async def exercise():
        loop = asyncio.get_running_loop()
        evaluating = asyncio.Event()
        second_graph = threading.Event()
        cases = [EvalCase(id=key, query=key) for key in ("first", "second")]

        async def graph(query, **kwargs):
            if query == "second":
                await evaluating.wait()
                second_graph.set()
            return {"_fast_mode": True}

        def score(case, result, start):
            if case.id == "first":
                loop.call_soon_threadsafe(evaluating.set)
                assert second_graph.wait(1.0), "scoring blocked graph I/O"
            return EvalResult(case_id=case.id)

        runner = EvalRunner()
        monkeypatch.setattr(runner, "_get_harness", lambda case: SimpleNamespace(ainvoke=graph))
        monkeypatch.setattr(runner, "_score_result", score)
        report = await asyncio.wait_for(runner.run_all_async(cases, concurrency=2), timeout=5)
        assert [result.case_id for result in report.results] == ["first", "second"]
        assert [result.error for result in report.results] == [None, None]

    asyncio.run(exercise())
