"""Validate the temporary diagnostic wire and incomplete-response accounting."""

import asyncio
import copy
import json
from pathlib import Path

import httpx
import pytest

PROTOCOL = (
    Path(__file__).parents[2] / "docs/specs/rag-decoding-root-cause/validation/protocol-v1.json"
)


def event(delta, finish=None):
    return (
        "data: "
        + json.dumps({"choices": [{"delta": delta, "finish_reason": finish}]}, ensure_ascii=False)
        + "\n\n"
    )


@pytest.mark.parametrize("case_index", range(4))
@pytest.mark.parametrize("arm", ["A", "S"])
def test_actual_payload_changes_only_temperature(case_index, arm):
    from run_decoding_root_probe import measure, payload_for

    case = json.loads(PROTOCOL.read_text())["cases"][case_index]
    frozen = copy.deepcopy(case["actual_payload"])
    expected = copy.deepcopy(frozen)
    if arm == "S":
        expected["temperature"] = case["candidate_temperature"]
    seen = []

    def handle(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, text=event({"content": "正文"}, "stop") + "data: [DONE]\n\n")

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            return await measure(
                client, "http://127.0.0.1:11434/v1/chat/completions", payload_for(case, arm), 5
            )

    result = asyncio.run(run())
    assert seen == [expected]
    assert case["actual_payload"] == frozen
    assert result["answer"] == "正文"
    assert result["complete"] is True
    assert result["first_body_ms"] is not None
    assert result["usage"] is None


def test_fragmented_utf8_sse_keeps_reasoning_separate():
    from run_decoding_root_probe import measure

    wire = (
        event({"reasoning": "reason"}) + event({"content": "中文"}, "stop") + "data: [DONE]\n\n"
    ).encode()

    class Fragments(httpx.AsyncByteStream):
        async def __aiter__(self):
            for byte in wire:
                yield bytes([byte])

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, stream=Fragments()))
        ) as client:
            return await measure(client, "http://127.0.0.1:11434/v1/chat/completions", {}, 5)

    result = asyncio.run(run())
    assert result["answer"] == "中文"
    assert result["reasoning_chars"] == 6
    assert result["complete"] is True


def test_empty_stop_does_not_count_as_complete_answer():
    from run_decoding_root_probe import measure

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    200, text=event({"reasoning": "only thinking"}, "stop") + "data: [DONE]\n\n"
                )
            )
        ) as client:
            return await measure(client, "http://127.0.0.1:11434/v1/chat/completions", {}, 5)

    result = asyncio.run(run())
    assert result["complete"] is False
    assert result["first_body_ms"] is None
    assert result["answer"] == ""
    assert result["done"] is True


def test_wall_deadline_keeps_partial_response_without_retry():
    from run_decoding_root_probe import measure

    seen = []

    class Pending(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield event({"reasoning": "partial"}).encode()
            await asyncio.Event().wait()

    def handle(request):
        seen.append(request)
        return httpx.Response(200, stream=Pending())

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            return await measure(client, "http://127.0.0.1:11434/v1/chat/completions", {}, 0.02)

    result = asyncio.run(run())
    assert len(seen) == 1
    assert result["error"] == "TimeoutError"
    assert result["reasoning_chars"] == 7
    assert result["first_body_ms"] is None
    assert result["elapsed_ms"] > 0
    assert result["complete"] is False


def test_warmup_failure_keeps_all_unexecuted_slots(tmp_path, monkeypatch):
    import run_decoding_root_probe as probe

    protocol = json.loads(PROTOCOL.read_text())
    seen = []
    monkeypatch.setattr(probe, "install_response_capture", lambda *args, **kwargs: None)

    def handle(request):
        seen.append(request.url.path)
        return httpx.Response(503, text="unavailable")

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            await probe.worker(protocol, protocol["schedule"][0], tmp_path / "scene", client)

    asyncio.run(run())
    result = json.loads((tmp_path / "scene/result.json").read_text())
    assert seen == ["/api/chat"]
    assert len(result) == 4
    assert all(row["status"] == "unexecuted_preparation_failure" for row in result)
    assert all(row["elapsed_ms"] is None and row["first_body_ms"] is None for row in result)


@pytest.mark.parametrize("case_index", range(2))
@pytest.mark.parametrize("arm", ["A", "N"])
def test_actual_payload_changes_only_final_reasoning(case_index, arm):
    from run_decoding_root_probe import measure, payload_for

    path = PROTOCOL.parents[2] / "deep-generation-no-think/validation/protocol-v1.json"
    protocol = json.loads(path.read_text())
    case = protocol["cases"][case_index]
    frozen = copy.deepcopy(case["actual_payload"])
    expected = copy.deepcopy(frozen)
    if arm == "N":
        expected["reasoning_effort"] = "none"
    seen = []

    def handle(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, text=event({"content": "正文"}, "stop") + "data: [DONE]\n\n")

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            return await measure(client, protocol["endpoint"], payload_for(case, arm), 5)

    assert asyncio.run(run())["complete"] is True
    assert seen == [expected]
    assert case["actual_payload"] == frozen
    assert sum(len(scene["cases"]) for scene in protocol["schedule"]) == 12
    assert {k for scene in protocol["schedule"] for k in scene["cases"]} == {
        c["id"] for c in protocol["cases"]
    }


@pytest.mark.parametrize("case_index", range(2))
@pytest.mark.parametrize("arm", ["A", "G"])
@pytest.mark.parametrize("protocol_name", ["protocol-v1.json", "protocol-v2.json"])
def test_shared_contract_only_changes_declared_fields(case_index, arm, protocol_name):
    from run_decoding_root_probe import measure, payload_for

    path = PROTOCOL.parents[2] / "deep-shared-generation/validation" / protocol_name
    protocol = json.loads(path.read_text())
    case = protocol["cases"][case_index]
    frozen = copy.deepcopy(case["actual_payload"])
    expected = copy.deepcopy(frozen)
    if arm == "G":
        expected.update(case["candidate_overrides"])
    seen = []

    def handle(request):
        seen.append(json.loads(request.content))
        return httpx.Response(
            200, text=event({"content": "正文"}, "stop") + "data: [DONE]" + chr(10) * 2
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            return await measure(client, protocol["endpoint"], payload_for(case, arm), 5)

    assert asyncio.run(run())["complete"] is True
    assert seen == [expected]
    assert case["actual_payload"] == frozen
    assert case["original_context"] in expected["messages"][-1]["content"]
    assert case["original_case"]["query"] in expected["messages"][-1]["content"]
    assert set(case["candidate_overrides"]) == {"messages", "reasoning_effort"}
    assert sum(len(scene["cases"]) for scene in protocol["schedule"]) == 12
