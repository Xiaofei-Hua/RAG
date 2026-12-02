"""Real serialized requests and policy-isolated judge cache regressions."""

import asyncio
import json

import httpx
import pytest


@pytest.fixture
def wire(monkeypatch):
    import models.llm_models as models
    from agent.eval.judge import _VerdictCache

    caches = []
    initialize = _VerdictCache.__init__

    def cache_init(cache, *args, **kwargs):
        initialize(cache, *args, **kwargs)
        caches.append(cache)

    monkeypatch.setattr(_VerdictCache, "__init__", cache_init)
    seen = []
    replies = []
    monkeypatch.setattr(models, "_llm_instance", None)
    monkeypatch.setattr(models, "_llm_cache", False)

    def response(request):
        body = json.loads(request.content)
        seen.append(body)
        status, text = replies.pop(0) if replies else (200, '{"supported":true}')
        if status != 200:
            return httpx.Response(status, json={"error": {"message": text}}, request=request)
        message = {"role": "assistant", "content": text}
        if body.get("tools"):
            message = {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call-retrieve",
                        "type": "function",
                        "function": {"name": "lookup", "arguments": '{"query":"压力"}'},
                    }
                ],
            }
        meta = {"id": "test", "created": 0, "model": body["model"]}
        if body.get("stream"):
            if message.get("tool_calls"):
                message["tool_calls"][0]["index"] = 0
            row = meta | {
                "object": "chat.completion.chunk",
                "choices": [
                    {
                        "index": 0,
                        "delta": message,
                        "finish_reason": "stop",
                    }
                ],
            }
            return httpx.Response(
                200,
                request=request,
                headers={"content-type": "text/event-stream"},
                text="data: " + json.dumps(row) + "\n\ndata: [DONE]\n\n",
            )
        return httpx.Response(
            200,
            request=request,
            json=meta
            | {
                "choices": [
                    {
                        "index": 0,
                        "message": message,
                        "finish_reason": "stop",
                    }
                ]
            },
        )

    def send(client, request, **kwargs):
        return response(request)

    async def asend(client, request, **kwargs):
        return response(request)

    monkeypatch.setattr(httpx.Client, "send", send)
    monkeypatch.setattr(httpx.AsyncClient, "send", asend)
    yield seen, replies
    for cache in caches:
        cache.close()


def make_model(factory, base="http://127.0.0.1:11434/v1"):
    from models.llm_models import LLMConfig, create_custom_llm, get_llm

    options = {
        "model_name": "qwen3.5:9b",
        "base_url": base,
        "api_key": "test-only",
        "max_tokens": 4096,
        "max_retries": 0,
    }
    return get_llm(LLMConfig(**options)) if factory == "get" else create_custom_llm(**options)


def invoke(model, mode):
    if mode == "invoke":
        return model.invoke("判断")
    if mode == "ainvoke":
        return asyncio.run(model.ainvoke("判断"))
    if mode == "stream":
        chunks = list(model.stream("判断"))
    else:

        async def collect():
            return [chunk async for chunk in model.astream("判断")]

        chunks = asyncio.run(collect())
    combined = chunks[0]
    for chunk in chunks[1:]:
        combined = combined + chunk if not isinstance(combined, dict) else chunk
    return combined


@pytest.mark.parametrize("factory", ["get", "custom"])
@pytest.mark.parametrize("mode", ["invoke", "ainvoke", "stream", "astream"])
@pytest.mark.parametrize("contract", ["plain", "json", "tool"])
def test_effective_limit_is_serialized_after_dynamic_binding(
    monkeypatch, wire, factory, mode, contract
):
    from models.llm_models import bind_task_policy

    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", "true")
    monkeypatch.setenv("FAST_LLM_NO_THINK_ENABLED", "true")
    source = make_model(factory)
    model = source
    if contract == "json":
        model = source.with_structured_output(method="json_mode")
    elif contract == "tool":
        model = source.bind_tools(
            [
                {
                    "type": "function",
                    "function": {
                        "name": "lookup",
                        "description": "查找资料",
                        "parameters": {
                            "type": "object",
                            "properties": {"query": {"type": "string"}},
                            "required": ["query"],
                        },
                    },
                }
            ]
        )
    model = bind_task_policy(model, "fast", source=source).bind(max_tokens=8)
    result = invoke(model, mode)
    assert len(wire[0]) == 1
    payload = wire[0][0]
    assert payload["max_tokens"] == 8 and "max_completion_tokens" not in payload
    assert payload["reasoning_effort"] == "none"
    if contract == "json":
        assert result["supported"] is True
        assert payload["response_format"] == {"type": "json_object"}
    elif contract == "tool":
        assert result.tool_calls[0]["name"] == "lookup"
    else:
        assert "supported" in result.content


@pytest.mark.parametrize("factory", ["get", "custom"])
def test_explicit_provider_limit_keeps_precedence(monkeypatch, wire, factory):
    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", "true")
    make_model(factory).bind(max_tokens=32, extra_body={"max_tokens": 11}).invoke("判断")
    assert wire[0][0]["max_tokens"] == 11
    assert "max_completion_tokens" not in wire[0][0]


@pytest.mark.parametrize(
    "enabled,base",
    [
        (False, "http://127.0.0.1:11434/v1"),
        (True, "https://example.test/v1"),
        (True, "http://127.0.0.1:8000/v1"),
    ],
)
def test_disabled_and_nonlocal_factories_keep_original_payload(monkeypatch, wire, enabled, base):
    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", str(enabled).lower())
    make_model("custom", base).invoke("判断")
    assert wire[0][0]["max_completion_tokens"] == 4096
    assert "max_tokens" not in wire[0][0]


def frozen_judge(monkeypatch, path, cap):
    import models.llm_models as models
    from agent.eval.judge import LLMJudge

    config = models.LLMConfig
    with monkeypatch.context() as context:
        context.setattr(
            models, "LLMConfig", lambda **kwargs: config(**(kwargs | {"max_tokens": cap}))
        )
        return LLMJudge(cache_path=str(path))


@pytest.mark.parametrize("asynchronous", [False, True])
def test_budget_and_policy_are_frozen_and_separate_cached_unknown(
    monkeypatch, wire, tmp_path, asynchronous
):
    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", "true")
    monkeypatch.setenv("JUDGE_LLM_NO_THINK_ENABLED", "true")
    small = frozen_judge(monkeypatch, tmp_path / "judge.db", 8)
    large = frozen_judge(monkeypatch, tmp_path / "judge.db", 4096)
    repeated = frozen_judge(monkeypatch, tmp_path / "judge.db", 4096)
    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", "false")
    monkeypatch.setenv("JUDGE_LLM_NO_THINK_ENABLED", "false")
    wire[1].extend([(200, '{"sup'), (200, '{"supported":true}')])

    def ask(judge):
        args = ("额定压力为9 MPa。", "额定压力为9 MPa。")
        return asyncio.run(judge.aentail(*args)) if asynchronous else judge.entail(*args)

    assert ask(small) is None
    assert ask(large).supported is True
    assert ask(repeated).supported is True
    assert [row["max_tokens"] for row in wire[0]] == [8, 4096]
    assert all(row["reasoning_effort"] == "none" for row in wire[0])
    assert small.model_name == large.model_name


@pytest.mark.parametrize("asynchronous", [False, True])
def test_judge_opt_in_400_has_no_extra_fallback(monkeypatch, wire, tmp_path, asynchronous):
    from agent.eval.judge import LLMJudge

    monkeypatch.setenv("JUDGE_LLM_NO_THINK_ENABLED", "true")
    wire[1].append((400, "unsupported option"))
    judge = LLMJudge(cache_path=str(tmp_path / "judge.db"))
    args = ("额定压力9 MPa。", "额定压力9 MPa。")
    result = asyncio.run(judge.aentail(*args)) if asynchronous else judge.entail(*args)
    assert result is None
    assert len(wire[0]) == 1
    assert wire[0][0]["reasoning_effort"] == "none"


@pytest.mark.parametrize(
    "flag",
    [
        "JUDGE_LLM_NO_THINK_ENABLED",
        "OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED",
        "JUDGE_TOKEN_LIMIT_COMPAT_ENABLED",
    ],
)
def test_policy_change_rechecks_same_prompt_then_reuses_own_cache(
    monkeypatch, wire, tmp_path, flag
):
    from agent.eval.judge import LLMJudge

    monkeypatch.setenv(flag, "false")
    path = str(tmp_path / "policy.db")
    original = LLMJudge(cache_path=path)
    assert original.entail("额定压力9 MPa。", "额定压力9 MPa。").supported is True
    monkeypatch.setenv(flag, "true")
    candidate = LLMJudge(cache_path=path)
    assert candidate.entail("额定压力9 MPa。", "额定压力9 MPa。").supported is True
    repeated = LLMJudge(cache_path=path)
    assert repeated.entail("额定压力9 MPa。", "额定压力9 MPa。").supported is True
    assert len(wire[0]) == 2


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("nonlocal_endpoint", [False, True])
def test_judge_only_budget_keeps_other_models_and_frozen_scope(
    monkeypatch, wire, tmp_path, asynchronous, nonlocal_endpoint
):
    import models.llm_models as models
    from agent.eval.judge import LLMJudge

    base = "https://example.test/v1" if nonlocal_endpoint else "http://127.0.0.1:11434/v1"
    monkeypatch.setattr(models, "OPENAI_BASE_URL", base)
    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", "false")
    monkeypatch.setenv("JUDGE_TOKEN_LIMIT_COMPAT_ENABLED", "true")
    monkeypatch.setenv("JUDGE_LLM_NO_THINK_ENABLED", "true")
    judge = LLMJudge(model_name="qwen3:14b", cache_path=str(tmp_path / "scoped.db"))
    monkeypatch.setenv("JUDGE_TOKEN_LIMIT_COMPAT_ENABLED", "false")
    monkeypatch.setenv("JUDGE_LLM_NO_THINK_ENABLED", "false")
    args = ("额定压力9 MPa。", "额定压力9 MPa。")
    result = asyncio.run(judge.aentail(*args)) if asynchronous else judge.entail(*args)
    assert result.supported is True
    invoke(make_model("get", base), "ainvoke" if asynchronous else "invoke")
    assert len(wire[0]) == 2
    judged, plain = wire[0]
    assert judged["model"] == "qwen3:14b"
    assert plain["max_completion_tokens"] == 4096 and "max_tokens" not in plain
    assert "reasoning_effort" not in plain
    if nonlocal_endpoint:
        assert judged["max_completion_tokens"] == 4096 and "max_tokens" not in judged
        assert "reasoning_effort" not in judged
    else:
        assert judged["max_tokens"] == 4096 and "max_completion_tokens" not in judged
        assert judged["reasoning_effort"] == "none"


@pytest.mark.parametrize("no_think", [False, True])
def test_global_and_judge_only_budgets_produce_same_judge_request(
    monkeypatch, wire, tmp_path, no_think
):
    from agent.eval.judge import LLMJudge

    monkeypatch.setenv("JUDGE_LLM_NO_THINK_ENABLED", str(no_think).lower())
    for index, (global_flag, scoped_flag) in enumerate([(True, False), (False, True)]):
        monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", str(global_flag).lower())
        monkeypatch.setenv("JUDGE_TOKEN_LIMIT_COMPAT_ENABLED", str(scoped_flag).lower())
        judge = LLMJudge(cache_path=str(tmp_path / f"same-{index}.db"))
        assert judge.entail("额定压力9 MPa。", "额定压力9 MPa。").supported is True
    assert len(wire[0]) == 2
    assert wire[0][0] == wire[0][1]


def test_single_entail_prompt_has_one_fenced_contract():
    from pathlib import Path

    from agent.eval.judge import LLMJudge

    golden = json.loads(
        (Path(__file__).parents[1] / "fixtures/entail_single_prompt.json").read_text()
    )
    prompt = LLMJudge._entail_prompt(golden["claim"], golden["context"], single_contract=True)
    assert prompt == golden["prompt"]
    assert "{claim}" not in prompt and "{context}" not in prompt and "entailed" not in prompt
    assert prompt.count(golden["claim"]) == 1
    legacy = LLMJudge._entail_prompt(golden["claim"], golden["context"])
    assert "entailed" in legacy and "{claim}" in legacy
    assert legacy == LLMJudge._entail_prompt(
        golden["claim"], golden["context"], single_contract=False
    )


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("local", [False, True])
def test_single_contract_is_local_frozen_and_preserves_other_options(
    monkeypatch, wire, tmp_path, asynchronous, local
):
    import models.llm_models as models
    from agent.eval.judge import LLMJudge

    monkeypatch.setattr(
        models,
        "OPENAI_BASE_URL",
        "http://127.0.0.1:11434/v1" if local else "https://example.test/v1",
    )
    monkeypatch.setenv("JUDGE_SINGLE_CONTRACT_ENABLED", "true")
    monkeypatch.setenv("JUDGE_TOKEN_LIMIT_COMPAT_ENABLED", "true")
    monkeypatch.setenv("JUDGE_LLM_NO_THINK_ENABLED", "true")
    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", "false")
    judge = LLMJudge(cache_path=str(tmp_path / "single.db"))
    monkeypatch.setenv("JUDGE_SINGLE_CONTRACT_ENABLED", "false")
    args = ("压力9 MPa", "压力9 MPa")
    result = asyncio.run(judge.aentail(*args)) if asynchronous else judge.entail(*args)
    assert result.supported is True
    assert len(wire[0]) == 1
    payload = wire[0][0]
    if local:
        fmt = payload["response_format"]
        assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True
        schema = fmt["json_schema"]["schema"]
        assert schema["properties"] == {
            "supported": {"type": "boolean"},
            "rationale": {"type": "string"},
        }
        assert set(schema["required"]) == {"supported", "rationale"}
        assert schema["additionalProperties"] is False
        assert payload["reasoning_effort"] == "none" and payload["max_tokens"] == 4096
        assert "entailed" not in payload["messages"][0]["content"]
    else:
        assert "response_format" not in payload
        assert "entailed" in payload["messages"][0]["content"]


@pytest.mark.parametrize("asynchronous", [False, True])
def test_single_binding_does_not_leak_to_batch_or_other_judge_calls(
    monkeypatch, wire, tmp_path, asynchronous
):
    from agent.eval.judge import LLMJudge

    monkeypatch.setenv("JUDGE_SINGLE_CONTRACT_ENABLED", "true")
    judge = LLMJudge(cache_path=str(tmp_path / "scope.db"))
    wire[1].extend(
        [
            (200, '{"supported":true,"rationale":"一致"}'),
            (200, '{"score":0.8}'),
            (200, '{"verdicts":[{"id":0,"supported":true},{"id":1,"supported":false}]}'),
        ]
    )
    if asynchronous:

        async def run():
            assert (await judge.aentail("甲压力9", "资料")).supported is True
            assert await judge._aask("其他指标")
            assert [v.supported for v in await judge.aentail_many(["甲", "乙"], "资料")] == [
                True,
                False,
            ]

        asyncio.run(run())
    else:
        assert judge.entail("甲压力9", "资料").supported is True
        assert judge._ask("其他指标")
        assert [v.supported for v in judge.entail_many(["甲", "乙"], "资料")] == [True, False]
    assert len(wire[0]) == 3
    assert ["response_format" in body for body in wire[0]] == [True, False, False]


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "failure",
    ["profile", "profile_escaped_claim", "profile_escaped_context", "binding", "http400", "json"],
)
def test_single_contract_failure_is_unknown_without_extra_repair(
    monkeypatch, wire, tmp_path, asynchronous, failure
):
    from types import SimpleNamespace
    from unittest.mock import Mock

    from agent.eval.judge import LLMJudge
    from agent.guardrails.grounding_guardrail import GroundingGuardrail
    from core.prompts.domain_profile import get_active_profile

    monkeypatch.setenv("JUDGE_SINGLE_CONTRACT_ENABLED", "true")
    judge = LLMJudge(cache_path=str(tmp_path / "failure.db"))
    if failure.startswith("profile"):
        value = {
            "profile": "{claim}",
            "profile_escaped_claim": "{{claim}}",
            "profile_escaped_context": "{{context}}",
        }[failure]
        monkeypatch.setitem(get_active_profile().prompts, "entail_single", value)
    elif failure == "binding":
        monkeypatch.setattr(
            judge, "_get_llm", lambda: SimpleNamespace(bind=Mock(side_effect=RuntimeError()))
        )
    else:
        wire[1].append((400, "unsupported schema") if failure == "http400" else (200, "garbled"))
    guard = GroundingGuardrail(judge=judge)
    result = (
        asyncio.run(guard.acheck("压力9 MPa。", ["压力9 MPa。"]))
        if asynchronous
        else guard.check("压力9 MPa。", ["压力9 MPa。"])
    )
    assert result.total == result.unknown == 1 and result.judged == 0
    assert result.faithfulness is None and result.degraded
    assert len(wire[0]) == (0 if failure.startswith("profile") or failure == "binding" else 1)


def test_single_response_format_uses_its_own_existing_cache_identity(monkeypatch, wire, tmp_path):
    from agent.eval.judge import _SINGLE_ENTAIL_FORMAT, LLMJudge

    judge = LLMJudge(cache_path=str(tmp_path / "format.db"))
    wire[1].extend([(200, '{"supported":false}'), (200, '{"supported":true,"rationale":"一致"}')])
    assert judge._ask("同一文本") == '{"supported":false}'
    formatted = judge._ask("同一文本", response_format=_SINGLE_ENTAIL_FORMAT)
    assert json.loads(formatted)["supported"] is True
    assert judge._ask("同一文本", response_format=_SINGLE_ENTAIL_FORMAT) == formatted
    assert judge._ask("同一文本") == '{"supported":false}'
    assert len(wire[0]) == 2


def test_batch_contract_prompt_has_one_fenced_golden():
    from pathlib import Path

    from agent.eval.judge import LLMJudge

    golden = json.loads(
        (Path(__file__).parents[1] / "fixtures/entail_batch_prompt.json").read_text()
    )
    prompt = LLMJudge._batch_entail_prompt(golden["claims"], golden["context"], batch_contract=True)
    assert prompt == golden["prompt"]
    assert "{claim}" not in prompt and "{context}" not in prompt and "entailed" not in prompt
    legacy = LLMJudge._batch_entail_prompt(golden["claims"], golden["context"])
    assert legacy == golden["legacy_prompt"]
    assert "entailed" in legacy and "{claim}" in legacy
    assert legacy == LLMJudge._batch_entail_prompt(
        golden["claims"], golden["context"], batch_contract=False
    )


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("local,enabled", [(True, True), (True, False), (False, True)])
def test_batch_contract_wire_is_local_frozen_and_one_call(
    monkeypatch, wire, tmp_path, asynchronous, local, enabled
):
    import models.llm_models as models
    from agent.eval.judge import LLMJudge

    monkeypatch.setattr(
        models,
        "OPENAI_BASE_URL",
        "http://127.0.0.1:11434/v1" if local else "https://example.test/v1",
    )
    monkeypatch.setenv("JUDGE_BATCH_CONTRACT_ENABLED", str(enabled).lower())
    monkeypatch.setenv("JUDGE_SINGLE_CONTRACT_ENABLED", "false")
    monkeypatch.setenv("JUDGE_LLM_NO_THINK_ENABLED", "true")
    monkeypatch.setenv("JUDGE_TOKEN_LIMIT_COMPAT_ENABLED", "true")
    judge = LLMJudge(cache_path=str(tmp_path / "batch.db"))
    monkeypatch.setenv("JUDGE_BATCH_CONTRACT_ENABLED", str(not enabled).lower())
    wire[1].append(
        (
            200,
            '{"verdicts":[{"id":1,"supported":false,"rationale":"不符"},'
            '{"id":0,"supported":true,"rationale":"一致"}]}',
        )
    )
    args = (["压力9 MPa", "压力12 MPa"], "压力9 MPa")
    result = asyncio.run(judge.aentail_many(*args)) if asynchronous else judge.entail_many(*args)
    assert [v.supported for v in result] == [True, False]
    assert [v.rationale for v in result] == (["一致", "不符"] if local and enabled else ["", ""])
    assert len(wire[0]) == 1
    payload = wire[0][0]
    assert ("response_format" in payload) is (local and enabled)
    if local and enabled:
        schema = payload["response_format"]["json_schema"]["schema"]
        item = schema["properties"]["verdicts"]["items"]
        assert set(item["required"]) == {"id", "supported", "rationale"}
        assert item["properties"] == {
            "id": {"type": "integer"},
            "supported": {"type": "boolean"},
            "rationale": {"type": "string"},
        }
        assert schema["additionalProperties"] is False and item["additionalProperties"] is False
        assert payload["reasoning_effort"] == "none" and payload["max_tokens"] == 4096
        assert "entailed" not in payload["messages"][0]["content"]


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("failure", ["profile", "binding", "http400", "json", "rationale"])
def test_batch_contract_failure_preserves_unknown_without_repair(
    monkeypatch, wire, tmp_path, asynchronous, failure
):
    from types import SimpleNamespace
    from unittest.mock import Mock

    from agent.eval.judge import LLMJudge
    from agent.guardrails.grounding_guardrail import GroundingGuardrail
    from core.prompts.domain_profile import get_active_profile

    monkeypatch.setenv("JUDGE_BATCH_CONTRACT_ENABLED", "true")
    judge = LLMJudge(cache_path=str(tmp_path / "batch-failure.db"))
    if failure == "profile":
        monkeypatch.setitem(get_active_profile().prompts, "entail_single", "{{claim}}")
    elif failure == "binding":
        monkeypatch.setattr(
            judge, "_get_llm", lambda: SimpleNamespace(bind=Mock(side_effect=RuntimeError()))
        )
    else:
        body = '{"verdicts":[{"id":0,"supported":true},{"id":1,"supported":true}]}'
        wire[1].append(
            (400, "unsupported schema")
            if failure == "http400"
            else (200, body if failure == "rationale" else "garbled")
        )
    guard = GroundingGuardrail(judge=judge, batch_size=4)
    args = ("压力9 MPa。温度20 C。", ["压力9 MPa。温度20 C。"])
    result = asyncio.run(guard.acheck(*args)) if asynchronous else guard.check(*args)
    assert result.total == result.unknown == 2 and result.judged == 0
    assert result.faithfulness is None and result.degraded
    assert len(wire[0]) == (0 if failure in {"profile", "binding"} else 1)


def test_batch_contract_position_parser_keeps_duplicates_and_bad_reasons_unknown():
    from agent.eval.judge import LLMJudge

    rows = [
        {"id": 2, "supported": False, "rationale": "不符"},
        {"id": 0, "supported": True, "rationale": "支持"},
        {"id": 1, "supported": True, "rationale": None},
        {"id": 0, "supported": True, "rationale": "重复"},
        {"id": True, "supported": True, "rationale": "非法"},
    ]
    result = LLMJudge._batch_verdicts(json.dumps({"verdicts": rows}), 4, require_rationale=True)
    assert [v.supported if v is not None else None for v in result] == [None, None, False, None]
    assert result[2].rationale == "不符"


def test_batch_contract_keeps_tail_single_and_other_metrics_unbound(monkeypatch, wire, tmp_path):
    from agent.eval.judge import LLMJudge

    monkeypatch.setenv("JUDGE_BATCH_CONTRACT_ENABLED", "true")
    monkeypatch.setenv("JUDGE_SINGLE_CONTRACT_ENABLED", "false")
    judge = LLMJudge(cache_path=str(tmp_path / "batch-scope.db"))
    wire[1].extend(
        [
            (
                200,
                '{"verdicts":[{"id":0,"supported":true,"rationale":"一致"},'
                '{"id":1,"supported":false,"rationale":"不符"}]}',
            ),
            (200, '{"supported":true}'),
            (200, '{"score":0.8}'),
        ]
    )
    assert judge.entail_many(["甲", "乙"], "资料")[0].supported
    assert judge.entail_many(["甲"], "资料")[0].supported
    assert judge._ask("其他指标")
    assert ["response_format" in p for p in wire[0]] == [True, False, False]


def test_single_entailment_reads_the_verdict_once(monkeypatch):
    from agent.eval import judge

    original = judge._extract_json
    reads = []

    def observe(text):
        reads.append(text)
        return original(text)

    monkeypatch.setattr(judge, "_extract_json", observe)
    answer = '{"supported":false,"rationale":"not present"}'
    assert judge.LLMJudge._entail_verdict(answer) == judge.JudgeVerdict(False, "not present")
    assert reads == [answer]
