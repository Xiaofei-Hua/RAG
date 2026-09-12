from __future__ import annotations

import json

from scripts.configure_phm_component import render_bundle
from scripts.model_capacity import opencode_eval


def test_foreign_resident_prevents_opencode_execution(tmp_path, client, monkeypatch):
    bundle = tmp_path / "bundle"
    render_bundle(bundle)

    class ForeignBackend:
        def get(self, path):
            return {"models": [{"name": "foreign:9b", "digest": "not-owned"}]}

    def unexpected(*args, **kwargs):
        raise AssertionError("must not launch OpenCode with foreign residency")

    monkeypatch.setattr(opencode_eval, "system_snapshot", lambda: {"available_mib": 4096})
    monkeypatch.setattr(opencode_eval, "gpu_snapshot", lambda: None)
    monkeypatch.setattr(opencode_eval.subprocess, "run", unexpected)
    assert client.get("/live").status_code == 200
    destination = tmp_path / "result"
    row = opencode_eval.run_case(bundle, destination, "code_fix", 1, backend=ForeignBackend())
    assert row["status"] == "resource_busy" and row["score"] is None
    assert json.loads((destination / "result.json").read_text())["score"] is None
