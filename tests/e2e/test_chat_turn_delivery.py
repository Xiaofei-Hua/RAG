"""The checked response, saved exchange and sample share the same public citation."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest


def test_fast_stream_validates_each_citation_once(client, monkeypatch, fake_session_memory):
    from api.schemas.chat import SourceDocument

    constructed, captures = [], []

    def init(document, **values):
        constructed.append(values["source"])
        original_init(document, **values)

    original_init = SourceDocument.__init__
    monkeypatch.setattr(SourceDocument, "__init__", init)

    async def generate(_question):
        yield {"type": "token", "content": "查到了。"}
        yield {
            "type": "done",
            "full_response": "查到了。",
            "sources": [{"source": "manual", "content": "原件"}],
        }

    monkeypatch.setattr("core.fast_mode.fast_generate_stream", generate)
    monkeypatch.setattr(
        "agent.eval.capture.maybe_capture_inference", lambda **args: captures.append(args)
    )
    response = client.post(
        "/api/chat/stream", json={"message": "查原件", "mode": "fast", "session_id": "citations"}
    )
    events = [
        json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
    ]
    assert [event["type"] for event in events][-2:] == ["token", "done"]
    sources = events[-1]["sources"]
    history = asyncio.run(fake_session_memory.get_messages("citations"))
    assert (
        next(message for message in history if message.type == "ai").additional_kwargs["sources"]
        == sources
    )
    assert len(captures) == 1 and captures[0]["sources"] == sources
    assert constructed == ["manual"]


def test_fast_stream_accepts_an_async_iterator_without_a_close_hook(client, monkeypatch):
    class Events:
        def __init__(self):
            self.events = iter([{"type": "done", "full_response": "完成", "sources": []}])

        def __aiter__(self):
            return self

        async def __anext__(self):
            try:
                return next(self.events)
            except StopIteration:
                raise StopAsyncIteration from None

    monkeypatch.setattr("core.fast_mode.fast_generate_stream", lambda question: Events())
    response = client.post("/api/chat/stream", json={"message": "查询", "mode": "fast"})
    events = [
        json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
    ]
    assert events[-1]["type"] == "done"
    assert events[-1]["full_response"] == "完成"


def test_empty_fast_answer_takes_precedence_over_source_format(client, monkeypatch):
    from core.fast_mode import FastModeResult

    async def generate(question):
        return FastModeResult("", [{"source": ["bad"]}], 1, 0.0, 0.0)

    monkeypatch.setattr("core.fast_mode.fast_generate_async", generate)
    response = client.post("/api/chat", json={"message": "查询", "mode": "fast"})
    assert response.status_code == 502


@pytest.mark.parametrize("streaming", [False, True])
def test_general_chat_takeover_uses_one_chronological_history_snapshot(
    client, monkeypatch, fake_session_memory, fake_harness, fake_llm, streaming
):
    from langchain_core.messages import AIMessage, HumanMessage

    raw = [AIMessage(content="较晚"), HumanMessage(content="较早")]
    read = AsyncMock(return_value=raw)
    monkeypatch.setattr(fake_session_memory, "get_messages", read)
    monkeypatch.setattr(
        "core.memory.summarizer.compress_history",
        AsyncMock(return_value=[AIMessage(content="只给图的摘要")]),
    )
    monkeypatch.setattr(
        fake_harness,
        "ainvoke",
        AsyncMock(return_value={"shared_state": {"fallback_general_chat": True}}),
    )

    async def graph(*args, **kwargs):
        yield "updates", {"generate": {"shared_state": {"fallback_general_chat": True}}}

    monkeypatch.setattr(fake_harness, "astream", graph)

    prompts = []

    async def chat(messages):
        prompts.append([msg.content for msg in messages])
        return SimpleNamespace(content="完整回退回答")

    async def stream(messages):
        yield await chat(messages)

    monkeypatch.setattr(fake_llm, "ainvoke", chat)
    monkeypatch.setattr(fake_llm, "astream", stream, raising=False)
    endpoint = "/api/chat/stream" if streaming else "/api/chat"
    response = client.post(endpoint, json={"message": "查询旅程记录", "session_id": "takeover"})
    assert response.status_code == 200 and "完整回退回答" in response.text
    assert prompts[0][1:] == ["较早", "较晚", "查询旅程记录"]
    assert read.await_count == 1
