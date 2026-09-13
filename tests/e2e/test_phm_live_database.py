from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from scripts.phm_system_eval.live_contracts import fetch_bound_series, rows_digest

ROWS = [[100, 0.25], [200, 11.35], [300, 1.0]]
BINDING = {
    "aircraft": "SYN-1",
    "flight": "FLIGHT-1",
    "sortie_id": 7,
    "item_id": 9,
    "table": "csv_synthetic_1",
}
MAPPING = {
    "mappingId": 3,
    "sortieId": 7,
    "aircraftNumber": "SYN-1",
    "itemId": 9,
    "csvTableName": "synthetic_1",
}


def run(upstream, expected_hash=None):
    async def call():
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:5173", transport=httpx.MockTransport(upstream)
        ) as client:
            return await fetch_bound_series(
                client,
                BINDING,
                start=100,
                end=300,
                count=3,
                expected_sha256=expected_hash or rows_digest(ROWS),
            )

    return asyncio.run(call())


def response_for(request, mappings):
    if request.url.path.endswith("/sorties/7"):
        return httpx.Response(
            200, json={"sortieId": 7, "aircraftNumber": "SYN-1", "sortieNumber": "FLIGHT-1"}
        )
    if request.url.path.endswith("/mappings"):
        assert request.url.params["sortieId"] == "7"
        return httpx.Response(200, json=mappings)
    assert request.method == "POST" and request.url.path == "/api/csv/query-timeseries"
    assert json.loads(request.content)["tableName"] == BINDING["table"]
    return httpx.Response(
        200,
        json={
            "code": 200,
            "data": {
                "timestamps": [100, 200, 300],
                "parameters": [{"name": "VIBRATION_MM_S", "values": ["0.25", "11.35", "1"]}],
            },
        },
    )


def test_series_proof_requires_real_http_binding_and_readback():
    calls = []

    def upstream(request):
        calls.append(request)
        return response_for(request, [MAPPING])

    result = run(upstream)
    assert result["rows"] == ROWS
    assert result["input_rows_sha256"] == rows_digest(ROWS)
    assert result["binding_verified"] is True
    assert len(result["http_evidence"]) == len(calls) == 3
    assert (
        result["http_evidence"][-1]["raw_response"]["data"]["parameters"][0]["values"][0] == "0.25"
    )


@pytest.mark.parametrize(
    "mappings",
    [
        [],
        [MAPPING, MAPPING],
        [{**MAPPING, "sortieId": 8}],
        [{**MAPPING, "itemId": 10}],
        [{**MAPPING, "aircraftNumber": "SYN-2"}],
    ],
)
def test_same_uploaded_data_cannot_hide_absent_or_wrong_mapping(mappings):
    calls = []

    def upstream(request):
        calls.append(request)
        return response_for(request, mappings)

    with pytest.raises(ValueError, match="binding"):
        run(upstream)
    assert all(request.method == "GET" for request in calls)


def test_changed_database_values_cannot_pass_the_original_input_hash():
    with pytest.raises(ValueError, match="hash"):
        run(lambda request: response_for(request, [MAPPING]), expected_hash="0" * 64)
