"""Replay captured public inputs through Ollama's native timing API."""

from __future__ import annotations

import argparse
import copy
import json
import time
from pathlib import Path

import httpx


def native_request(payload):
    """Mirror text conversion in Ollama v0.24.0 openai.FromChatRequest."""
    names = {
        call["id"]: call["function"]["name"]
        for message in payload["messages"]
        for call in message.get("tool_calls", [])
    }
    messages = []
    for message in payload["messages"]:
        content = message.get("content") or ""
        if not isinstance(content, str):
            raise ValueError("only captured text messages are supported")
        converted = {"role": message["role"], "content": content}
        if message.get("reasoning"):
            converted["thinking"] = message["reasoning"]
        if message.get("tool_calls"):
            converted["tool_calls"] = copy.deepcopy(message["tool_calls"])
            for call in converted["tool_calls"]:
                call["function"]["arguments"] = json.loads(call["function"]["arguments"])
                call.pop("type", None)
        if message.get("tool_call_id"):
            converted["tool_call_id"] = message["tool_call_id"]
        if message["role"] == "tool":
            converted["tool_name"] = message.get("name") or names.get(
                message.get("tool_call_id"), ""
            )
        messages.append(converted)
    options = {"temperature": payload.get("temperature", 1.0), "top_p": payload.get("top_p", 1.0)}
    for original, native in (
        ("max_tokens", "num_predict"),
        ("seed", "seed"),
        ("frequency_penalty", "frequency_penalty"),
        ("presence_penalty", "presence_penalty"),
    ):
        if payload.get(original) is not None:
            options[native] = payload[original]
    if payload.get("stop") is not None:
        stop = payload["stop"]
        options["stop"] = [stop] if isinstance(stop, str) else stop
    result = {"model": payload["model"], "messages": messages, "stream": False, "options": options}
    if payload.get("tools"):
        result["tools"] = payload["tools"]
    response_format = payload.get("response_format") or {}
    if response_format.get("type") == "json_object":
        result["format"] = "json"
    elif response_format.get("type") == "json_schema":
        result["format"] = response_format["json_schema"]["schema"]
    effort = (payload.get("reasoning") or {}).get("effort", payload.get("reasoning_effort"))
    if effort:
        result["think"] = False if effort == "none" else effort
    return result


def timing_summary(response, wall_ms):
    values = {
        name + "_ms": response[name + "_duration"] / 1_000_000
        if response.get(name + "_duration") is not None
        else None
        for name in ("total", "load", "prompt_eval", "eval")
    }
    components = [values[key] for key in ("load_ms", "prompt_eval_ms", "eval_ms")]
    total = values["total_ms"]
    decode_ms = values["eval_ms"]
    return {
        **values,
        "wall_ms": wall_ms,
        "residual_ms": total - sum(components)
        if total is not None and all(value is not None for value in components)
        else None,
        "client_overhead_ms": wall_ms - total if total is not None else None,
        "prompt_tokens": response.get("prompt_eval_count"),
        "output_tokens": response.get("eval_count"),
        "cached_tokens": response.get("prompt_eval_cached_count"),
        "decode_tokens_per_second": response["eval_count"] * 1000 / decode_ms
        if decode_ms and response.get("eval_count") is not None
        else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--passes", type=int, default=2)
    args = parser.parse_args()
    captured = [json.loads(line) for line in args.inputs.read_text().splitlines()]
    selected = {}
    for kind in dict.fromkeys(row["kind"] for row in captured if row["kind"]):
        candidates = [row["payload"] for row in captured if row["kind"] == kind]
        selected[kind + "/first"] = candidates[0]
        longest = max(candidates, key=lambda payload: len(json.dumps(payload, ensure_ascii=False)))
        if longest != candidates[0]:
            selected[kind + "/longest"] = longest
    report = {
        "source": str(args.inputs),
        "selection": "first and longest captured input for each operation kind",
        "limits": [
            "native replay, not production request spans",
            "residual is not exact queue time",
        ],
        "rows": [],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(base_url="http://127.0.0.1:11434", timeout=240, trust_env=False) as client:
        report["version"] = client.get("/api/version").json()
        for iteration in range(args.passes):
            for kind, payload in selected.items():
                started = time.perf_counter()
                row = {
                    "kind": kind,
                    "iteration": iteration,
                    "input_characters": len(json.dumps(payload, ensure_ascii=False)),
                }
                try:
                    response = client.post("/api/chat", json=native_request(payload))
                    wall_ms = (time.perf_counter() - started) * 1000
                    response.raise_for_status()
                    row.update(timing_summary(response.json(), wall_ms))
                except Exception as exc:
                    row["error"] = type(exc).__name__
                report["rows"].append(row)
                args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2))
                print(f"replayed {kind}, pass {iteration + 1}", flush=True)
    return int(any("error" in row for row in report["rows"]))


if __name__ == "__main__":
    raise SystemExit(main())
