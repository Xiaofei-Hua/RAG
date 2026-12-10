from __future__ import annotations

import asyncio
import csv
import json

import httpx

from scripts.phm_system_eval.corpus import create_case
from scripts.phm_system_eval.live_prepare import seed_case


def test_seed_logs_streamed_multipart_then_verifies_actual_ids_and_database_rows(tmp_path):
    case = tmp_path / "case"
    create_case(case, seed=1, history_tokens=8192, count_tokens=len, tokenizer={})
    with (case / "workspace/telemetry.csv").open() as file:
        rows = [[int(r["timestamp_ms"]), float(r["vibration_mm_s"])] for r in csv.DictReader(file)]
    calls = []
    sortie = {
        "sortieId": 73,
        "aircraftNumber": "PHM-SYN-0001",
        "sortieNumber": "FLIGHT-0001-20260912",
    }

    class Transport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            body = b"".join([chunk async for chunk in request.stream])
            path = request.url.path
            calls.append(path)
            if path.endswith("/config-items"):
                raw = {"itemId": 42}
            elif path.endswith("/sorties") and request.method == "GET":
                raw = [sortie]
            elif path.endswith("/sorties/73"):
                raw = sortie
            elif path.endswith("/mappings"):
                raw = [
                    {
                        "mappingId": 12,
                        "itemId": 42,
                        "sortieId": 73,
                        "aircraftNumber": sortie["aircraftNumber"],
                        "csvTableName": "synthetic_1",
                    }
                ]
            elif path.endswith("/upload"):
                assert b'name="parentItemId"\r\n\r\n42' in body
                assert b'name="sortieId"\r\n\r\n73' in body
                assert (case / "workspace/telemetry.csv").read_bytes() in body
                raw = {"successCount": 256, "failureCount": 0}
            elif path.endswith("/query-timeseries"):
                raw = {
                    "code": 200,
                    "data": {
                        "timestamps": [r[0] for r in rows],
                        "parameters": [
                            {"name": "VIBRATION_MM_S", "values": [str(r[1]) for r in rows]}
                        ],
                    },
                }
            else:
                raw = {"success": True}
            return httpx.Response(200, json=raw)

    async def call():
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:5173", transport=Transport()
        ) as client:
            return await seed_case(client, case, tmp_path / "output")

    result = asyncio.run(call())
    assert result["binding"]["sortie_id"] == 73 and result["binding"]["item_id"] == 42
    records = json.loads((tmp_path / "output/requests.json").read_text())
    assert records[-1]["path"] == "/api/csv/upload" and len(records[-1]["request_sha256"]) == 64
    assert calls[-3:] == [
        "/api/aircraft/sorties/73",
        "/api/aircraft/mappings",
        "/api/csv/query-timeseries",
    ]


def test_rag_seeding_uses_unique_names_for_new_protocol_content(tmp_path, monkeypatch):
    import hashlib

    from scripts.phm_system_eval.runner import seed_documents

    folder = tmp_path / "seed-01-history-8192/workspace"
    folder.mkdir(parents=True)
    for name in ("manual-current.md", "manual-superseded.md"):
        (folder / name).write_text("new live protocol " + name)
    original = httpx.AsyncClient
    uploads = []

    def upstream(request):
        if request.method == "GET":
            return httpx.Response(
                200, json={"documents": [{"file_hash": "old", "id": "old", "status": "indexed"}]}
            )
        body = request.content
        for name in ("manual-current.md", "manual-superseded.md"):
            content = (folder / name).read_bytes()
            if content in body:
                digest = hashlib.sha256(content).hexdigest()[:12]
                if f'filename="phm-synthetic-1-{digest}-{name}"'.encode() in body:
                    uploads.append(name)
                    return httpx.Response(200, json={"id": name, "status": "indexed"})
        return httpx.Response(409, json={"detail": "same name exists with different content"})

    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kw: original(**kw, transport=httpx.MockTransport(upstream))
    )
    asyncio.run(seed_documents(tmp_path, "http://127.0.0.1:5173", tmp_path / "seed.json", [1]))
    assert len(uploads) == 2
