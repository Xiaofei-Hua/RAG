"""Record the actual OpenCode provider boundary through a fixed local upstream."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import anyio
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.requests import ClientDisconnect

RESULTS_DIR = Path(__file__).resolve().parents[2] / "data" / "phm_system_eval" / "provider"


def _count(value):
    return value if type(value) is int and value >= 0 else None


def usage_evidence(body: bytes) -> dict:
    """Preserve unknown usage and distinguish input from cached input and output."""
    usage, done = None, False
    text = body.decode("utf-8", errors="replace")
    items = []
    if text.lstrip().startswith("{"):
        try:
            items.append(json.loads(text))
            done = True
        except ValueError:
            pass
    else:
        for line in text.splitlines():
            if not line.startswith("data:"):
                continue
            value = line[5:].strip()
            if value == "[DONE]":
                done = True
                continue
            try:
                items.append(json.loads(value))
            except ValueError:
                pass
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("usage"), dict):
            usage = item["usage"]
    usage = usage or {}
    details = usage.get("prompt_tokens_details") or {}
    prompt = _count(usage.get("prompt_tokens"))
    output = _count(usage.get("completion_tokens"))
    return {
        "usage_raw": usage or None,
        "input_tokens": prompt,
        "output_tokens": output,
        "total_tokens": _count(usage.get("total_tokens")),
        "cached_input_tokens": _count(details.get("cached_tokens"))
        if isinstance(details, dict)
        else None,
        "usage_available": prompt is not None and output is not None,
        "stream_done": done,
    }


def _write(path: Path, data: bytes) -> None:
    with path.open("xb") as file:
        path.chmod(0o600)
        file.write(data)


def _message_text(message):
    value = message.get("content", "")
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(
            p.get("text", "")
            for p in value
            if isinstance(p, dict) and isinstance(p.get("text"), str)
        )
    return ""


def create_recorder(
    output: Path,
    upstream: str,
    model: str,
    *,
    transport=None,
    count_tokens=None,
    timeout_s=180.0,
    max_request_bytes=4 * 1024 * 1024,
    max_response_bytes=4 * 1024 * 1024,
) -> FastAPI:
    url = urlsplit(upstream)
    if (
        url.scheme != "http"
        or url.hostname != "127.0.0.1"
        or url.username is not None
        or url.password is not None
        or url.path
        or url.query
        or url.fragment
    ):
        raise ValueError("upstream must be a literal loopback HTTP origin")
    if not 0 < timeout_s <= 180 or max_request_bytes <= 0 or max_response_bytes <= 0:
        raise ValueError("invalid recorder limits")
    output = Path(output).resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    async def health():
        return {"status": "alive", "model": model, "kind": "fixed_provider_recorder"}

    @app.get("/v1/models")
    async def models():
        async with httpx.AsyncClient(
            base_url=upstream,
            timeout=10,
            trust_env=False,
            follow_redirects=False,
            transport=transport,
        ) as client:
            try:
                response = await client.get("/v1/models")
                response.raise_for_status()
                rows = response.json()["data"]
                return {
                    "object": "list",
                    "data": [r for r in rows if isinstance(r, dict) and r.get("id") == model],
                }
            except (httpx.HTTPError, ValueError, TypeError, KeyError):
                return JSONResponse({"error": "upstream_unavailable"}, status_code=503)

    @app.post("/v1/chat/completions")
    async def completion(request: Request):
        started = time.perf_counter()
        deadline = asyncio.get_running_loop().time() + timeout_s
        directory = output / uuid.uuid4().hex
        directory.mkdir(mode=0o700)
        row = {
            "schema_version": 1,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "session_id": request.headers.get("x-session-id")
            or request.headers.get("x-session-affinity"),
            "model": model,
            "upstream": upstream,
            "timeout_s": timeout_s,
            "max_request_bytes": max_request_bytes,
            "max_response_bytes": max_response_bytes,
            "status": "receiving",
            "input_tokens": None,
            "output_tokens": None,
            "upstream_status": None,
            "request_json_tokens_estimated": None,
        }
        body, chunks = bytearray(), bytearray()

        def finish():
            row["elapsed_s"] = time.perf_counter() - started
            row["response_bytes"] = len(chunks)
            row["response_sha256"] = hashlib.sha256(chunks).hexdigest()
            row.update(usage_evidence(bytes(chunks)))
            _write(directory / "response.body", bytes(chunks))
            _write(
                directory / "record.json", json.dumps(row, ensure_ascii=False, indent=2).encode()
            )

        async def reject(status, code):
            row["status"] = status
            finish()
            return JSONResponse({"error": status}, status_code=code)

        try:
            with anyio.fail_after(max(0.001, deadline - asyncio.get_running_loop().time())):
                async for chunk in request.stream():
                    if len(body) + len(chunk) > max_request_bytes:
                        return await reject("recorder_request_limit", 413)
                    body.extend(chunk)
            payload = json.loads(body)
            if not isinstance(payload, dict) or payload.get("model") != model:
                return await reject("rejected_model", 400)
            if not isinstance(payload.get("messages"), list):
                return await reject("invalid_messages", 400)
            if any(
                not isinstance(m, dict)
                or m.get("role") not in ("user", "assistant", "system", "developer", "tool")
                for m in payload["messages"]
            ):
                return await reject("invalid_messages", 400)
        except (ValueError, TypeError):
            return await reject("invalid_json", 400)
        except TimeoutError:
            return await reject("recorder_request_timeout", 408)
        except ClientDisconnect:
            _write(directory / "request.partial", bytes(body))
            return await reject("client_cancelled", 499)
        _write(directory / "request.json", bytes(body))
        row["request_sha256"] = hashlib.sha256(body).hexdigest()
        row["request_bytes"] = len(body)
        if count_tokens is not None:
            row["request_json_tokens_estimated"] = count_tokens(body.decode())
            roles = {}
            for message in payload["messages"]:
                if isinstance(message, dict):
                    role = message.get("role", "unknown")
                    roles[role] = roles.get(role, 0) + count_tokens(_message_text(message))
            row["role_text_tokens_estimated"] = roles
        client = httpx.AsyncClient(
            base_url=upstream,
            timeout=timeout_s,
            trust_env=False,
            follow_redirects=False,
            transport=transport,
        )
        try:
            response = await asyncio.wait_for(
                client.send(
                    client.build_request(
                        "POST",
                        "/v1/chat/completions",
                        content=bytes(body),
                        headers={"content-type": "application/json"},
                    ),
                    stream=True,
                ),
                timeout=max(0.001, deadline - asyncio.get_running_loop().time()),
            )
        except (httpx.HTTPError, asyncio.TimeoutError, TimeoutError):
            await client.aclose()
            return await reject("upstream_connect_failed", 502)
        row["upstream_status"] = response.status_code
        row["time_to_response_headers_s"] = time.perf_counter() - started

        async def stream():
            row["status"] = "streaming"
            iterator = response.aiter_bytes().__aiter__()
            try:
                while True:
                    try:
                        chunk = await asyncio.wait_for(
                            iterator.__anext__(),
                            timeout=max(0.001, deadline - asyncio.get_running_loop().time()),
                        )
                    except StopAsyncIteration:
                        break
                    if not chunks:
                        row["time_to_first_response_byte_s"] = time.perf_counter() - started
                    if len(chunks) + len(chunk) > max_response_bytes:
                        row["status"] = "recorder_response_limit"
                        return
                    chunks.extend(chunk)
                    yield chunk
                if not response.is_success:
                    row["status"] = "upstream_http_error"
                else:
                    row["status"] = (
                        "completed"
                        if usage_evidence(bytes(chunks))["stream_done"]
                        else "upstream_incomplete"
                    )
            except TimeoutError:
                row["status"] = "recorder_stream_timeout"
            except httpx.HTTPError:
                row["status"] = "upstream_stream_failed"
            except asyncio.CancelledError:
                row["status"] = "client_cancelled"
                raise

        class RecordedResponse(StreamingResponse):
            async def __call__(self, scope, receive, send):
                try:
                    with anyio.fail_after(max(0.001, deadline - asyncio.get_running_loop().time())):
                        await super().__call__(scope, receive, send)
                except TimeoutError:
                    row["status"] = "recorder_stream_timeout"
                except BaseException:
                    row["status"] = "client_cancelled"
                    raise
                finally:
                    if row["status"] == "streaming":
                        row["status"] = "client_cancelled"
                    with anyio.CancelScope(shield=True):
                        await self.body_iterator.aclose()
                        await response.aclose()
                        await client.aclose()
                        finish()

        if response.is_redirect:
            await response.aclose()
            await client.aclose()
            return await reject("upstream_redirect_rejected", 502)
        return RecordedResponse(
            stream(),
            status_code=response.status_code,
            headers={"content-type": response.headers.get("content-type", "application/json")},
        )

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--upstream", default="http://127.0.0.1:11434")
    parser.add_argument("--model", required=True)
    parser.add_argument("--port", type=int, default=11436)
    parser.add_argument("--tokenizer", type=Path, required=True)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535 or args.port == urlsplit(args.upstream).port:
        parser.error("recorder port must differ from upstream and be in 1024..65535")
    import uvicorn
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(args.tokenizer))
    app = create_recorder(
        args.output,
        args.upstream,
        args.model,
        count_tokens=lambda text: len(tokenizer.encode(text).ids),
    )
    _write(
        args.output / "recorder-config.json",
        json.dumps(
            {
                "model": args.model,
                "upstream": args.upstream,
                "port": args.port,
                "tokenizer_sha256": hashlib.sha256(args.tokenizer.read_bytes()).hexdigest(),
                "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            },
            indent=2,
        ).encode(),
    )
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
