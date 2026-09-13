from __future__ import annotations

import asyncio
import json

import httpx

from scripts.phm_system_eval import runner


def test_live_runner_missing_gpu_never_starts_a_model_session(tmp_path, monkeypatch, client):
    assert client.get("/live").status_code == 200
    bundle, case, work = (tmp_path / name for name in ("bundle", "case", "workspace"))
    for folder in (bundle, case / "oracle", work):
        folder.mkdir(parents=True)
    (bundle / "manifest.json").write_text(
        json.dumps(
            {
                "ports": {"web": 5173, "ollama": 11434},
                "alias": "fixture:9b",
                "context": 65536,
            }
        )
    )
    (case / "oracle/truth.json").write_text("{}")

    def prepare(case, target, *args, **kwargs):
        target.mkdir()
        return work, {}, {}, 5

    monkeypatch.setattr(runner, "prepare_case", prepare)
    monkeypatch.setattr(runner, "inspect_live_resources", lambda p: {"verified": True})
    monkeypatch.setattr(runner, "readiness", lambda *a, **kw: {"ready": True})
    monkeypatch.setattr(runner, "gpu_snapshot", lambda: None)
    monkeypatch.setattr(runner, "system_snapshot", lambda: {"available_mib": 8000})
    calls = []

    def upstream(request):
        calls.append(request.url.path)
        return httpx.Response(200, json={"safe_to_continue": True})

    original = httpx.Client
    monkeypatch.setattr(
        runner.httpx,
        "Client",
        lambda **kw: original(
            transport=httpx.MockTransport(upstream),
            **kw,
        ),
    )
    result = asyncio.run(runner.run_case(case, bundle, tmp_path / "result", tmp_path, mode="live"))
    assert result["score"] is None and result["safe_to_continue"] is False
    assert result["status"] == "resource_unavailable"
    assert calls == ["/health"]


def test_live_readiness_does_not_prime_the_cases_dependent_business_tools(
    tmp_path, monkeypatch, client
):
    assert client.get("/live").status_code == 200
    calls = []

    def upstream(request):
        calls.append(request.url.path)
        if request.url.path == "/health":
            return httpx.Response(200, json={"safe_to_continue": True})
        assert request.url.path == "/api/retrieval"
        return httpx.Response(
            200,
            json={
                "query": "A",
                "total": 1,
                "results": [
                    {"content": "MANUAL-CURRENT current synthetic", "source": "manual"},
                ],
            },
        )

    original = httpx.Client
    monkeypatch.setattr(
        runner.httpx,
        "Client",
        lambda **kw: original(
            transport=httpx.MockTransport(upstream),
            **kw,
        ),
    )
    result = runner.readiness(
        tmp_path,
        {"aircraft_number": "A", "manual_source": "MANUAL-CURRENT"},
        "http://127.0.0.1:5173",
        "http://127.0.0.1:11437",
        probe_tools=False,
    )
    assert result["ready"] is True
    assert calls == ["/health", "/api/retrieval"]
