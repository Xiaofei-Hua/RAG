from __future__ import annotations

import asyncio

import httpx
import pytest

from scripts.model_capacity import backend


def test_stream_deadline_cancels_a_stalled_body_and_retains_partial_metrics(monkeypatch):
    closed = []

    class StalledStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'{"message":{"content":"partial"}}\n'
            await asyncio.Event().wait()

        async def aclose(self):
            closed.append(True)

    async def handler(request):
        return httpx.Response(200, stream=StalledStream())

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        backend.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    monkeypatch.setattr(backend, "gpu_snapshot", lambda: None)
    engine = backend.OllamaBackend("http://127.0.0.1:9", 0.05)
    try:
        with pytest.raises(TimeoutError) as caught:
            engine.chat({"model": "fixture:4b", "_timeout_s": 10})
        assert closed
        assert caught.value.metrics["ttft_s"] is not None
        assert caught.value.metrics["elapsed_s"] < 2
        assert caught.value.metrics["gpu_peak_mib"] is None
    finally:
        engine.close()
