from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from scripts.model_capacity import backend


@pytest.mark.parametrize("mode", ["half_line", "bad_json", "http_error"])
def test_raw_body_survives_partial_timeout_and_errors(tmp_path, monkeypatch, mode):
    body = (
        b'{"message":{"content":"partial"}}\n{"incomplete":'
        if mode == "half_line"
        else b"RAW_SENTINEL:not-json"
    )

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield body
            if mode == "half_line":
                await asyncio.Event().wait()

    async def handler(request):
        return httpx.Response(500 if mode == "http_error" else 200, stream=Stream())

    original = httpx.AsyncClient
    monkeypatch.setattr(
        backend.httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(handler), **kw),
    )
    monkeypatch.setattr(backend, "gpu_snapshot", lambda: None)
    engine = backend.OllamaBackend("http://127.0.0.1:9", 0.05)
    trace = tmp_path / "stream.ndjson"
    try:
        with pytest.raises((TimeoutError, ValueError, httpx.HTTPStatusError)):
            engine.chat({"model": "fixture"}, trace_path=trace)
        assert trace.read_bytes() == body
        samples = json.loads(trace.with_suffix(".samples.json").read_text())
        assert samples["samples"] and samples["complete"] is False
        assert None in samples["samples"]
        with pytest.raises(FileExistsError):
            engine.chat({"model": "fixture"}, trace_path=trace)
        assert trace.read_bytes() == body
    finally:
        engine.close()
