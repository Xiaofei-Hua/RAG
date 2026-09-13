from __future__ import annotations

import json

import pytest

from scripts.phm_system_eval.live_gate import evaluate_live_chain


def fixture(tmp_path):
    workspace = str(tmp_path / "workspace")
    trace = tmp_path / "bridge"
    trace.mkdir()
    parts = []
    kinds = {
        "phm_device": "real_java_dm_device",
        "phm_task": "real_entity_http",
        "phm_timeseries": "real_java_dm_readback",
        "phm_algorithm": "real_algorithm_execution",
    }
    for index, (name, kind) in enumerate(kinds.items()):
        data = {
            "tool": name,
            "available": True,
            "status": "evidence_returned",
            "evidence_id": f"{index:032x}",
            "workspace": workspace,
            "evidence_kind": kind,
            "proof": {
                "binding_verified": True,
                "fresh_execution_verified": True,
                "input_rows_sha256": "a" * 64,
            },
        }
        (trace / (data["evidence_id"] + ".json")).write_text(json.dumps(data))
        parts.append(
            {
                "type": "tool",
                "tool": name,
                "state": {"status": "completed", "output": json.dumps(data)},
            }
        )
    parts.append(
        {
            "type": "tool",
            "tool": "rag_search",
            "state": {
                "status": "completed",
                "output": json.dumps(
                    {
                        "transport_available": True,
                        "retrieval_status": "evidence_returned",
                        "results": [{"content": "MANUAL-CURRENT current synthetic"}],
                    }
                ),
            },
        }
    )
    row = {
        "status": "completed",
        "safe_to_continue": True,
        "live_runtime_before": {"verified": True},
        "live_runtime_after": {"verified": True},
        "model_attributed": True,
        "provider_completed": True,
        "usage_verified": True,
        "required_tools_completed": True,
        "oracle_canary_leaked": False,
        "report_actual": {},
    }
    return row, [{"parts": parts}], trace, workspace


def test_full_chain_is_separate_from_model_business_correctness(tmp_path):
    row, messages, trace, workspace = fixture(tmp_path)
    row.update(score=0.0, report_correct=False)
    result = evaluate_live_chain(row, messages, trace, workspace, "MANUAL-CURRENT")
    assert result["verified"] is True
    assert len(result["tool_evidence_ids"]) == 4


@pytest.mark.parametrize(
    "failure",
    [
        "replay",
        "missing_trace",
        "foreign_workspace",
        "old_algorithm",
        "wrong_rows",
        "missing_binding",
        "missing_runtime",
        "oracle_leak",
        "no_report",
        "no_current_manual",
    ],
)
def test_real_component_successes_without_bound_business_chain_cannot_pass(tmp_path, failure):
    row, messages, trace, workspace = fixture(tmp_path)
    part = messages[0]["parts"][3]
    data = json.loads(part["state"]["output"])
    if failure == "replay":
        data["evidence_kind"] = "synthetic_contract_replay"
    if failure == "foreign_workspace":
        data["workspace"] = "/another/case"
    if failure == "old_algorithm":
        data["proof"]["fresh_execution_verified"] = False
    if failure == "wrong_rows":
        data["proof"]["input_rows_sha256"] = "b" * 64
    if failure == "missing_runtime":
        row["live_runtime_after"] = {"verified": False}
    if failure == "oracle_leak":
        row["oracle_canary_leaked"] = True
    if failure == "no_report":
        row["report_actual"] = None
    if failure == "no_current_manual":
        messages[0]["parts"].pop()
    if failure == "missing_binding":
        part = messages[0]["parts"][2]
        data = json.loads(part["state"]["output"])
        data["proof"]["binding_verified"] = False
    part["state"]["output"] = json.dumps(data)
    path = trace / (data["evidence_id"] + ".json")
    path.write_text(json.dumps(data))
    if failure == "missing_trace":
        path.unlink()
    assert (
        evaluate_live_chain(row, messages, trace, workspace, "MANUAL-CURRENT")["verified"] is False
    )
