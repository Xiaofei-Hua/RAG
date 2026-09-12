from __future__ import annotations

import json

import pytest

from scripts.phm_system_eval.corpus import create_case

TOKENIZER = {"repo": "fixture", "revision": "fixture", "sha256": "0" * 64}


def test_long_phm_corpus_is_deterministic_bounded_and_keeps_oracle_outside_workspace(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    first = create_case(a, seed=3, history_tokens=8192, count_tokens=len, tokenizer=TOKENIZER)
    second = create_case(b, seed=3, history_tokens=8192, count_tokens=len, tokenizer=TOKENIZER)
    assert first == second
    assert 0.9 <= first["history_tokens_measured"] / 8192 <= 1
    truth = json.loads((a / "oracle/truth.json").read_text())
    public = "\n".join(p.read_text() for p in (a / "workspace").rglob("*") if p.is_file())
    assert truth["canary"] not in public
    assert not (a / "workspace/oracle").exists()
    assert first["full_system_verified"] is False
    assert (a / "workspace/telemetry.csv").is_file()
    assert len(truth["probes"]) == 3
    keys = [key for probe in truth["probes"] for key in probe]
    assert len(set(keys)) == len(keys)
    for probe in truth["probes"]:
        for value in probe.values():
            assert public.count(value) == 1
    with pytest.raises(FileExistsError):
        create_case(a, seed=3, history_tokens=8192, count_tokens=len, tokenizer=TOKENIZER)


def test_business_fixture_preserves_cross_component_identity_and_schema(tmp_path):
    path = tmp_path / "case"
    manifest = create_case(path, seed=2, history_tokens=8192, count_tokens=len, tokenizer=TOKENIZER)
    scenario = json.loads((path / "scenario.json").read_text())
    truth = json.loads((path / "oracle/truth.json").read_text())["report"]
    device = scenario["tools"]["phm_device"]["response"]["data"][0]
    series = scenario["tools"]["phm_timeseries"]["response"]["data"]
    assert device["aircraftNumber"] == truth["aircraft_number"]
    assert max(series["parameters"][0]["values"]) == truth["peak_vibration_mm_s"]
    assert len(series["timestamps"]) == len(series["parameters"][0]["values"])
    assert scenario["required_sources"] == ["local"]
    assert manifest["evidence_kind"] == "synthetic_phm_corpus"
    assert truth["manual_source"] in (path / "workspace/manual-current.md").read_text()


def test_history_pressure_changes_only_history_not_business_evidence(tmp_path):
    for budget in (8192, 16384):
        create_case(
            tmp_path / str(budget),
            seed=2,
            history_tokens=budget,
            count_tokens=len,
            tokenizer=TOKENIZER,
        )
    for name in ("scenario.json", "workspace/telemetry.csv", "oracle/truth.json"):
        assert (tmp_path / "8192" / name).read_bytes() == (tmp_path / "16384" / name).read_bytes()
