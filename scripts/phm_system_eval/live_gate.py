"""Attribute full-chain execution only to recorded tools in the owned model session."""

from __future__ import annotations

import json
import re

KINDS = {
    "phm_device": "real_java_dm_device",
    "phm_task": "real_entity_http",
    "phm_timeseries": "real_java_dm_readback",
    "phm_algorithm": "real_algorithm_execution",
}


def evaluate_live_chain(row, messages, trace, workspace, manual_source):
    missing = []
    if row.get("status") != "completed" or row.get("safe_to_continue") is not True:
        missing.append("completed_without_quarantine")
    for name in ("live_runtime_before", "live_runtime_after"):
        if row.get(name, {}).get("verified") is not True:
            missing.append(name)
    for name in (
        "model_attributed",
        "provider_completed",
        "usage_verified",
        "required_tools_completed",
    ):
        if row.get(name) is not True:
            missing.append(name)
    if row.get("oracle_canary_leaked") is not False:
        missing.append("oracle_isolation")
    if not isinstance(row.get("report_actual"), dict):
        missing.append("actual_report_file")
    verified, manual = {}, False
    for message in messages:
        for part in message.get("parts", []):
            name, state = part.get("tool"), part.get("state", {})
            if part.get("type") != "tool" or state.get("status") != "completed":
                continue
            try:
                output = json.loads(state.get("output", ""))
                if not isinstance(output, dict):
                    continue
                if name == "rag_search":
                    manual |= (
                        output.get("transport_available") is True
                        and output.get("retrieval_status") == "evidence_returned"
                        and any(
                            isinstance(r, dict) and manual_source in r.get("content", "")
                            for r in output.get("results", [])
                        )
                    )
                    continue
                if name not in KINDS:
                    continue
                identity = output.get("evidence_id", "")
                if (
                    not re.fullmatch("[0-9a-f]{32}", identity)
                    or output.get("workspace") != workspace
                    or output.get("tool") != name
                    or output.get("available") is not True
                    or output.get("status") != "evidence_returned"
                    or output.get("evidence_kind") != KINDS[name]
                ):
                    continue
                if json.loads((trace / (identity + ".json")).read_text()) == output:
                    verified[name] = output
            except (ValueError, TypeError, OSError):
                continue
    missing.extend(name for name in KINDS if name not in verified)
    if not manual:
        missing.append("current_manual_retrieval")
    series = verified.get("phm_timeseries", {}).get("proof", {})
    algorithm = verified.get("phm_algorithm", {}).get("proof", {})
    if series.get("binding_verified") is not True:
        missing.append("actual_database_binding")
    digest = series.get("input_rows_sha256")
    if (
        not isinstance(digest, str)
        or not re.fullmatch("[0-9a-f]{64}", digest)
        or algorithm.get("fresh_execution_verified") is not True
        or digest != algorithm.get("input_rows_sha256")
    ):
        missing.append("fresh_algorithm_consumed_database_rows")
    return {
        "verified": not missing,
        "missing": missing,
        "tool_evidence_ids": {name: value["evidence_id"] for name, value in verified.items()},
        "scope": "selected real PHM business chain; CSV storage is DM; IoTDB is a side service",
    }
