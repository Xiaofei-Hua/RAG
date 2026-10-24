"""Regression contracts for the approved audit evaluation repairs."""

from __future__ import annotations

import asyncio
import json
import warnings
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from agent.eval.history import compare_runs, save_run
from agent.eval.runner import EvalRunner
from agent.eval.scorer import EvalScorer
from agent.eval.types import EvalCase, EvalResult, EvalRunSummary, EvalScore


def evidence(content, source, chunk_id):
    return {
        "content": content,
        "source": source,
        "title": source,
        "score": 0.9,
        "metadata": {"chunk_id": chunk_id},
    }


def graph_result(kept):
    return {
        "messages": [
            ToolMessage(content="combined misleading tool text", tool_call_id="r"),
            AIMessage(content="answer"),
        ],
        "shared_state": {
            "retrieval_evidence": [evidence("first", "a", "id-a"), evidence("second", "b", "id-b")],
            "generation_evidence": kept,
        },
    }


def test_structured_retrieval_preserves_sources_and_chunk_identity():
    _, _, sources, contexts, ids = EvalRunner._extract_result(graph_result([]))
    assert (sources, contexts, ids) == (2, ["first", "second"], ["id-a", "id-b"])


@pytest.mark.parametrize("kept", [[], [evidence("second", "b", "id-b")]])
@pytest.mark.parametrize("asynchronous", [False, True])
def test_judge_receives_only_generation_kept_set(monkeypatch, kept, asynchronous):
    judge = Mock(available=True)
    judge.evaluate.return_value = SimpleNamespace(
        faithfulness=0.8,
        answer_relevancy=0.8,
        hallucination_score=0.2,
        context_precision=0.2,
        context_recall=0.2,
        judge_used=True,
        rationale="fixture",
    )
    runner = EvalRunner(EvalScorer(judge=judge))
    result = graph_result(kept)

    async def ainvoke(*args, **kwargs):
        return result

    monkeypatch.setattr(
        runner,
        "_get_harness",
        lambda case: SimpleNamespace(invoke=lambda *a, **k: result, ainvoke=ainvoke),
    )
    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            classify=lambda query: SimpleNamespace(intent=SimpleNamespace(value="rag_query"))
        ),
    )
    case = EvalCase(id="case", query="question", expected_context_ids=["id-a", "id-b"])
    scored = asyncio.run(runner.run_case_async(case)) if asynchronous else runner.run_case(case)
    assert scored.error is None
    assert judge.evaluate.call_args.kwargs["contexts"] == [item["content"] for item in kept]
    assert judge.evaluate.call_args.kwargs["retrieval_contexts"] == ["first", "second"]
    assert scored.retrieved_contexts == ["first", "second"]
    assert scored.score.context_precision == scored.score.context_recall == 1.0


def summary(run_id, *, failed=0, ids=None, faith=None, judge=False):
    value = EvalRunSummary(
        run_id=run_id,
        dataset="fixture",
        total_cases=2,
        passed=2 - failed,
        failed=failed,
        average_score=0.8,
        avg_faithfulness=faith,
        judge_used=judge,
    )
    value.case_ids = ["a", "b"] if ids is None else ids
    value.metric_coverage = {
        "average_score": ["a", "b"],
        "avg_faithfulness": ["a", "b"] if faith is not None else [],
    }
    value.judge_requested = judge
    return value


@pytest.mark.parametrize("change", ["failure", "case_set", "metric_missing", "coverage", "judge"])
def test_regression_gate_rejects_incomparable_or_missing_results(change):
    baseline, current = summary("base", faith=0.95), summary("current", faith=0.95)
    if change == "failure":
        current.failed, current.passed = 1, 1
    elif change == "case_set":
        current.case_ids = ["a", "c"]
    elif change == "metric_missing":
        current.avg_faithfulness = None
    elif change == "coverage":
        current.metric_coverage["avg_faithfulness"] = ["a"]
    else:
        current.judge_requested = True
    result = compare_runs(baseline, current)
    assert not result.passed
    assert result.summary


def test_same_complete_rule_only_runs_remain_comparable():
    assert compare_runs(summary("base"), summary("current")).passed


def test_legacy_baseline_without_case_identity_is_not_silently_accepted():
    assert not compare_runs(
        EvalRunSummary(average_score=0.8), EvalRunSummary(average_score=0.8)
    ).passed


def test_all_execution_errors_have_unavailable_average():
    report = EvalRunner(EvalScorer(use_judge=False))._build_report(
        [EvalResult(case_id="a", error="unavailable")]
    )
    assert report.average_score is None
    assert report.failed == 1


def test_persisted_summary_keeps_case_and_metric_coverage(tmp_data_dir):
    report = EvalRunner(EvalScorer(use_judge=False))._build_report(
        [
            EvalResult(case_id="a", score=EvalScore(overall_score=0.8, faithfulness=0.9)),
            EvalResult(case_id="b", score=EvalScore(overall_score=0.8)),
        ]
    )
    saved = save_run(report, git_commit="fixture", dataset="fixture")
    assert saved.case_ids == ["a", "b"]
    assert saved.metric_coverage["avg_faithfulness"] == ["a"]
    assert saved.judge_requested is False
    assert saved.to_dict()["case_ids"] == ["a", "b"]


@pytest.mark.parametrize("failed,gate", [(True, False), (True, True), (False, True)])
def test_eval_cli_never_hides_failure_or_missing_baseline(monkeypatch, tmp_data_dir, failed, gate):
    from scripts import run_eval

    report = EvalRunner(EvalScorer(use_judge=False))._build_report(
        [
            EvalResult(case_id="a", error="unavailable")
            if failed
            else EvalResult(case_id="a", score=EvalScore(overall_score=0.8))
        ]
    )

    async def fake_run(*args, **kwargs):
        return report

    monkeypatch.setattr(run_eval, "load_dataset", lambda path: [EvalCase(id="a")])
    monkeypatch.setattr(run_eval.EvalRunner, "run_all_async", fake_run)
    args = ["--no-judge"] + (["--fail-on-regression"] if gate else [])
    assert run_eval.main(args) != 0


@pytest.mark.parametrize("asynchronous", [False, True])
def test_partial_grounding_retains_coverage_and_none_semantics(asynchronous):
    from agent.guardrails.grounding_guardrail import GroundingGuardrail

    verdicts = iter([SimpleNamespace(supported=True), None])

    async def aentail(*args):
        return next(verdicts)

    judge = SimpleNamespace(available=True, entail=lambda *a: next(verdicts), aentail=aentail)
    guard = GroundingGuardrail(judge)
    answer = "压力为99 MPa。重量为300 kg。"
    result = (
        asyncio.run(guard.acheck(answer, [answer]))
        if asynchronous
        else guard.check(answer, [answer])
    )
    assert result.total == 2
    assert result.judged == 1 and result.unknown == 1 and result.coverage == 0.5
    assert result.faithfulness == 1.0
    assert result.degraded is True


@pytest.mark.parametrize("asynchronous", [False, True])
def test_generate_uses_effective_none_and_publishes_assessment(monkeypatch, asynchronous):
    from agent.skills.generate.skill import GenerateSkill

    partial = SimpleNamespace(
        faithfulness=1.0, total=2, supported=1, judged=1, unknown=1, coverage=0.5, degraded=True
    )
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.check_grounding", lambda *a: partial)

    async def check(*args):
        return partial

    monkeypatch.setattr("agent.guardrails.grounding_guardrail.acheck_grounding", check)
    skill = GenerateSkill()
    shared = {}
    if asynchronous:
        faith = asyncio.run(skill._agrounding_faithfulness("answer", ["context"], shared))
    else:
        faith = skill._grounding_faithfulness("answer", ["context"], shared)
    assert faith is None
    assert shared["grounding_assessment"] == {
        "raw_score": 1.0,
        "total": 2,
        "judged": 1,
        "unknown": 1,
        "coverage": 0.5,
        "degraded": True,
    }
    assert skill._compute_confidence({"relevance_scores": [0.8]}, faith)[1] is True


def test_cached_partial_grounding_sanitizes_without_rejudging_and_keeps_pii(monkeypatch):
    from agent.guardrails.manager import GuardrailManager
    from agent.guardrails.types import GuardrailAction, GuardrailConfig

    check = Mock(side_effect=AssertionError("must not rejudge"))
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.check_grounding", check)
    config = GuardrailConfig(enable_safety_check=False, enable_structure_check=False)
    result = GuardrailManager(config).check_output(
        "Pressure is 99 MPa. Contact alice@example.com.",
        contexts=["one claim"],
        grounding_assessment={
            "raw_score": 1.0,
            "total": 2,
            "judged": 1,
            "unknown": 1,
            "coverage": 0.5,
            "degraded": True,
        },
    )
    assert result.action == GuardrailAction.SANITIZE
    assert "alice@example.com" not in result.sanitized_content
    assert "尚未完成" in result.sanitized_content
    assert result.metadata["grounding"]["degraded"] is True
    check.assert_not_called()


@pytest.mark.parametrize(
    "module,klass",
    [("agent.memory.store", "MemoryStore"), ("agent.feedback.escalation", "EscalationManager")],
)
def test_default_database_path_is_resolved_at_call_time(monkeypatch, tmp_path, module, klass):
    import importlib

    mod = importlib.import_module(module)
    path = tmp_path / "redirected.db"
    monkeypatch.setattr(mod, "DEFAULT_DB_PATH", str(path))
    store = getattr(mod, klass)()
    try:
        assert store._db_path == str(path)
        assert path.exists()
    finally:
        store.close()


def test_resource_warning_filter_actually_raises():
    with pytest.raises(ResourceWarning):
        warnings.warn("audit warning policy regression", ResourceWarning, stacklevel=1)


def test_live_workflows_require_model_runner_readiness_and_baseline():
    from pathlib import Path

    import yaml

    for filename in ("eval-regression.yml", "benchmark-regression.yml"):
        workflow = yaml.safe_load((Path(".github/workflows") / filename).read_text())
        job = next(iter(workflow["jobs"].values()))
        assert "self-hosted" in job["runs-on"]
        steps = job["steps"]
        assert any("readiness" in str(step.get("name", "")).lower() for step in steps)
        assert any("baseline" in str(step.get("name", "")).lower() for step in steps)


@pytest.mark.parametrize(
    "case",
    json.loads((Path(__file__).parents[1] / "fixtures/audit_grounding_cases.json").read_text()),
    ids=lambda case: case["name"],
)
@pytest.mark.parametrize("asynchronous", [False, True])
def test_grounding_to_output_golden(case, asynchronous, monkeypatch):
    from agent.guardrails.grounding_guardrail import GroundingGuardrail
    from agent.guardrails.manager import GuardrailManager
    from agent.guardrails.types import GuardrailConfig
    from agent.skills.base import SkillResult, SkillStatus
    from agent.skills.generate.skill import GenerateSkill

    values = iter(case["verdicts"])

    def entail(*args):
        value = next(values)
        if value == "error":
            raise ConnectionError("fixture")
        return None if value is None else SimpleNamespace(supported=value)

    async def aentail(*args):
        return entail(*args)

    guard = GroundingGuardrail(SimpleNamespace(available=True, entail=entail, aentail=aentail))
    answer = case.get("answer", "压力为99 MPa。重量为300 kg。")
    result = (
        asyncio.run(guard.acheck(answer, [answer]))
        if asynchronous
        else guard.check(answer, [answer])
    )
    shared = {}
    effective = GenerateSkill._effective_grounding(result, shared)
    assessment = shared["grounding_assessment"]
    assert assessment == {
        key: case[key] for key in ("raw_score", "judged", "unknown", "coverage", "degraded")
    } | {"total": case.get("total", 2)}
    assert effective == case["effective"]
    forbidden = Mock(side_effect=AssertionError("cached assessment must not be rejudged"))
    monkeypatch.setattr("agent.guardrails.grounding_guardrail.check_grounding", forbidden)
    config = GuardrailConfig(enable_safety_check=False, enable_structure_check=False)
    output = GuardrailManager(config).check_output(
        answer, contexts=[answer], grounding_assessment=assessment
    )
    assert output.action.value == case["action"]
    assert output.metadata["grounding"] == assessment
    shared.update(grounding_faithfulness=effective, retrieved_contexts=[answer])
    delivered = SkillResult(status=SkillStatus.SUCCESS, messages=[AIMessage(content=answer)])
    GuardrailManager(config).create_after_hook()(
        "generate", SimpleNamespace(shared_state=shared), delivered
    )
    assert delivered.metadata["grounding"] == assessment
    if case["action"] == "sanitize":
        assert "尚未完成" in delivered.messages[-1].content
    elif case["action"] == "escalate":
        assert "guardrail_escalation" in delivered.metadata
    forbidden.assert_not_called()


def test_readiness_missing_model_fails_before_embedding_or_network(monkeypatch, tmp_path):
    import utils.env_utils as env
    from scripts import run_eval

    dataset = tmp_path / "dataset.yaml"
    dataset.write_text("cases: []")
    monkeypatch.setattr(
        env,
        "resolve_embedding_settings",
        lambda: SimpleNamespace(provider="local", model_path=str(tmp_path / "absent"), dimension=2),
    )
    embeddings = Mock(side_effect=AssertionError("must not initialize missing model"))
    monkeypatch.setattr("models.embedding_models.get_embeddings", embeddings)
    assert run_eval.main(["--check-readiness", "--retrieval-only", "--dataset", str(dataset)]) == 2
    embeddings.assert_not_called()


@pytest.mark.parametrize("applied", [False, True])
def test_readiness_rejects_degraded_reranker(monkeypatch, tmp_path, applied):
    from langchain_core.documents import Document

    import utils.env_utils as env
    from scripts import run_eval

    dataset = tmp_path / "dataset.yaml"
    dataset.write_text("cases: []")
    directory = tmp_path / "reranker"
    directory.mkdir()
    (directory / "config.json").write_text("{}")
    monkeypatch.setattr(
        env,
        "resolve_embedding_settings",
        lambda: SimpleNamespace(provider="api", model_path="", dimension=2),
    )
    monkeypatch.setattr(env, "RERANKER_ENABLED", True)
    monkeypatch.setattr(env, "RERANKER_MODEL_PATH", str(directory))
    monkeypatch.setattr(
        "models.embedding_models.get_embeddings",
        lambda: SimpleNamespace(embed_query=lambda query: [0.1, 0.2]),
    )
    reranker = SimpleNamespace(
        rerank=lambda *a, **k: [
            Document(
                page_content="fixture", metadata={"rerank_applied": applied, "rerank_score": 0.1}
            )
        ]
    )
    monkeypatch.setattr("core.retrieval.reranker.get_reranker", lambda: reranker)
    assert run_eval.main(["--check-readiness", "--retrieval-only", "--dataset", str(dataset)]) == (
        0 if applied else 2
    )


@pytest.mark.parametrize("legacy", [False, True])
def test_explicit_successful_baseline_initialization_and_comparison(
    monkeypatch, tmp_data_dir, tmp_path, legacy
):
    from scripts import run_eval

    report = EvalRunner(EvalScorer(use_judge=False))._build_report(
        [EvalResult(case_id="a", score=EvalScore(overall_score=0.8))]
    )

    async def fake_run(*args, **kwargs):
        return report

    monkeypatch.setattr(run_eval, "load_dataset", lambda path: [EvalCase(id="a")])
    monkeypatch.setattr(run_eval.EvalRunner, "run_all_async", fake_run)
    baseline = tmp_path / "baseline.json"
    assert (
        run_eval.main(["--no-judge", "--initialize-baseline", "--export-summary", str(baseline)])
        == 0
    )
    if legacy:
        saved = json.loads(baseline.read_text())
        saved.pop("metric_semantics_version")
        baseline.write_text(json.dumps(saved))
    assert run_eval.main(
        [
            "--no-judge",
            "--fail-on-regression",
            "--baseline-file",
            str(baseline),
            "--export-summary",
            str(tmp_path / "current.json"),
        ]
    ) == (1 if legacy else 0)


def test_export_cannot_overwrite_baseline_before_comparison(monkeypatch, tmp_data_dir, tmp_path):
    from scripts import run_eval

    def report(score):
        return EvalRunner(EvalScorer(use_judge=False))._build_report(
            [EvalResult(case_id="a", score=EvalScore(overall_score=score))]
        )

    reports = iter([report(0.9), report(0.7)])

    async def fake_run(*args, **kwargs):
        return next(reports)

    monkeypatch.setattr(run_eval, "load_dataset", lambda path: [EvalCase(id="a")])
    monkeypatch.setattr(run_eval.EvalRunner, "run_all_async", fake_run)
    path = tmp_path / "summary.json"
    assert (
        run_eval.main(["--no-judge", "--initialize-baseline", "--export-summary", str(path)]) == 0
    )
    saved = path.read_text()
    assert (
        run_eval.main(
            [
                "--no-judge",
                "--fail-on-regression",
                "--baseline-file",
                str(path),
                "--export-summary",
                str(path),
            ]
        )
        == 2
    )
    assert path.read_text() == saved
