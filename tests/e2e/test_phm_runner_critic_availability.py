from __future__ import annotations

import asyncio
import json
import sys

import httpx
import pytest

from scripts.phm_system_eval import runner


def test_failed_case_preparation_is_archived_as_unavailable(tmp_path, monkeypatch):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "manifest.json").write_text(
        json.dumps(
            {
                "ports": {"web": 5173},
                "alias": "fixture:9b",
                "context": 65536,
            }
        )
    )
    destination = tmp_path / "case-result"

    def unavailable(case, target, root, web):
        target.mkdir()
        raise httpx.ConnectError("synthetic entity unavailable")

    monkeypatch.setattr(runner, "prepare_case", unavailable)
    row = asyncio.run(runner.run_case(tmp_path / "corpus", bundle, destination, tmp_path))
    saved = json.loads((destination / "result.json").read_text())
    assert row == saved
    assert row["status"] == "infrastructure_unavailable"
    assert row["score"] is None
    assert row["full_system_verified"] is False


def test_matrix_stops_when_an_owned_session_abort_is_unconfirmed(tmp_path, monkeypatch):
    calls = []

    async def unsafe_case(case, bundle, destination, root):
        calls.append(case)
        return {"status": "incomplete", "score": None, "safe_to_continue": False}

    monkeypatch.setattr(runner, "run_case", unsafe_case)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "runner",
            "--corpus",
            str(tmp_path),
            "--bundle",
            str(tmp_path),
            "--run-root",
            str(tmp_path / "runs"),
            "--seeds",
            "1",
            "2",
        ],
    )
    with pytest.raises(RuntimeError, match="abort was not confirmed; matrix stopped"):
        runner.main()
    assert len(calls) == 1
