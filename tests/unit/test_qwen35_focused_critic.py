from __future__ import annotations

import json

import httpx
import pytest

from scripts.model_capacity import backend
from scripts.model_capacity.focused_eval import verify_samples


@pytest.mark.parametrize(
    "body",
    [
        b"null\n",
        b'{"message":[],"done":true}\n',
        b'{"message":{"tool_calls":[null]},"done":true}\n',
        b'{"message":{"tool_calls":[{"function":null}]},"done":true}\n',
    ],
)
def test_unknown_stream_shape_retains_raw_and_raises_a_controlled_error(
    tmp_path, monkeypatch, body
):
    async def handler(request):
        return httpx.Response(200, content=body)

    original = httpx.AsyncClient
    monkeypatch.setattr(
        backend.httpx,
        "AsyncClient",
        lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs),
    )
    monkeypatch.setattr(backend, "gpu_snapshot", lambda: None)
    engine = backend.OllamaBackend("http://127.0.0.1:9", 0.5)
    trace = tmp_path / "stream.ndjson"
    try:
        with pytest.raises(ValueError):
            engine.chat({"model": "fixture"}, trace_path=trace)
        assert trace.read_bytes() == body
        assert json.loads(trace.with_suffix(".samples.json").read_text())["complete"] is False
    finally:
        engine.close()


def test_known_gpu_samples_do_not_hide_an_unavailable_sample(tmp_path):
    path = tmp_path / "stream.samples.json"
    known = {"total_mib": 16384, "used_mib": 13000}
    path.write_text(json.dumps({"samples": [known, None, known], "complete": True}))
    with pytest.raises(ValueError):
        verify_samples(path)
