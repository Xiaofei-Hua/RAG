from __future__ import annotations

import asyncio
import time

import anyio
import httpx
import pytest

from scripts.phm_system_eval.session import run_prompt


async def _run(upstream, deadline):
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:5173/opencode", transport=httpx.MockTransport(upstream)
    ) as client:
        return await run_prompt(
            client,
            "ses_owned",
            "/synthetic-owned",
            "fixture:9b",
            "probe",
            [],
            deadline=deadline,
        )


def test_external_cancellation_aborts_only_the_owned_session():
    aborts = []

    async def exercise():
        polling = asyncio.Event()
        message_calls = 0

        async def upstream(request):
            nonlocal message_calls
            if request.url.path.endswith("/abort"):
                aborts.append((request.url.path, request.url.params.get("directory")))
                return httpx.Response(200, json=True)
            if request.url.path.endswith("/message"):
                message_calls += 1
                if message_calls == 1:
                    return httpx.Response(200, json=[])
                polling.set()
                await asyncio.Event().wait()
            return httpx.Response(204 if request.method == "POST" else 200, json={})

        with anyio.fail_after(2):
            task = asyncio.create_task(_run(upstream, time.monotonic() + 10))
            await polling.wait()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

    asyncio.run(exercise())
    assert aborts == [("/opencode/session/ses_owned/abort", "/synthetic-owned")]


def test_queued_204_and_idle_do_not_reuse_an_old_answer():
    aborts = []
    old = [
        {"info": {"id": "old-u", "role": "user"}, "parts": [{"type": "text", "text": "probe"}]},
        {
            "info": {
                "id": "old-a",
                "role": "assistant",
                "parentID": "old-u",
                "finish": "stop",
                "time": {"completed": 1},
            },
            "parts": [{"type": "text", "text": "old-answer"}],
        },
    ]

    def upstream(request):
        if request.url.path.endswith("/abort"):
            aborts.append(request.url.path)
        if request.url.path.endswith("/message"):
            return httpx.Response(200, json=old)
        return httpx.Response(204 if request.url.path.endswith("prompt_async") else 200, json={})

    result = asyncio.run(_run(upstream, time.monotonic() + 0.05))
    assert result["status"] == "timeout"
    assert result["text"] != "old-answer"
    assert aborts == ["/opencode/session/ses_owned/abort"]


def test_malformed_poll_response_returns_unknown_transport_result():
    message_calls = 0
    aborts = []

    def upstream(request):
        nonlocal message_calls
        if request.url.path.endswith("/abort"):
            aborts.append(request.url.path)
        if request.url.path.endswith("/message"):
            message_calls += 1
            return httpx.Response(200, json=[] if message_calls == 1 else [{}])
        return httpx.Response(204 if request.url.path.endswith("prompt_async") else 200, json={})

    result = asyncio.run(_run(upstream, time.monotonic() + 0.1))
    assert result["status"] == "transport_error"
    assert result["text"] == ""
    assert aborts == ["/opencode/session/ses_owned/abort"]


def test_expired_round_never_dispatches_a_new_prompt():
    dispatched = []

    def upstream(request):
        if request.url.path.endswith("prompt_async"):
            dispatched.append(request.url.path)
        if request.url.path.endswith("/message"):
            return httpx.Response(200, json=[])
        return httpx.Response(200, json={})

    result = asyncio.run(_run(upstream, time.monotonic() - 1))
    assert result["status"] == "timeout"
    assert dispatched == []


@pytest.mark.parametrize(
    ("status_code", "acknowledged", "expected"),
    [(503, True, False), (200, False, False), (200, True, True)],
)
def test_abort_requires_a_successful_true_acknowledgement(status_code, acknowledged, expected):
    def upstream(request):
        if request.url.path.endswith("/abort"):
            return httpx.Response(status_code, json=acknowledged)
        if request.url.path.endswith("/message"):
            return httpx.Response(200, json=[])
        return httpx.Response(200, json={})

    result = asyncio.run(_run(upstream, time.monotonic() + 0.05))
    assert result["status"] == "timeout"
    assert result["abort_verified"] is expected
