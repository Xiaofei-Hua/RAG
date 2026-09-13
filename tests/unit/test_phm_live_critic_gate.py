from __future__ import annotations

import hashlib
import json

import pytest

from scripts.phm_system_eval.live_gate import evaluate_live_chain


def _complete_evidence(tmp_path):
    workspace = str(tmp_path / "workspace")
    trace = tmp_path / "bridge"
    trace.mkdir()
    kinds = {
        "phm_device": "real_java_dm_device",
        "phm_task": "real_entity_http",
        "phm_timeseries": "real_java_dm_readback",
        "phm_algorithm": "real_algorithm_execution",
    }
    parts = []
    for index, (name, kind) in enumerate(kinds.items()):
        evidence = {
            "evidence_id": f"{index:032x}",
            "workspace": workspace,
            "tool": name,
            "available": True,
            "status": "evidence_returned",
            "evidence_kind": kind,
            "context": {},
            "arguments": {},
            "proof": {
                "binding_verified": True,
                "fresh_execution_verified": True,
                "input_rows_sha256": "a" * 64,
            },
        }
        raw = trace / (evidence["evidence_id"] + ".raw.json")
        raw.write_text(
            json.dumps({"tool_record": evidence, "http_evidence": [{"http_status": 200}]})
        )
        evidence["raw_evidence_sha256"] = hashlib.sha256(raw.read_bytes()).hexdigest()
        text = json.dumps(evidence)
        (trace / (evidence["evidence_id"] + ".json")).write_text(text)
        parts.append(
            {"type": "tool", "tool": name, "state": {"status": "completed", "output": text}}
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
                        "results": [{"content": "MANUAL-CURRENT synthetic current evidence"}],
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
    return row, [{"parts": parts}], trace, workspace, "MANUAL-CURRENT"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("status", "incomplete"),
        ("status", None),
        ("safe_to_continue", False),
        ("safe_to_continue", None),
    ],
)
def test_previous_valid_tool_results_cannot_hide_incomplete_or_unsafe_case(tmp_path, field, value):
    args = _complete_evidence(tmp_path)
    args[0].update({field: value, "score": None})
    assert evaluate_live_chain(*args)["verified"] is False


def test_completed_real_chain_can_have_a_wrong_model_report(tmp_path):
    args = _complete_evidence(tmp_path)
    args[0].update(score=0.0, report_correct=False)
    assert evaluate_live_chain(*args)["verified"] is True
