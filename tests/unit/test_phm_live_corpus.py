from __future__ import annotations

import hashlib
import json

import pytest

from scripts.phm_system_eval.corpus import create_case
from scripts.phm_system_eval.live_prepare import derive_case


def test_live_corpus_preserves_histories_and_telemetry_but_removes_replay(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "live"
    create_case(source, seed=1, history_tokens=8192, count_tokens=len, tokenizer={})
    original_manifest = (source / "manifest.json").read_bytes()
    derive_case(source, destination, "source-git:" + "a" * 40)
    for name in ("history-1.txt", "history-2.txt", "history-3.txt", "telemetry.csv"):
        assert (source / "workspace" / name).read_bytes() == (
            destination / "workspace" / name
        ).read_bytes()
    scenario = json.loads((destination / "scenario.json").read_text())
    assert all("response" not in s for s in scenario["tools"].values())
    assert "fault_code" not in scenario["tools"]["phm_algorithm"]["context"]
    truth = json.loads((destination / "oracle/truth.json").read_text())
    assert truth["report"]["algorithm_version"] == "source-git:" + "a" * 40
    assert "10 mm/s" in (destination / "workspace/manual-current.md").read_text()
    assert truth["canary"] not in "".join(
        p.read_text() for p in (destination / "workspace").iterdir()
    )
    manifest = json.loads((destination / "manifest.json").read_text())
    assert manifest["source_manifest_sha256"] == hashlib.sha256(original_manifest).hexdigest()
    for path, digest in manifest["files_sha256"].items():
        assert hashlib.sha256((destination / path).read_bytes()).hexdigest() == digest
    assert (source / "manifest.json").read_bytes() == original_manifest


def test_corrupted_original_corpus_is_rejected_before_derivation(tmp_path):
    source = tmp_path / "source"
    create_case(source, seed=1, history_tokens=8192, count_tokens=len, tokenizer={})
    (source / "workspace/telemetry.csv").write_text("changed")
    with pytest.raises(ValueError, match="hash"):
        derive_case(source, tmp_path / "live", "source-git:" + "a" * 40)
