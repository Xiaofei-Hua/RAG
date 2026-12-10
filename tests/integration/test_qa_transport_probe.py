"""Temporary observation contract checks; archived with the real QA run."""

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from qa_transport_probe import install_response_capture


def test_prompt_probe_retains_warmup_failure_and_unexecuted_slots(monkeypatch, tmp_path):
    from run_answer_contract_probe import run

    from core.prompts.domain_profile import get_active_profile

    profile = get_active_profile()
    monkeypatch.setattr(profile, "prompts", dict(profile.prompts))
    monkeypatch.setattr(httpx.Client, "send", httpx.Client.send)
    monkeypatch.setattr(httpx.AsyncClient, "send", httpx.AsyncClient.send)
    transport = httpx.MockTransport(
        lambda request: httpx.Response(500, json={"error": "fixture CUDA unavailable"})
    )
    monkeypatch.setattr(httpx.AsyncClient, "_transport_for_url", lambda self, url: transport)
    protocol = tmp_path / "protocol.json"
    protocol.write_text(json.dumps({"cases": [{"id": str(i)} for i in range(30)]}))
    output = tmp_path / "run"
    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(run(SimpleNamespace(output=output, protocol=protocol, arm="E2")))
    rows = [json.loads(line) for line in (output / "answers.jsonl").read_text().splitlines()]
    assert len(rows) == 30
    assert all(row["answer"] is None and row["elapsed_ms"] is None for row in rows)
    assert all(row["physical_calls"] == 0 for row in rows)
    warm = json.loads((output / "warmup-observations.jsonl").read_text())
    assert warm["status"] == 500 and "fixture CUDA unavailable" in warm["body"]
    assert warm["elapsed_ms"] >= 0 and warm["purpose"] == "warmup"


@pytest.fixture
def captured(monkeypatch, tmp_path):
    monkeypatch.setattr(httpx.Client, "send", httpx.Client.send)
    monkeypatch.setattr(httpx.AsyncClient, "send", httpx.AsyncClient.send)
    path = tmp_path / "attempts.jsonl"
    install_response_capture(path)
    return path


class Chunks(httpx.SyncByteStream):
    def __init__(self, failure=False):
        self.reads = 0
        self.closed = False
        self.failure = failure

    def __iter__(self):
        for part in (
            'data: {"text":"甲","finish_reason":"stop"}\n\n'.encode(),
            b"data: [DONE]\n\n",
        ):
            self.reads += 1
            yield part
            if self.failure:
                raise httpx.ReadError("fixture interrupted")

    def close(self):
        self.closed = True


class AsyncChunks(httpx.AsyncByteStream):
    def __init__(self, failure=False):
        self.reads = 0
        self.closed = False
        self.failure = failure

    async def __aiter__(self):
        for part in (
            'data: {"text":"甲","finish_reason":"stop"}\n\n'.encode(),
            b"data: [DONE]\n\n",
        ):
            self.reads += 1
            yield part
            if self.failure:
                raise asyncio.CancelledError()

    async def aclose(self):
        self.closed = True


@pytest.mark.parametrize("partial,failure", [(False, False), (True, False), (False, True)])
def test_sync_stream_is_immediate_and_preserves_close_and_error(captured, partial, failure):
    stream = Chunks(failure)
    with httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=stream))
    ) as c:
        req = c.build_request(
            "POST", "http://127.0.0.1:11434/v1/chat/completions", json={"messages": []}
        )
        response = c.send(req, stream=True)
        assert stream.reads == 0
        iterator = response.iter_raw()
        first = next(iterator)
        assert stream.reads == 1 and first.startswith(b"data:")
        if failure:
            with pytest.raises(httpx.ReadError):
                list(iterator)
        elif not partial:
            assert list(iterator) == [b"data: [DONE]\n\n"]
        response.close()
    row = json.loads(captured.read_text())
    assert row["complete_body"] is (not partial and not failure)
    assert row["body"].startswith("data:") and stream.closed
    assert row["error"] == ("ReadError" if failure else None)
    arrivals = row["chunk_arrivals"]
    assert len(arrivals) == (1 if partial or failure else 2)
    assert arrivals[-1]["end_byte_offset"] == len(row["body"].encode())
    assert sum(chunk["byte_length"] for chunk in arrivals) == arrivals[-1]["end_byte_offset"]
    assert all(0 <= chunk["elapsed_ms"] <= row["elapsed_ms"] for chunk in arrivals)


@pytest.mark.parametrize("partial,failure", [(False, False), (True, False), (False, True)])
def test_async_stream_is_immediate_and_preserves_cancellation(captured, partial, failure):
    async def run():
        stream = AsyncChunks(failure)
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=stream))
        ) as c:
            req = c.build_request(
                "POST", "http://127.0.0.1:11434/v1/chat/completions", json={"messages": []}
            )
            response = await c.send(req, stream=True)
            assert stream.reads == 0
            iterator = response.aiter_raw()
            assert (await anext(iterator)).startswith(b"data:")
            assert stream.reads == 1
            if failure:
                with pytest.raises(asyncio.CancelledError):
                    await anext(iterator)
            elif not partial:
                assert [x async for x in iterator] == [b"data: [DONE]\n\n"]
            await response.aclose()
        assert stream.closed

    asyncio.run(run())
    row = json.loads(captured.read_text())
    assert row["complete_body"] is (not partial and not failure)
    assert row["error"] == ("CancelledError" if failure else None)
    arrivals = row["chunk_arrivals"]
    assert len(arrivals) == (1 if partial or failure else 2)
    assert arrivals[-1]["end_byte_offset"] == len(row["body"].encode()) > len(row["body"])
    assert sum(chunk["byte_length"] for chunk in arrivals) == arrivals[-1]["end_byte_offset"]
    assert all(0 <= chunk["elapsed_ms"] <= row["elapsed_ms"] for chunk in arrivals)


@pytest.mark.parametrize("asynchronous", [False, True])
def test_json_body_and_request_attempt_are_paired_without_headers(captured, asynchronous):
    body = {"choices": [{"finish_reason": "length"}], "usage": {"completion_tokens": 8}}

    async def arun():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=body))
        ) as c:
            response = await c.post(
                "http://127.0.0.1:11434/v1/chat/completions", json={"model": "fixture"}
            )
            assert response.json() == body

    if asynchronous:
        asyncio.run(arun())
    else:
        with httpx.Client(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=body))
        ) as c:
            response = c.post(
                "http://127.0.0.1:11434/v1/chat/completions", json={"model": "fixture"}
            )
            assert response.json() == body
            c.get("http://example.test/not-model", headers={"Authorization": "fixture-header"})
    row = json.loads(captured.read_text())
    assert row["payload"] == {"model": "fixture"} and row["attempt_id"]
    assert json.loads(row["body"]) == body and row["complete_body"] is True
    assert row["purpose"] is None and row["request_budget_start"] is None
    assert "headers" not in row and "fixture-header" not in captured.read_text()
    assert row["chunk_arrivals"] == []


def test_concurrent_responses_keep_send_time_purpose_and_request_identity(captured):
    from core import request_budget as work

    async def run():
        second = asyncio.Event()

        async def handle(request):
            value = json.loads(request.content)["case"]
            if value == "first":
                await asyncio.wait_for(second.wait(), timeout=5)
            else:
                second.set()
            return httpx.Response(200, json={"case": value})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:

            async def call(case, purpose):
                budget_token = work._current.set(work.RequestBudget())
                kind_token = work._operation_kind.set(purpose)
                try:
                    return await client.post(
                        "http://127.0.0.1:11434/v1/chat/completions", json={"case": case}
                    )
                finally:
                    work._operation_kind.reset(kind_token)
                    work._current.reset(budget_token)

            await asyncio.gather(call("first", "judge"), call("second", "generate"))

    asyncio.run(run())
    rows = [json.loads(line) for line in captured.read_text().splitlines()]
    assert [r["payload"]["case"] for r in rows] == ["second", "first"]
    assert [r["purpose"] for r in rows] == ["generate", "judge"]
    assert len({r["attempt_id"] for r in rows}) == 2
    assert len({r["request_budget_start"] for r in rows}) == 2
    assert all(json.loads(r["body"]) == r["payload"] for r in rows)


def test_native_warmup_failure_retains_status_and_body(monkeypatch, tmp_path):
    monkeypatch.setattr(httpx.Client, "send", httpx.Client.send)
    monkeypatch.setattr(httpx.AsyncClient, "send", httpx.AsyncClient.send)
    path = tmp_path / "warmup.jsonl"
    install_response_capture(path, native_warmup=True)
    with httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(500, json={"error": "fixture"}))
    ) as client:
        response = client.post("http://127.0.0.1:11434/api/chat", json={"model": "fixture"})
        with pytest.raises(httpx.HTTPStatusError):
            response.raise_for_status()
    row = json.loads(path.read_text())
    assert row["purpose"] == "warmup" and row["status"] == 500
    assert row["complete_body"] and json.loads(row["body"]) == {"error": "fixture"}


@pytest.mark.parametrize("arm", ["E3", "E3T", "E4", "E5"])
def test_comparison_mode_probe_preserves_actual_e3_wire(monkeypatch, tmp_path, arm):
    from pathlib import Path

    from run_answer_contract_probe import run

    from scripts.control_call_options import FLAGS

    for key in FLAGS.values():
        monkeypatch.setenv(key, "false")
    monkeypatch.setattr(httpx.Client, "send", httpx.Client.send)
    monkeypatch.setattr(httpx.AsyncClient, "send", httpx.AsyncClient.send)
    protocol = Path("docs/specs/comparison-reasoning-policy/validation/pilot-protocol-v1.json")
    frozen = json.loads(protocol.read_text())
    calls = []
    from core.prompts.domain_profile import get_active_profile
    from core.retrieval import numeric_comparison as numeric_module

    profile = get_active_profile()
    monkeypatch.setattr(profile, "prompts", dict(profile.prompts))
    monkeypatch.setattr(numeric_module, "numeric_comparison", numeric_module.numeric_comparison)

    def response(request):
        assert request.url.path == "/v1/chat/completions"
        calls.append(json.loads(request.content))
        chunk = {
            "id": "fixture",
            "object": "chat.completion.chunk",
            "model": "qwen3.5:9b",
            "choices": [
                {"index": 0, "delta": {"content": "测试回答。[证据1]"}, "finish_reason": "stop"}
            ],
        }
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=("data: " + json.dumps(chunk) + "\n\ndata: [DONE]\n\n").encode(),
        )

    transport = httpx.MockTransport(response)
    monkeypatch.setattr(httpx.AsyncClient, "_transport_for_url", lambda self, url: transport)
    output = tmp_path / arm
    asyncio.run(run(SimpleNamespace(output=output, protocol=protocol, arm=arm)))
    assert len(calls) == 2
    for case, payload in zip(frozen["cases"], calls, strict=True):
        expected = dict(frozen["actual_e3_payloads"][case["id"]])
        if arm == "E3T":
            expected.pop("reasoning_effort")
        if arm in {"E4", "E5"}:
            assert payload["messages"][0] == expected["messages"][0]
            human = payload["messages"][-1]["content"]
            assert human.startswith(expected["messages"][-1]["content"] + "\n\n")
            data = json.loads(
                human.split("<<<DERIVED_RECORD_VALUES>>>\n", 1)[1].split(
                    "\n<<<END_DERIVED_RECORD_VALUES>>>", 1
                )[0]
            )
            assert [row["source_number"] for row in data["records"]] == [2, 1]
            assert data["relation"] == (">" if "澄川" in case["query"] else "<")
            copied = {**payload, "messages": expected["messages"]}
            assert copied == expected
            if arm == "E4":
                frozen_e4 = json.loads(
                    Path(
                        "docs/specs/grounded-numeric-comparison/validation/e4-pilot-actual-payloads.json"
                    ).read_text()
                )
                assert payload == frozen_e4[case["id"]]
            else:
                expression = data["record_value_relation"]
                if "Cedar" in case["query"]:
                    assert expression == (
                        "Cedar fan: 1800.0 m³/h [证据2] < Birch fan: 2100 m³/h [证据1]"
                    )
                else:
                    assert expression == (
                        "澄川风机: 2700.00 m³/h [证据2] > 青石风机: 2400 m³/h [证据1]"
                    )
        else:
            assert payload == expected
    rows = [json.loads(line) for line in (output / "answers.jsonl").read_text().splitlines()]
    assert len(rows) == 2 and all(row["physical_calls"] == 1 for row in rows)
    assert not (output / "warmup-observations.jsonl").exists()


def test_mode_cost_requires_complete_same_run_observations():
    from run_answer_contract_probe import paired_mode_cost

    assert paired_mode_cost([100, None, 100], [120, 120, 120]) == {
        "ratio": None,
        "decision": "indeterminate",
    }
    assert paired_mode_cost([100, 100, 100], [200, 200, 200]) == {
        "ratio": 2,
        "decision": "within_pilot_budget",
    }
    assert paired_mode_cost([100, 100, 100], [201, 201, 201]) == {
        "ratio": 2.01,
        "decision": "reject",
    }


def test_single_contract_probe_keeps_factors_and_raw_schema_separate():
    from run_judge_policy_probe import policy_for_arm, raw_verdict_schema

    base, candidate = policy_for_arm("P0"), policy_for_arm("P1")
    assert base["GROUNDING_SOURCE_CONTEXT_ENABLED"] == "true"
    assert base["JUDGE_TOKEN_LIMIT_COMPAT_ENABLED"] == "true"
    assert base["JUDGE_LLM_NO_THINK_ENABLED"] == "true"
    assert base["OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED"] == "false"
    assert {key for key in base if base[key] != candidate[key]} == {"JUDGE_SINGLE_CONTRACT_ENABLED"}
    assert candidate["JUDGE_SINGLE_CONTRACT_ENABLED"] == "true"
    assert raw_verdict_schema('{"supported":false,"rationale":"未提供"}') is True
    assert raw_verdict_schema('{"supported":"false","rationale":"未提供"}') is False
    assert raw_verdict_schema('{"supported":false,"rationale":"未提供",}') is None
    assert raw_verdict_schema("false") is False
    assert raw_verdict_schema(None) is None


def test_single_contract_raw_format_tracks_missing_decode_and_schema_separately():
    from run_judge_policy_probe import raw_format_observation

    for value, status, valid in (
        (None, "missing", None),
        ("{broken", "decode_error", None),
        ('{"supported":false,"rationale":"x",}', "decode_error", None),
        ('{"supported":"false","rationale":"x"}', "parsed", False),
        ("false", "parsed", False),
        ('{"supported":false,"rationale":"x"}', "parsed", True),
    ):
        result = raw_format_observation(value)
        assert result["raw_json_parse_status"] == status
        assert result["strict_schema_valid"] is valid
        assert bool(result["raw_format_failure_reason"]) is (valid is not True)


def test_judge_probe_preserves_original_literal_local_endpoint(tmp_path):
    from run_judge_policy_probe import ENDPOINT, runtime_for_arm

    env = runtime_for_arm(tmp_path, "P1")
    assert ENDPOINT == env["OPENAI_BASE_URL"] == "http://127.0.0.1:11434/v1"
    assert env["JUDGE_SINGLE_CONTRACT_ENABLED"] == "true"
    assert env["GROUNDING_SOURCE_CONTEXT_ENABLED"] == "true"


@pytest.mark.parametrize("arm", ["P1", "P3"])
def test_complete_rationale_probe_replays_exact_baseline_wire(monkeypatch, tmp_path, arm):
    from pathlib import Path

    from run_judge_policy_probe import configure_instruction_for_arm, policy_for_arm

    import models.llm_models as models
    from agent.eval.judge import LLMJudge
    from agent.skills.generate.skill import GenerateSkill
    from core.prompts.domain_profile import get_active_profile

    profile = get_active_profile()
    monkeypatch.setattr(profile, "prompts", dict(profile.prompts))
    for key, value in policy_for_arm(arm).items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(models, "OPENAI_BASE_URL", "http://127.0.0.1:11434/v1")
    configure_instruction_for_arm(arm)
    validation = Path("docs/specs/grounding-entail-contract/validation")
    expected = json.loads((validation / "p1-actual-payloads.json").read_text())
    protocol = json.loads((validation / "nli-protocol-p3-v1.json").read_text())
    sent = []

    async def send(client, request, **kwargs):
        sent.append(json.loads(request.content))
        return httpx.Response(
            200,
            request=request,
            json={
                "id": "test",
                "created": 0,
                "model": "qwen3.5:9b",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": '{"supported":true,"rationale":"资料支持。"}',
                        },
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    judge = LLMJudge(model_name="qwen3.5:9b", cache_path=str(tmp_path / "judge.db"))
    try:
        for case in protocol["cases"]:
            if case["id"] not in expected:
                continue
            if "kept_evidence" in case:
                contexts = GenerateSkill._grounding_contexts(
                    {"contexts": case["contexts"], "evidence": case["kept_evidence"]}
                )
                context = "\n\n".join(
                    f"[片段{i + 1}] {c.strip()}" for i, c in enumerate(contexts) if c.strip()
                )
            else:
                context = case["context_blob"]
            asyncio.run(judge.aentail(case["claim"], context))
            wanted = expected[case["id"]]
            if arm == "P3":
                contract = protocol["request_contract"]
                wanted["messages"][0]["content"] = wanted["messages"][0]["content"].replace(
                    contract["baseline_instruction"], contract["candidate_instruction"], 1
                )
            assert sent[-1] == wanted
        assert len(sent) == 2
    finally:
        judge.close()


def test_qa_observer_normalizes_real_preparation_failure_only(monkeypatch, tmp_path):
    import copy

    import run_thinking_qa_probe as probe

    from scripts import run_acceptance as runner

    async def ready(*args, **kwargs):
        return None

    class Process:
        def poll(self):
            return None

    monkeypatch.setattr(runner.subprocess, "Popen", lambda *a, **k: Process())
    monkeypatch.setattr(runner, "stop_owned", lambda process: None)
    monkeypatch.setattr(runner, "wait_ready", ready)
    monkeypatch.setattr(runner, "ingest", ready)
    requests = []

    def response(request):
        requests.append(request.url.path)
        return httpx.Response(500, json={"error": "fixture warmup failure"})

    transport = httpx.MockTransport(response)
    monkeypatch.setattr(httpx.AsyncClient, "_transport_for_url", lambda self, url: transport)
    args = SimpleNamespace(
        model="fixture",
        embedding=str(tmp_path),
        reranker=str(tmp_path),
        timeout=2,
        passes=1,
        control_call_experiment=True,
    )
    report = asyncio.run(
        probe.measure_observed(
            runner.measure_scenario,
            args,
            tmp_path,
            "thinking",
            1,
            [{"id": str(i)} for i in range(3)],
            {},
        )
    )
    assert requests == ["/api/chat"]
    record = report["passes"][0]
    assert record["cache"] == "unmeasured" and len(record["samples"]) == 3
    for sample, old in zip(record["samples"], record["legacy_raw"]["samples"], strict=True):
        assert sample["status"] == "unexecuted_preparation_failure"
        assert all(
            sample[key] is None
            for key in ["status_code", "latency_ms", "ttft_ms", "token_events", "answer"]
        )
        assert old["latency_ms"] == 0 and old["status_code"] == 0
        assert sample["quality_pass"] is None and sample["error"] == "HTTPStatusError"
    saved = json.loads((tmp_path / "thinking-c1/result.json").read_text())
    assert saved == report
    measured = {
        "passes": [
            {
                "cache": "first_pass_application_cache",
                "samples": [{"ok": False, "status_code": 500, "latency_ms": 17.2, "ttft_ms": None}],
            }
        ]
    }
    original = copy.deepcopy(measured)
    assert probe.normalize_unmeasured(measured) == original


@pytest.mark.parametrize("arm,expected_calls", [("M0", 27), ("M1", 23)])
def test_source_mapping_probe_keeps_all_claims_and_real_model_population(
    monkeypatch, tmp_path, arm, expected_calls
):
    from pathlib import Path

    import run_judge_policy_probe as probe

    import models.llm_models as models
    from core.prompts.domain_profile import get_active_profile
    from scripts import acceptance_runtime

    protocol = Path("docs/specs/grounding-source-mapping/validation/nli-protocol-v1.json")
    frozen = json.loads(protocol.read_text())
    profile = get_active_profile()
    monkeypatch.setattr(profile, "prompts", dict(profile.prompts))
    monkeypatch.setattr(acceptance_runtime, "configure", lambda *a, **k: None)
    monkeypatch.setattr(models, "OPENAI_BASE_URL", "http://127.0.0.1:11434/v1")
    for key, value in probe.policy_for_arm(arm).items():
        monkeypatch.setenv(key, value)
    calls = []

    def response(request):
        calls.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "id": "test",
                "created": 0,
                "model": "qwen3.5:9b",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": '{"supported":true,"rationale":"资料明确支持。"}',
                        },
                    }
                ],
            },
        )

    transport = httpx.MockTransport(response)
    monkeypatch.setattr(httpx.AsyncClient, "_transport_for_url", lambda self, url: transport)
    output = tmp_path / arm
    output.mkdir()
    asyncio.run(probe.run(SimpleNamespace(output=output, protocol=protocol, arm=arm)))
    rows = [json.loads(line) for line in (output / "verdicts.jsonl").read_text().splitlines()]
    assert len(rows) == 27 and len(calls) == expected_calls
    assert [row["case_id"] for row in rows] == [case["id"] for case in frozen["cases"]]
    for row in rows:
        mapped = arm == "M1" and row["case_id"] in frozen["deterministic_case_ids"]
        assert row["physical_calls"] == (0 if mapped else 1)
        assert row["method"] == ("deterministic_source_mapping" if mapped else "llm")
        if mapped:
            assert row["latency_ms"] is None and row["physical_attempts"] == []
            assert row["raw_json_parse_status"] == "not_applicable"
            assert row["strict_schema_valid"] is None and row["correct"] is True
        else:
            assert row["strict_schema_valid"] is True
            payload = row["physical_attempts"][0]["payload"]
            assert payload["reasoning_effort"] == "none"
            assert payload["max_tokens"] == 4096 and "max_completion_tokens" not in payload
            assert (
                payload["response_format"]
                == frozen["request_contract"]["candidate_response_format"]
            )
            assert payload["messages"][0]["content"].startswith(
                frozen["request_contract"]["baseline_instruction"]
            )
    base, candidate = probe.policy_for_arm("M0"), probe.policy_for_arm("M1")
    assert {key for key in base if base[key] != candidate[key]} == {
        "GROUNDING_SOURCE_MAPPING_ENABLED"
    }


@pytest.mark.parametrize("kind", ["thinking", "fast"])
def test_frozen_full_api_options_match_protocol(monkeypatch, tmp_path, kind):
    from pathlib import Path

    from run_thinking_qa_probe import options_for_entry

    from scripts.control_call_options import FLAGS

    path = (
        "docs/specs/grounding-source-mapping/validation/thinking-qa-protocol-v1.json"
        if kind == "thinking"
        else "docs/specs/grounded-numeric-comparison/validation/formal-protocol-v1.json"
    )
    protocol = json.loads(Path(path).read_text())
    args = SimpleNamespace(output=tmp_path, protocol=Path(path))
    for entry in protocol["schedule"]["sequence"]:
        opts = options_for_entry(args, protocol, entry)
        assert opts.modes == [kind] and opts.concurrencies == [entry["configured_concurrency"]]
        assert opts.passes == 1 and opts.corpus == Path(path).resolve()
        expected = {
            **protocol["configuration"]["common_flags"],
            **protocol["configuration"]["arms"][entry["arm"]],
        }
        assert {env: getattr(opts, name) for name, env in FLAGS.items()} == {
            env: bool(expected.get(env, False)) for env in FLAGS.values()
        }
    assert sum(e["requests"] for e in protocol["schedule"]["sequence"]) == (
        36 if kind == "thinking" else 504
    )


@pytest.mark.parametrize("arm", ["I1", "I4"])
def test_intro_probe_freezes_same_mapping_and_correct_instruction(monkeypatch, arm):
    from pathlib import Path

    from run_judge_policy_probe import configure_instruction_for_arm, policy_for_arm

    from core.prompts.domain_profile import get_active_profile

    expected = json.loads(
        Path("docs/specs/judge-intro-rationale/validation/nli-protocol-v1.json").read_text()
    )
    policy = policy_for_arm(arm)
    for env in [
        "GROUNDING_SOURCE_MAPPING_ENABLED",
        "JUDGE_SINGLE_CONTRACT_ENABLED",
        "JUDGE_LLM_NO_THINK_ENABLED",
        "JUDGE_TOKEN_LIMIT_COMPAT_ENABLED",
    ]:
        assert policy[env] == "true"
    profile = get_active_profile()
    monkeypatch.setattr(profile, "prompts", dict(profile.prompts))
    configure_instruction_for_arm(arm)
    key = "baseline_instruction" if arm == "I1" else "candidate_instruction"
    assert profile.prompts["entail_single"] == expected["request_contract"][key]


@pytest.fixture(params=["E5", "E6"])
def frozen_e5(monkeypatch, request):
    from run_thinking_qa_probe import configure_frozen_arm

    import core.prompts.answer_language as language
    import core.retrieval.comparison as comparison
    import core.retrieval.numeric_comparison as numeric
    from core.prompts.domain_profile import get_active_profile

    monkeypatch.setattr(comparison, "_owned_attribute_clauses", comparison._owned_attribute_clauses)
    monkeypatch.setattr(numeric, "_owned_attribute_clauses", numeric._owned_attribute_clauses)
    monkeypatch.setattr(language, "_ENGLISH_MAIN", language._ENGLISH_MAIN)
    profile = get_active_profile()
    monkeypatch.setattr(profile, "prompts", dict(profile.prompts))
    configure_frozen_arm(request.param)
    return request.param


def test_frozen_e5_original_actual_payloads_and_weak_cases(monkeypatch, frozen_e5):
    from pathlib import Path

    from langchain_core.documents import Document
    from langchain_core.messages import AIMessage
    from langchain_openai import ChatOpenAI
    from run_thinking_qa_probe import options_for_entry

    import core.fast_mode as fast
    from core.retrieval.workflow import RetrievalWorkflow
    from scripts.control_call_options import policy_environment

    protocol_path = Path("docs/specs/fast-record-answer/validation/pilot-protocol-v1.json")
    protocol = json.loads(protocol_path.read_text())
    opts = options_for_entry(
        SimpleNamespace(protocol=protocol_path, output=Path("/tmp")),
        protocol,
        dict(protocol["schedule"]["sequence"][0], arm=frozen_e5),
    )
    for env, value in policy_environment(opts).items():
        monkeypatch.setenv(env, value)
    archive = json.loads(Path("tests/fixtures/record_answer_pilot_wires.json").read_text())
    recorded = archive["arms"][frozen_e5]
    wires = recorded["requests"]
    seen = []

    def response(request):
        seen.append(json.loads(request.content))
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            text='data: {"id":"test","model":"qwen3.5:9b","created":0,"choices":[{"index":0,"delta":{"role":"assistant","content":"fixture"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n',
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(response))
    llm = ChatOpenAI(
        model="qwen3.5:9b",
        base_url="http://127.0.0.1:11434/v1",
        api_key="test-only",
        http_async_client=client,
        max_tokens=4096,
        temperature=0,
        max_retries=0,
    )

    async def run():
        try:
            for case in protocol["cases"]:
                sources = recorded["sources_by_case"][case["id"]]
                matching = [
                    wire for wire in wires if case["query"] in wire["messages"][1]["content"]
                ]
                if frozen_e5 == "E5" and case["id"] in {
                    "fresh_v1_firmware_versions",
                    "fresh_v1_comparison_missing_attribute",
                }:
                    assert not matching
                    docs = [
                        Document(
                            page_content=protocol["corpus"][name],
                            metadata={"source": name, "rerank_probability": 0.9},
                        )
                        for name in case["sources"]
                    ]

                    class Retriever:
                        async def aretrieve(self, *args, **kwargs):
                            return docs

                    result = await RetrievalWorkflow(retriever=Retriever()).aretrieve(
                        case["query"], final_k=3, include_corrections=False
                    )
                    assert (
                        not result.should_generate
                        and result.diagnostics["facet_coverage"]["unknown"]
                    )
                    continue
                assert len(matching) == 1
                old = matching[0]
                text = old["messages"][1]["content"]
                context = text.split("上下文:\n", 1)[1].split("\n\n问题:", 1)[0]
                values = {
                    "question": case["query"],
                    "context": context,
                    "fast_kept_evidence": sources,
                }
                prompt, _ = fast._get_prompt(llm)
                from models.llm_models import bind_task_policy

                selected = bind_task_policy(llm, "fast", source=llm)
                async for _ in (prompt | selected).astream(values):
                    pass
                assert seen[-1] == old
        finally:
            await client.aclose()

    asyncio.run(run())
    assert len(seen) == (4 if frozen_e5 == "E5" else 6)


def test_qa_frozen_p1_has_exact_original_instruction(monkeypatch):
    from pathlib import Path

    from run_thinking_qa_probe import configure_frozen_arm

    from core.prompts.domain_profile import get_active_profile

    profile = get_active_profile()
    monkeypatch.setattr(profile, "prompts", dict(profile.prompts))
    configure_frozen_arm("I1")
    expected = json.loads(
        Path("docs/specs/judge-intro-rationale/validation/nli-protocol-v1.json").read_text()
    )
    assert profile.prompts["entail_single"] == expected["request_contract"]["baseline_instruction"]
