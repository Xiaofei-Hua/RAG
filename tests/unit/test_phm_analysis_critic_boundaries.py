from __future__ import annotations

import json

from scripts.phm_system_eval.analyze import analyze_case, summarize_gradient


def _fixture(tmp_path, *, user_time=True, foreign_session=False):
    root, corpus = tmp_path / "run", tmp_path / "corpus"
    name = "seed-01-history-8192"
    case = root / "cases/canonical" / name
    case.mkdir(parents=True)
    workspace = corpus / name / "workspace"
    workspace.mkdir(parents=True)
    for index in (1, 2, 3):
        (workspace / f"history-{index}.txt").write_text(f"ORIGINAL-HISTORY-{index}")
    prompt = "Exact first probe\nORIGINAL-HISTORY-1\nReturn ticket_1 only."
    info = {"id": "u1", "role": "user"}
    if user_time:
        info["time"] = {"created": 1767225600000}
    probe = {
        "status": "completed",
        "user_id": "u1",
        "messages": [
            {"info": info, "parts": [{"type": "text", "text": prompt}]},
            {
                "info": {
                    "id": "a1",
                    "parentID": "u1",
                    "role": "assistant",
                    "finish": "stop",
                    "time": {"completed": 1767225602000},
                },
                "parts": [{"type": "text", "text": '{"ticket_1":"SYN-A"}'}],
            },
        ],
    }
    (case / "round-1-probe.json").write_text(json.dumps(probe))
    references = []
    records = [
        ("actual", "2026-01-01T00:00:01+00:00", 111, "ses_own", prompt),
        (
            "future",
            "2026-01-01T00:00:10+00:00",
            9999,
            "ses_own",
            "Summarize this older conversation:\n[User]: " + prompt,
        ),
    ]
    if foreign_session:
        records.append(("foreign", "2026-01-01T00:00:01.5+00:00", 7777, "ses_other", prompt))
    for name, timestamp, tokens, session_id, text in records:
        directory = root / "provider" / name
        directory.mkdir(parents=True)
        record = {
            "timestamp": timestamp,
            "session_id": session_id,
            "status": "completed",
            "input_tokens": tokens,
            "output_tokens": 10,
            "usage_available": True,
            "role_text_tokens_estimated": {"user": 100},
        }
        (directory / "record.json").write_text(json.dumps(record))
        (directory / "request.json").write_text(
            json.dumps(
                {
                    "messages": [{"role": "user", "content": text}],
                    "tools": [],
                }
            )
        )
        references.append(str((directory / "record.json").relative_to(root)))
    raw = {
        "session_id": "ses_own",
        "configured_context": 65536,
        "corpus": {
            "seed": 1,
            "history_tokens_target": 8192,
            "history_part_tokens": [2700, 2700, 2700],
        },
        "provider_record_paths": references,
        "rounds": [{"fact_hits": {"ticket_1": True}, "strict_passed": True}],
    }
    path = case / "result.json"
    path.write_text(json.dumps(raw))
    return root, path, corpus


def test_future_compaction_quote_is_not_an_earlier_probe_request(tmp_path):
    row = analyze_case(*_fixture(tmp_path))
    probe = row["rounds"][0]
    assert probe["matching_provider_requests"] == 1
    assert probe["probe_actual_input_tokens"] == 111


def test_other_session_record_is_not_evidence_for_the_owned_probe(tmp_path):
    row = analyze_case(*_fixture(tmp_path, foreign_session=True))
    probe = row["rounds"][0]
    assert probe["matching_provider_requests"] == 1
    assert probe["probe_actual_input_tokens"] == 111


def test_unknown_probe_start_does_not_verify_request_attribution(tmp_path):
    row = analyze_case(*_fixture(tmp_path, user_time=False))
    probe = row["rounds"][0]
    assert probe["probe_actual_input_tokens"] is None
    assert probe["original_history_parts_present"] is None
    assert probe["tools_disabled_verified"] is None


def test_missing_probe_and_unscored_facts_remain_visible_in_the_planned_denominator():
    rows = [
        {
            "seed": 1,
            "history_tokens_target": 8192,
            "score": 1,
            "report_correct": True,
            "final_probe": {"fact_hits": {"a": True, "b": False, "c": None}},
        },
        {"seed": 2, "history_tokens_target": 8192, "score": 0, "report_correct": False},
        {"seed": 3, "history_tokens_target": 8192, "score": None, "report_correct": None},
    ]
    row = summarize_gradient(rows, 3)[0]
    assert row["report_scored"] == 2 and row["report_unknown"] == 1
    assert row["final_probe_missing_cases"] == 2
    assert row["final_probe_fact_scored"] == 2
    assert row["final_probe_fact_unknown"] == 7
    assert row["final_probe_expected_facts"] == 9


def test_duplicate_seed_does_not_fill_missing_independent_fact_slots():
    first = {
        "seed": 1,
        "history_tokens_target": 8192,
        "score": 1,
        "final_probe": {"fact_hits": {"a": True, "b": True, "c": True}},
    }
    second = {**first, "seed": 2}
    row = summarize_gradient([first, dict(first), second], 3)[0]
    assert row["unique_seeds"] == 2 and row["duplicate_samples"] == 1
    assert row["missing_samples"] == 1
    assert row["final_probe_fact_scored"] == 6
    assert row["final_probe_fact_unknown"] == 3


def test_unknown_seed_does_not_fill_missing_independent_fact_slots():
    first = {
        "seed": 1,
        "history_tokens_target": 8192,
        "score": 1,
        "final_probe": {"fact_hits": {"a": True, "b": True, "c": True}},
    }
    row = summarize_gradient([first, {**first, "seed": None}], 3)[0]
    assert row["unique_seeds"] == 1 and row["unknown_seed_samples"] == 1
    assert row["missing_samples"] == 2
    assert row["final_probe_fact_scored"] == 3
    assert row["final_probe_fact_unknown"] == 6
