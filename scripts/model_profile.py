"""Small offline summaries and public-benchmark-only model input capture."""

from __future__ import annotations

import json
import threading


def _union(intervals):
    end, total = 0.0, 0.0
    for start, finish in sorted(intervals):
        total += max(0.0, finish - max(start, end))
        end = max(end, finish)
    return total


def summarize_spans(cost):
    spans = cost.get("operation_spans")
    if spans is None:
        return None
    active = [span for span in spans if span["outcome"] != "cache_hit"]
    wall = _union([(span["start_ms"], span["end_ms"]) for span in active])
    by_kind = {}
    for kind in {span["kind"] for span in spans}:
        selected = [span for span in active if span["kind"] == kind]
        by_kind[kind] = {
            "wall_ms": _union([(span["start_ms"], span["end_ms"]) for span in selected]),
            "cumulative_ms": sum(span["end_ms"] - span["start_ms"] for span in selected),
            "calls": len(selected),
            "cache_hits": sum(
                span["kind"] == kind and span["outcome"] == "cache_hit" for span in spans
            ),
        }
    return {
        "operation_wall_ms": wall,
        "cumulative_operation_ms": sum(span["end_ms"] - span["start_ms"] for span in active),
        "unattributed_request_ms": max(0.0, cost["elapsed_ms"] - wall),
        "by_kind": by_kind,
    }


def install_public_input_capture(path):
    """Capture only request bodies from this isolated benchmark, never headers."""
    import httpx

    from core.request_budget import current_operation_kind

    lock = threading.Lock()
    sync_send, async_send = httpx.Client.send, httpx.AsyncClient.send

    def capture(request):
        if (
            request.url.host not in {"127.0.0.1", "localhost"}
            or request.url.path != "/v1/chat/completions"
        ):
            return
        try:
            row = {"kind": current_operation_kind(), "payload": json.loads(request.content)}
            with lock, path.open("a") as stream:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        except Exception:
            # 采样失败不能影响所测请求。
            return

    def send(client, request, *args, **kwargs):
        capture(request)
        return sync_send(client, request, *args, **kwargs)

    async def asend(client, request, *args, **kwargs):
        capture(request)
        return await async_send(client, request, *args, **kwargs)

    httpx.Client.send = send
    httpx.AsyncClient.send = asend
