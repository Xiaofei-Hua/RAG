"""Study gates must reject missing observations and rank/decision regressions."""

import copy
import subprocess
import sys

import pytest


def test_quality_metrics_use_rank_and_expected_coverage():
    from scripts.run_reranker_study import quality_metrics

    assert quality_metrics(["b", "a", "c"], ["a", "d"], 2) == pytest.approx(
        {
            "recall": 0.5,
            "mrr": 0.5,
            "ndcg": 0.38685280723454163,
        }
    )


@pytest.mark.parametrize("mutation", ["none", "missing", "rank", "decision", "score", "cold"])
def test_promotion_gate_requires_complete_equal_outputs_and_cold_budget(mutation):
    from scripts.run_reranker_study import summarize

    rows = [
        {
            "case": "one",
            "phase": phase,
            "ids": ["a", "b"],
            "scores": [8.0, -8.0],
            "documents": ["fingerprint-a", "fingerprint-b"],
            "state": "accept",
            "elapsed_ms": 10.0,
            "predicted_pairs": 2,
            "quality": {"recall": 1.0, "mrr": 1.0, "ndcg": 1.0},
        }
        for phase in ["cold", "warm", "overlap"]
    ]
    control = {"round": 0, "capacity": 0, "rows": rows}
    reuse = copy.deepcopy(control)
    reuse["capacity"] = 2048
    for row in reuse["rows"][1:]:
        row["predicted_pairs"] = 0
        row["elapsed_ms"] = 1.0
    if mutation == "missing":
        reuse["rows"].pop()
    elif mutation == "rank":
        reuse["rows"][0]["ids"].reverse()
    elif mutation == "decision":
        reuse["rows"][0]["state"] = "weak"
    elif mutation == "score":
        reuse["rows"][0]["scores"][0] += 0.001
    elif mutation == "cold":
        reuse["rows"][0]["elapsed_ms"] = 11.0
    assert summarize([control, reuse])["promotion_gate_passed"] is (mutation == "none")


def test_cpu_study_profile_imports_under_native_sparse_deployment(monkeypatch):
    from scripts.run_reranker_study import study_environment

    monkeypatch.setenv("MILVUS_SPARSE_INDEX", "true")
    env = study_environment(2)
    subprocess.run(
        [
            sys.executable,
            "-c",
            "from utils.env_utils import MILVUS_SPARSE_INDEX; assert MILVUS_SPARSE_INDEX is False",
        ],
        env=env,
        check=True,
        timeout=10,
        capture_output=True,
    )
