import asyncio
import json
from pathlib import Path

from langchain_core.messages import AIMessage

from agent.eval.dataset import _case_from_dict, load_dataset
from agent.eval.runner import EvalRunner
from agent.eval.scorer import EvalScorer
from agent.eval.types import EvalCase, EvalResult


def test_content_golden_rejects_reversal_and_shifted_citation(tmp_data_dir):
    from agent.eval.history import load_history, save_run
    from scripts.replay_eval import ReplayEvaluator

    fixture = json.loads(
        (Path(__file__).parents[1] / "fixtures/rule_answer_calibration.json").read_text()
    )
    case = _case_from_dict({"id": "counter", **fixture})
    scorer = EvalScorer(use_judge=False)
    kept = [
        {"content": "柜台二十点关闭。", "source": "柜台手册"},
        {"content": "寄件截止十八点。", "source": "寄件手册"},
    ]
    runner = EvalRunner(scorer)
    for answer, expected in fixture["answers"]:
        result = runner._score_result(
            case,
            {
                "_fast_mode": True,
                "messages": [AIMessage(content=answer)],
                "shared_state": {
                    "retrieval_evidence": list(reversed(kept)),
                    "generation_evidence": kept,
                },
            },
            0,
        )
        assert result.score.overall_score == expected, answer
    record = {**fixture, "id": "replayed", "answer": fixture["answers"][0][0], "contexts": kept}
    replay = ReplayEvaluator(scorer)
    assert replay.score_record(record).score.overall_score is None
    report = asyncio.run(
        replay.score_all_async([record, {**record, "id": "known", "generation_evidence": kept}])
    )
    assert (report.passed, report.failed, report.unevaluated, report.average_score) == (
        1,
        0,
        1,
        1.0,
    )
    save_run(report, git_commit="fixture")
    saved = load_history()[-1]
    assert saved.unevaluated == 1 and saved.metric_coverage["average_score"] == ["known"]


def test_all_golden_empty_and_unrelated_answers_never_pass():
    scorer, cases = EvalScorer(use_judge=False), load_dataset()
    runner = EvalRunner(scorer)
    for answer in ("", "irrelevant cactus"):
        report = runner._build_report(
            [
                EvalResult(
                    case_id=case.id,
                    score=scorer.score(
                        case, answer, case.expected_intent, case.expected_min_sources
                    ),
                )
                for case in cases
            ]
        )
        assert report.passed == 0
        assert report.avg_intent_accuracy == report.source_count_pass_rate == 1.0
        if not answer:
            assert report.failed == len(cases)
            assert EvalRunner(scorer, pass_threshold=0)._build_report(report.results).passed == 0
        else:
            assert report.failed >= 15
            assert report.failed + report.unevaluated == len(cases)
    scored = scorer.score(EvalCase(expected_sections=["步骤"]), "步骤", "rag_query", 8)
    assert scored.overall_score is None
    assert scored.intent_accuracy and scored.source_count_ok and scored.keyword_coverage is None


def test_annotated_references_pass_without_a_model():
    scorer = EvalScorer(use_judge=False)
    cases = [case for case in load_dataset() if case.reference_answer and case.answer_assertions]
    assert len(cases) >= 12
    for case in cases:
        assert (
            scorer.score(case, case.reference_answer, "wrong-route", 0).overall_score == 1.0
        ), case.id


def test_public_footer_alone_is_an_empty_answer():
    from agent.guardrails.manager import REVIEW_NOTICE
    from core.prompts.domain_profile import get_active_profile

    for notice in (REVIEW_NOTICE, "> 提示：声明尚未完成依据核验，请核对原始资料。"):
        body = get_active_profile().safety_disclaimer + "\n\n" + notice
        assert (
            EvalScorer(use_judge=False).score(EvalCase(), body, "rag_query", 1).overall_score == 0
        )
