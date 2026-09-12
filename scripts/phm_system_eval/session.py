"""Measure attributed OpenCode turns without confusing queued and completed work."""

from __future__ import annotations

import asyncio
import json
import time

import anyio
import httpx

DENY_ALL = {"permission": "*", "pattern": "*", "action": "deny"}


def grade_probe(text, expected):
    parsed = None
    try:
        parsed = json.loads(text)
        strict = parsed == expected
    except (ValueError, TypeError):
        strict = False
        if text.strip().startswith("```") and text.strip().endswith("```"):
            try:
                parsed = json.loads("\n".join(text.strip().splitlines()[1:-1]))
            except ValueError:
                pass
    return {
        "strict_passed": strict,
        "fact_hits": {
            k: isinstance(parsed, dict) and parsed.get(k) == v for k, v in expected.items()
        },
    }


def provider_evidence(records, context):
    inputs = [r["input_tokens"] for r in records if type(r.get("input_tokens")) is int]
    truncated = []
    for record in records:
        actual = record.get("input_tokens")
        estimate = (record.get("role_text_tokens_estimated") or {}).get("user")
        truncated.append(
            actual + 256 < estimate if type(actual) is int and type(estimate) is int else None
        )
    return {
        "provider_requests": len(records),
        "usage_verified": bool(records) and all(r.get("usage_available") is True for r in records),
        "provider_completed": bool(records)
        and all(r.get("status") == "completed" for r in records),
        "max_actual_input_tokens": max(inputs) if inputs else None,
        "history_truncated": True
        if True in truncated
        else None
        if not truncated or None in truncated
        else False,
        "configured_context": context,
        "minimum_output_room": min(context - i for i in inputs) if inputs else None,
    }


def turn_state(messages, user_id, previous):
    current = [
        m["info"]
        for m in messages
        if m.get("info", {}).get("role") == "assistant"
        and m["info"].get("parentID") == user_id
        and m["info"].get("id") not in previous
        and not m["info"].get("summary")
    ]
    if any(m.get("error") for m in current):
        return "model_error"
    if (
        current
        and current[-1].get("time", {}).get("completed")
        and current[-1].get("finish") not in (None, "tool-calls", "tool_calls", "unknown")
    ):
        return "completed"
    return "pending"


async def run_prompt(client, session_id, directory, model, prompt, permissions, *, deadline):
    """Use one existing session; permission changes and polling share the caller's deadline."""
    started = time.monotonic()
    params = {"directory": directory}
    route = f"/session/{session_id}"
    messages, previous, user_id = [], set(), None
    dispatched, abort_verified = False, None
    status = "pending"

    def validated_messages(value):
        if not isinstance(value, list) or any(
            not isinstance(m, dict)
            or not isinstance(m.get("info"), dict)
            or not isinstance(m["info"].get("id"), str)
            or m["info"].get("role") not in ("user", "assistant")
            or not isinstance(m.get("parts"), list)
            or any(not isinstance(p, dict) for p in m["parts"])
            for m in value
        ):
            raise ValueError("invalid session message envelope")
        return value

    async def abort():
        verified = False
        with anyio.move_on_after(5, shield=True):
            try:
                response = await client.post(route + "/abort", params=params)
                response.raise_for_status()
                verified = response.json() is True
            except (httpx.HTTPError, ValueError):
                pass
        return verified

    try:
        if deadline <= time.monotonic():
            raise TimeoutError("round already expired")
        with anyio.fail_after(max(0.001, deadline - time.monotonic())):
            response = await client.get(route + "/message", params=params)
            response.raise_for_status()
            previous = {m["info"]["id"] for m in validated_messages(response.json())}
            response = await client.patch(
                route, params=params, json={"permission": [DENY_ALL, *permissions]}
            )
            response.raise_for_status()
            if deadline <= time.monotonic():
                raise TimeoutError("round expired before dispatch")
            dispatched = True
            response = await client.post(
                route + "/prompt_async",
                params=params,
                json={
                    "model": {"providerID": "phm-local", "modelID": model},
                    "parts": [{"type": "text", "text": prompt}],
                },
            )
            response.raise_for_status()
            while True:
                response = await client.get(route + "/message", params=params)
                response.raise_for_status()
                messages = validated_messages(response.json())
                if user_id is None:
                    user_id = next(
                        (
                            m["info"]["id"]
                            for m in messages
                            if m["info"].get("role") == "user"
                            and m["info"]["id"] not in previous
                            and any(p.get("text") == prompt for p in m.get("parts", []))
                        ),
                        None,
                    )
                status = turn_state(messages, user_id, previous) if user_id else "pending"
                state = await client.get("/session/status", params=params)
                state.raise_for_status()
                states = state.json()
                if not isinstance(states, dict) or not isinstance(states.get(session_id, {}), dict):
                    raise ValueError("invalid session status")
                idle = states.get(session_id, {"type": "idle"}).get("type") == "idle"
                if status != "pending" and idle:
                    break
                await asyncio.sleep(0.25)
    except TimeoutError:
        status = "timeout"
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        status = "transport_error"
    except asyncio.CancelledError:
        if dispatched:
            await abort()
        raise
    if dispatched and status in ("timeout", "transport_error"):
        abort_verified = await abort()
    current = [
        m
        for m in messages
        if m["info"].get("parentID") == user_id
        and m["info"].get("role") == "assistant"
        and not m["info"].get("summary")
    ]
    text = "\n".join(
        p.get("text", "")
        for p in (current[-1].get("parts", []) if current else [])
        if p.get("type") == "text"
    )
    return {
        "status": status,
        "user_id": user_id,
        "text": text,
        "elapsed_s": time.monotonic() - started,
        "messages": messages,
        "abort_verified": abort_verified,
    }
