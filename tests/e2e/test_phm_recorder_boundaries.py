from __future__ import annotations

import asyncio
import json

import anyio
import httpx
import pytest
from fastapi.testclient import TestClient

from scripts.phm_system_eval.recorder import create_recorder

PAYLOAD = {
    "model": "fixture:9b",
    "messages": [{"role": "user", "content": "synthetic history"}],
    "stream": True,
}


def _records(directory):
    return [json.loads(path.read_text()) for path in directory.glob("*/record.json")]


@pytest.mark.parametrize("partial", [b"", b'data: {"choices":['])
def test_recorder_deadline_closes_stalled_body_and_keeps_partial_evidence(tmp_path, partial):
    closed = []

    class StalledStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            if partial:
                yield partial
            await asyncio.Event().wait()

        async def aclose(self):
            closed.append(True)

    async def upstream(request):
        return httpx.Response(
            200, stream=StalledStream(), headers={"content-type": "text/event-stream"}
        )

    output = tmp_path / "records"
    app = create_recorder(
        output,
        "http://127.0.0.1:11434",
        "fixture:9b",
        transport=httpx.MockTransport(upstream),
        timeout_s=0.05,
    )
    sent = bytearray()

    async def exercise():
        uploaded = False

        async def receive():
            nonlocal uploaded
            if not uploaded:
                uploaded = True
                return {
                    "type": "http.request",
                    "body": json.dumps(PAYLOAD).encode(),
                    "more_body": False,
                }
            await asyncio.Event().wait()

        async def send(message):
            if message["type"] == "http.response.body":
                sent.extend(message.get("body", b""))

        with anyio.fail_after(2):
            await app(_scope(), receive, send)

    asyncio.run(exercise())
    assert bytes(sent) == partial
    assert closed == [True]
    row = _records(output)[0]
    assert row["status"] == "recorder_stream_timeout"
    assert row["input_tokens"] is None and row["output_tokens"] is None
    assert row["stream_done"] is False
    assert row["elapsed_s"] < 2
    assert next(output.glob("*/response.body")).read_bytes() == partial


def test_recorder_deadline_bounds_waiting_for_upstream_headers(tmp_path):
    async def upstream(request):
        await asyncio.Event().wait()

    output = tmp_path / "records"
    app = create_recorder(
        output,
        "http://127.0.0.1:11434",
        "fixture:9b",
        transport=httpx.MockTransport(upstream),
        timeout_s=0.05,
    )
    with TestClient(app) as client:
        response = client.post("/v1/chat/completions", json=PAYLOAD)
    assert response.status_code == 502
    row = _records(output)[0]
    assert row["status"] == "upstream_connect_failed"
    assert row["input_tokens"] is None and row["output_tokens"] is None
    assert row["elapsed_s"] < 2


def _scope():
    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/v1/chat/completions",
        "raw_path": b"/v1/chat/completions",
        "query_string": b"",
        "root_path": "",
        "headers": [(b"content-type", b"application/json"), (b"x-session-id", b"ses_owned")],
        "server": ("127.0.0.1", 80),
        "client": ("127.0.0.1", 12345),
    }


def test_recorder_records_client_disconnect_during_request_upload(tmp_path):
    calls = []

    def upstream(request):
        calls.append(request)
        raise AssertionError("incomplete upload reached upstream")

    output = tmp_path / "records"
    app = create_recorder(
        output,
        "http://127.0.0.1:11434",
        "fixture:9b",
        transport=httpx.MockTransport(upstream),
    )

    async def exercise():
        events = iter(
            [
                {"type": "http.request", "body": b'{"model":', "more_body": True},
                {"type": "http.disconnect"},
            ]
        )

        async def receive():
            return next(events)

        async def send(message):
            pass

        with anyio.fail_after(2):
            await app(_scope(), receive, send)

    asyncio.run(exercise())
    assert calls == []
    rows = _records(output)
    assert len(rows) == 1
    assert rows[0]["session_id"] == "ses_owned"
    assert rows[0]["status"] == "client_cancelled"
    assert rows[0]["input_tokens"] is None and rows[0]["output_tokens"] is None


@pytest.mark.parametrize(
    ("disconnect", "expected_status"),
    [(True, "client_cancelled"), (False, "recorder_stream_timeout")],
)
def test_recorder_closes_upstream_when_client_disconnects_during_body_send(
    tmp_path, disconnect, expected_status
):
    closed = []
    partial = b'data: {"choices":[{"delta":{"content":"partial"}}]}\n\n'

    class StalledStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield partial
            await asyncio.Event().wait()

        async def aclose(self):
            closed.append(True)

    async def upstream(request):
        return httpx.Response(
            200, stream=StalledStream(), headers={"content-type": "text/event-stream"}
        )

    output = tmp_path / "records"
    app = create_recorder(
        output,
        "http://127.0.0.1:11434",
        "fixture:9b",
        transport=httpx.MockTransport(upstream),
        timeout_s=0.05,
    )

    async def exercise():
        uploaded = False
        body_send_started = asyncio.Event()

        async def receive():
            nonlocal uploaded
            if not uploaded:
                uploaded = True
                return {
                    "type": "http.request",
                    "body": json.dumps(PAYLOAD).encode(),
                    "more_body": False,
                }
            await body_send_started.wait()
            if not disconnect:
                await asyncio.Event().wait()
            return {"type": "http.disconnect"}

        async def send(message):
            if message["type"] == "http.response.body" and message.get("body"):
                body_send_started.set()
                await asyncio.Event().wait()

        with anyio.fail_after(2):
            await app(_scope(), receive, send)
        assert closed == [True]
        rows = _records(output)
        assert len(rows) == 1
        assert rows[0]["status"] == expected_status
        assert rows[0]["input_tokens"] is None and rows[0]["output_tokens"] is None
        assert next(output.glob("*/response.body")).read_bytes() == partial

    asyncio.run(exercise())
