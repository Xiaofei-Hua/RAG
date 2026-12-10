"""Observable Ollama requests with bounded GPU sampling."""

from __future__ import annotations

import asyncio
import json
import subprocess
import threading
import time
from pathlib import Path

import httpx


def system_snapshot() -> dict | None:
    try:
        values = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            name, amount = line.split(":", 1)
            values[name] = int(amount.strip().split()[0]) / 1024
        return {
            "available_mib": values["MemAvailable"],
            "swap_used_mib": values["SwapTotal"] - values["SwapFree"],
        }
    except (OSError, KeyError, ValueError):
        return None


def gpu_snapshot() -> dict | None:
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.used,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=3,
            check=True,
        )
        name, total, used, utilization = result.stdout.splitlines()[0].rsplit(",", 3)
        return {
            "name": name.strip(),
            "total_mib": int(total),
            "used_mib": int(used),
            "utilization": int(utilization),
        }
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


class OllamaBackend:
    def __init__(self, base_url: str, timeout: float):
        self.timeout = timeout
        self.client = httpx.Client(
            base_url=base_url, timeout=timeout, trust_env=False, follow_redirects=False
        )

    def get(self, path: str) -> dict:
        response = self.client.get(path)
        response.raise_for_status()
        return response.json()

    def post(self, path: str, payload: dict) -> dict:
        response = self.client.post(path, json=payload)
        response.raise_for_status()
        return response.json()

    def chat(self, payload: dict, *, trace_path: Path | None = None) -> dict:
        payload = dict(payload)
        wall_budget = min(payload.pop("_timeout_s", 300), self.timeout)
        samples, stop = [], threading.Event()
        trace = trace_path.open("xb") if trace_path is not None else None

        def sample():
            while not stop.is_set():
                snapshot = gpu_snapshot()
                samples.append(snapshot)
                stop.wait(0.5)

        def peak():
            return max((s["used_mib"] for s in samples if s is not None), default=None)

        async def lines(response):
            pending = b""
            async for chunk in response.aiter_bytes():
                if trace is not None:
                    trace.write(chunk)
                    trace.flush()
                if response.is_error:
                    continue
                pending += chunk
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    yield line.decode("utf-8")
            response.raise_for_status()
            if pending:
                yield pending.decode("utf-8")

        thread = threading.Thread(target=sample, daemon=True)
        thread.start()
        started, first, final = time.perf_counter(), None, None
        message = {"role": "assistant", "content": "", "thinking": "", "tool_calls": []}

        async def stream():
            nonlocal first, final
            async with (
                httpx.AsyncClient(
                    base_url=self.client.base_url,
                    timeout=wall_budget,
                    trust_env=False,
                    follow_redirects=False,
                ) as client,
                client.stream("POST", "/api/chat", json={**payload, "stream": True}) as response,
            ):
                async for line in lines(response):
                    if not line:
                        continue
                    chunk = json.loads(line)
                    if not isinstance(chunk, dict):
                        raise ValueError("invalid_inference_chunk")
                    if "error" in chunk:
                        raise ValueError("inference_stream_error")
                    item = chunk.get("message", {})
                    if (
                        not isinstance(item, dict)
                        or any(
                            item.get(key) is not None and not isinstance(item[key], str)
                            for key in ("content", "thinking")
                        )
                        or (
                            item.get("tool_calls") is not None
                            and not isinstance(item["tool_calls"], list)
                        )
                    ):
                        raise ValueError("invalid_inference_message")
                    if any(
                        not isinstance(call, dict)
                        or not isinstance(call.get("function"), dict)
                        or not isinstance(call["function"].get("name"), str)
                        for call in item.get("tool_calls") or []
                    ):
                        raise ValueError("invalid_inference_tool_call")
                    if first is None and (
                        item.get("content") or item.get("thinking") or item.get("tool_calls")
                    ):
                        first = time.perf_counter() - started
                    for key in ("content", "thinking"):
                        message[key] += item.get(key) or ""
                    message["tool_calls"].extend(item.get("tool_calls") or [])
                    if chunk.get("done"):
                        final = chunk

        async def bounded():
            await asyncio.wait_for(stream(), timeout=wall_budget)

        try:
            asyncio.run(bounded())
            if final is None:
                raise ValueError("incomplete_inference_stream")
            return {
                **final,
                "message": message,
                "elapsed_s": time.perf_counter() - started,
                "ttft_s": first,
                "gpu_peak_mib": peak(),
            }
        except (TimeoutError, httpx.TimeoutException) as exc:
            error = InferenceTimeout("inference_wall_budget")
            error.metrics = {
                "elapsed_s": time.perf_counter() - started,
                "ttft_s": first,
                "gpu_peak_mib": peak(),
            }
            raise error from exc
        finally:
            stop.set()
            thread.join(timeout=4)
            if trace is not None:
                trace.close()
                with trace_path.with_suffix(".samples.json").open("x") as output:
                    json.dump(
                        {"samples": samples, "complete": bool(samples) and all(samples)}, output
                    )

    def close(self):
        self.client.close()


class InferenceTimeout(TimeoutError):
    metrics: dict
