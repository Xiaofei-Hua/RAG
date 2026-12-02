"""The checked response, saved exchange and sample share the same public citation."""

import asyncio
import json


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
