"""In-process API evidence for the evaluation remediation contracts."""

from agent.eval.history import save_run
from agent.eval.runner import EvalRunner
from agent.eval.scorer import EvalScorer
from agent.eval.types import EvalResult, EvalScore


def test_admin_history_exposes_missing_scores_and_case_coverage(client):
    runner = EvalRunner(EvalScorer(use_judge=False))
    failed = save_run(
        runner._build_report([EvalResult(case_id="failed", error="fixture")]),
        dataset="fixture",
        git_commit="fixture",
    )
    valid = save_run(
        runner._build_report([EvalResult(case_id="good", score=EvalScore(overall_score=0.8))]),
        dataset="fixture",
        git_commit="fixture",
    )
    response = client.get("/api/admin/eval/runs")
    assert response.status_code == 200
    runs = {item["run_id"]: item for item in response.json()["runs"]}
    assert runs[failed.run_id]["average_score"] is None
    assert runs[failed.run_id]["failed"] == 1
    assert runs[failed.run_id]["metric_coverage"]["average_score"] == []
    assert runs[valid.run_id]["case_ids"] == ["good"]
    assert runs[valid.run_id]["judge_requested"] is False


def test_escalation_api_uses_redirected_default_database(client, tmp_data_dir):
    from pathlib import Path

    from agent.feedback.escalation import get_escalation_manager

    response = client.get("/api/feedback/escalations/pending")
    assert response.status_code == 200
    manager = get_escalation_manager()
    assert Path(manager._db_path).is_relative_to(Path(tmp_data_dir))
