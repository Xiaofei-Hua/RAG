from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from scripts.phm_system_eval.live_contracts import fresh_inference, rows_digest

RESULT = [{"loss": 0.25, "outputs": [[0.8], [0.0], [1.0]], "ids": [0, 1, 2]}]
ROWS = [[100, 0.25], [200, 11.35], [300, 1.0]]


def run(upstream, guard):
    async def call():
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:5173", transport=httpx.MockTransport(upstream)
        ) as client:
            return await fresh_inference(client, "syn-analysis-0001", ROWS, guard)

    return asyncio.run(call())


def test_direct_infer_consumes_current_rows_and_uses_post_result():
    calls = []

    def upstream(request):
        calls.append(request)
        if request.method == "POST":
            body = json.loads(request.content)
            assert request.url.path == "/instance/syn-analysis-0001/infer"
            assert "highlevel" not in request.url.path
            assert body["detach"] is False
            assert body["dataset"]["data_cols"] == ["vibration_mm_s"]
            assert body["dataset"]["content"].splitlines()[1:] == [
                "100,0.25",
                "200,11.35",
                "300,1.0",
            ]
            assert body["args"] == {
                "batch_size": 3,
                "device": "cpu",
                "shuffle": False,
                "progress": False,
                "mode": "eval",
            }
            return httpx.Response(200, json=RESULT)
        return httpx.Response(200, json={"state": "LOADED", "result": RESULT})

    guard = {}
    result = run(upstream, guard)
    assert result["input_rows_sha256"] == rows_digest(ROWS)
    assert result["result"] == RESULT and result["fresh_execution_verified"] is True
    assert result["execution_id"]
    assert guard["quarantined"] is False
    assert sum(r.method == "POST" for r in calls) == 1


@pytest.mark.parametrize("failure", [422, 500, "timeout"])
def test_old_complete_state_cannot_rescue_failed_new_infer(failure):
    calls = []

    def upstream(request):
        calls.append(request)
        if request.method == "POST":
            if failure == "timeout":
                raise httpx.ReadTimeout("controlled timeout", request=request)
            return httpx.Response(failure, json={"detail": "new infer rejected"})
        return httpx.Response(200, json={"state": "LOADED", "result": RESULT})

    guard = {}
    with pytest.raises(httpx.HTTPError):
        run(upstream, guard)
    assert guard["quarantined"] is True
    assert calls[-1].method == "POST"
    count = len(calls)
    with pytest.raises(ValueError, match="quarantined"):
        run(upstream, guard)
    assert len(calls) == count


def test_incomplete_post_result_is_quarantined_even_when_state_is_complete():
    def upstream(request):
        if request.method == "POST":
            return httpx.Response(200, json=[{**RESULT[0], "ids": [0, 1]}])
        return httpx.Response(200, json={"state": "LOADED", "result": RESULT})

    guard = {}
    with pytest.raises(ValueError):
        run(upstream, guard)
    assert guard["quarantined"] is True
