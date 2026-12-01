"""Temporary raw response observer for the frozen synthetic QA protocol."""

import json
import threading
import time
import uuid

import httpx


def install_response_capture(path, *, native_warmup=False):
    from core.request_budget import current_budget, current_operation_kind

    lock = threading.Lock()
    sync_send, async_send = httpx.Client.send, httpx.AsyncClient.send

    def prepare(request):
        wanted = "/api/chat" if native_warmup else "/v1/chat/completions"
        if request.url.host not in {"127.0.0.1", "localhost"} or request.url.path != wanted:
            return None
        budget = current_budget()
        return {
            "attempt_id": uuid.uuid4().hex,
            "purpose": "warmup" if native_warmup else current_operation_kind(),
            "request_budget_start": budget.started_at if budget is not None else None,
            "payload": json.loads(request.content),
            "started_monotonic": time.monotonic(),
            "started_utc_epoch": time.time(),
        }

    class Recorder:
        def __init__(self, row):
            self.row = row
            self.chunks = []
            self.arrivals = []
            self.byte_offset = 0
            self.saved = False

        def stream_chunk(self, part):
            self.chunks.append(part)
            self.byte_offset += len(part)
            self.arrivals.append(
                {
                    "elapsed_ms": (time.monotonic() - self.row["started_monotonic"]) * 1000,
                    "byte_length": len(part),
                    "end_byte_offset": self.byte_offset,
                }
            )

        def finish(self, complete, error=None):
            if self.saved:
                return
            self.saved = True
            now = time.monotonic()
            record = {
                **self.row,
                "ended_monotonic": now,
                "elapsed_ms": (now - self.row["started_monotonic"]) * 1000,
                "complete_body": complete,
                "body": b"".join(self.chunks).decode("utf-8", errors="replace"),
                "chunk_arrivals": self.arrivals,
                "error": error,
            }
            try:
                with lock, path.open("a") as output:
                    output.write(json.dumps(record, ensure_ascii=False) + "\n")
            except OSError:
                pass

    class SyncTee(httpx.SyncByteStream):
        def __init__(self, inner, recorder):
            self.inner, self.recorder = inner, recorder

        def __iter__(self):
            try:
                for part in self.inner:
                    self.recorder.stream_chunk(part)
                    yield part
            except BaseException as exc:
                self.recorder.finish(False, type(exc).__name__)
                raise
            else:
                self.recorder.finish(True)

        def close(self):
            try:
                self.inner.close()
            except BaseException as exc:
                self.recorder.finish(False, type(exc).__name__)
                raise
            finally:
                self.recorder.finish(False)

    class AsyncTee(httpx.AsyncByteStream):
        def __init__(self, inner, recorder):
            self.inner, self.recorder = inner, recorder

        async def __aiter__(self):
            try:
                async for part in self.inner:
                    self.recorder.stream_chunk(part)
                    yield part
            except BaseException as exc:
                self.recorder.finish(False, type(exc).__name__)
                raise
            else:
                self.recorder.finish(True)

        async def aclose(self):
            try:
                await self.inner.aclose()
            except BaseException as exc:
                self.recorder.finish(False, type(exc).__name__)
                raise
            finally:
                self.recorder.finish(False)

    def observe(response, recorder, asynchronous):
        recorder.row["status"] = response.status_code
        recorder.row["headers_received_ms"] = (
            time.monotonic() - recorder.row["started_monotonic"]
        ) * 1000
        if response.is_stream_consumed:
            recorder.chunks.append(response.content)
            recorder.finish(True)
        else:
            response.stream = (
                AsyncTee(response.stream, recorder)
                if asynchronous
                else SyncTee(response.stream, recorder)
            )
        return response

    def send(client, request, *args, **kwargs):
        row = prepare(request)
        if row is None:
            return sync_send(client, request, *args, **kwargs)
        recorder = Recorder(row)
        try:
            response = sync_send(client, request, *args, **kwargs)
        except BaseException as exc:
            recorder.finish(False, type(exc).__name__)
            raise
        return observe(response, recorder, False)

    async def asend(client, request, *args, **kwargs):
        row = prepare(request)
        if row is None:
            return await async_send(client, request, *args, **kwargs)
        recorder = Recorder(row)
        try:
            response = await async_send(client, request, *args, **kwargs)
        except BaseException as exc:
            recorder.finish(False, type(exc).__name__)
            raise
        return observe(response, recorder, True)

    httpx.Client.send, httpx.AsyncClient.send = send, asend
