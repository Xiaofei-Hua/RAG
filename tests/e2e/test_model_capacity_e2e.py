from __future__ import annotations

import json

from scripts.model_capacity.runner import run_matrix


def test_capacity_runner_records_unavailable_without_zero(tmp_path, client, monkeypatch):
    from scripts.model_capacity import runner

    class UnavailableBackend:
        def get(self, path):
            return {"models": []} if path == "/api/ps" else {"version": "fake"}

        def post(self, path, payload):
            if path == "/api/show":
                return {"details": {"quantization_level": "Q4_K_M"}}
            raise TimeoutError("synthetic timeout")

        def chat(self, payload):
            raise TimeoutError("synthetic timeout")

    monkeypatch.setattr(runner, "gpu_snapshot", lambda: None)
    destination = tmp_path / "results.jsonl"
    assert client.get("/live").status_code == 200
    run_matrix(
        UnavailableBackend(), ["fixture:4b"], [8192], destination, phases=["allocation"], seeds=[1]
    )
    rows = [json.loads(line) for line in destination.read_text().splitlines()]
    assert rows and rows[0]["status"] == "timeout"
    assert rows[0]["score"] is None
    assert rows[0]["gpu_peak_mib"] is None


def test_changed_model_digest_is_never_adopted_or_unloaded(tmp_path, client, monkeypatch):
    from scripts.model_capacity import runner

    class Backend:
        changed = False

        def get(self, path):
            if path == "/api/ps":
                return {
                    "models": [{"name": "fixture:4b", "digest": "foreign"}] if self.changed else []
                }
            if path == "/api/tags":
                return {"models": [{"name": "fixture:4b", "digest": "original"}]}
            return {"version": "fake"}

        def post(self, path, payload):
            assert path != "/api/generate", "must not unload externally replaced digest"
            return {}

        def chat(self, payload):
            self.changed = True
            return {"message": {"content": "READY"}}

    monkeypatch.setattr(runner, "gpu_snapshot", lambda: None)
    monkeypatch.setattr(runner, "system_snapshot", lambda: {"available_mib": 4096})
    destination = tmp_path / "changed.jsonl"
    assert client.get("/live").status_code == 200
    run_matrix(Backend(), ["fixture:4b"], [8192], destination, phases=["allocation"], seeds=[1])
    row = json.loads(destination.read_text())
    assert row["status"] == "contaminated" and row["score"] is None
    assert row["model_digest"] == "original"
