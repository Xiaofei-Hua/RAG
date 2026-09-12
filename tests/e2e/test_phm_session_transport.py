from __future__ import annotations

import asyncio
import json
import time

import httpx

from scripts.phm_system_eval.session import run_prompt


def test_prompt_waits_for_its_own_user_and_completed_assistant():
    calls, polls = [], []

    def upstream(request):
        calls.append((request.method, request.url.path))
        if request.method == "PATCH":
            body = json.loads(request.content)
            assert body["permission"][0] == {"permission": "*", "pattern": "*", "action": "deny"}
            return httpx.Response(200, json={})
        if request.url.path.endswith("prompt_async"):
            return httpx.Response(204)
        if request.url.path.endswith("/message"):
            polls.append(True)
            messages = (
                []
                if len(polls) == 1
                else [
                    {
                        "info": {"id": "u", "role": "user"},
                        "parts": [{"type": "text", "text": "prompt"}],
                    },
                    {
                        "info": {
                            "id": "a",
                            "parentID": "u",
                            "role": "assistant",
                            "finish": "stop",
                            "time": {"completed": 1},
                        },
                        "parts": [{"type": "text", "text": "{}"}],
                    },
                ]
            )
            return httpx.Response(200, json=messages)
        return httpx.Response(200, json={})

    async def exercise():
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:5173/opencode", transport=httpx.MockTransport(upstream)
        ) as client:
            return await run_prompt(
                client,
                "ses_fixture",
                "/fixture",
                "fixture:9b",
                "prompt",
                [],
                deadline=time.monotonic() + 3,
            )

    result = asyncio.run(exercise())
    assert result["status"] == "completed" and result["user_id"] == "u"
    assert result["text"] == "{}"
