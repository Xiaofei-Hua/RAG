import asyncio
import json

import httpx
import pytest
from langchain_openai import ChatOpenAI

from core import request_budget as work


@pytest.fixture
def model_factory():
    clients = []

    def make(handler, base_url="http://127.0.0.1:11434/v1", model_name="qwen3:14b", cls=ChatOpenAI):
        transport = httpx.MockTransport(handler)
        sync = httpx.Client(transport=transport)
        asynchronous = httpx.AsyncClient(transport=transport)
        clients.extend([sync, asynchronous])
        return cls(
            model=model_name,
            api_key="test-only",
            base_url=base_url,
            max_tokens=4096,
            max_retries=0,
            http_client=sync,
            http_async_client=asynchronous,
        )

    yield make
    for client in clients:
        if isinstance(client, httpx.AsyncClient):
            asyncio.run(client.aclose())
        else:
            client.close()


def completion(request):
    payload = json.loads(request.content)
    content = '{"intent":"rag_query","confidence":0.9,"binary_score":"yes"}'
    if payload.get("stream"):
        rows = [
            {"choices": [{"index": 0, "delta": {"role": "assistant", "content": content}}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        ]
        metadata = {
            "id": "test",
            "model": "qwen3:14b",
            "object": "chat.completion.chunk",
            "created": 0,
        }
        text = "".join("data: " + json.dumps(metadata | row) + "\n\n" for row in rows)
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, text=text + "data: [DONE]\n\n"
        )
    return httpx.Response(
        200,
        json={
            "id": "test-response",
            "model": "qwen3:14b",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
        },
    )


def call(runnable, mode):
    if mode == "invoke":
        return runnable.invoke("判断相关性")
    if mode == "ainvoke":
        return asyncio.run(runnable.ainvoke("判断相关性"))
    if mode == "stream":
        chunks = list(runnable.stream("判断相关性"))
    else:

        async def collect():
            return [value async for value in runnable.astream("判断相关性")]

        chunks = asyncio.run(collect())
    if isinstance(chunks[-1], dict):
        return chunks[-1]
    combined = chunks[0]
    for chunk in chunks[1:]:
        combined += chunk
    return combined


def policy(model, purpose, structured=True):
    from models.llm_models import bind_task_policy

    base = model.with_structured_output(method="json_mode") if structured else model
    return bind_task_policy(base, purpose, source=model)


@pytest.mark.parametrize("purpose", ["intent", "grade", "fast", "planning", "judge"])
@pytest.mark.parametrize("mode", ["invoke", "ainvoke", "stream", "astream"])
def test_purpose_options_reach_actual_structured_http(monkeypatch, model_factory, purpose, mode):
    monkeypatch.setenv("CONTROL_LLM_NO_THINK_ENABLED", "true")
    monkeypatch.setenv("FAST_LLM_NO_THINK_ENABLED", "true")
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return completion(request)

    model = model_factory(handler)
    assert call(policy(model, purpose), mode)["binary_score"] == "yes"
    assert seen[0]["response_format"] == {"type": "json_object"}
    assert seen[0].get("reasoning_effort") == (
        "none" if purpose in {"intent", "grade", "fast"} else None
    )
    assert "max_tokens" not in seen[0]
    assert model.reasoning_effort is None
    assert model.max_tokens == 4096


def test_token_compatibility_is_an_independent_factor(monkeypatch, model_factory):
    monkeypatch.setenv("CONTROL_LLM_NO_THINK_ENABLED", "false")
    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", "true")
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return completion(request)

    model = model_factory(handler)
    call(policy(model, "grade"), "invoke")
    assert seen[0]["max_tokens"] == seen[0]["max_completion_tokens"] == 4096
    assert "reasoning_effort" not in seen[0]
    assert model.extra_body is None


@pytest.mark.parametrize("mode", ["invoke", "astream"])
@pytest.mark.parametrize(
    "engine,endpoint,expected",
    [
        ("llama_cpp", "http://127.0.0.1:18090/v1", "none"),
        ("", "http://127.0.0.1:18090/v1", None),
        ("llama_cpp", "http://127.0.0.1:18091/v1", None),
        ("llama_cpp", "https://provider.example/v1", None),
    ],
)
def test_configured_llamacpp_use_preserves_structured_response(
    monkeypatch, model_factory, mode, engine, endpoint, expected
):
    from models.llm_models import LLMConfig, _model_class

    monkeypatch.setenv("LLM_INFERENCE_ENGINE", engine)
    monkeypatch.setenv("OPENAI_BASE_URL", "http://127.0.0.1:18090/v1")
    monkeypatch.setenv("CONTROL_LLM_NO_THINK_ENABLED", "true")
    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", "true")
    payloads = []

    def handler(request):
        payloads.append(json.loads(request.content))
        return completion(request)

    model = model_factory(
        handler, base_url=endpoint, cls=_model_class(LLMConfig(base_url=endpoint))
    )
    assert call(policy(model, "grade"), mode)["binary_score"] == "yes"
    assert len(payloads) == 1
    assert payloads[0].get("reasoning_effort") == expected
    assert payloads[0]["response_format"] == {"type": "json_object"}
    assert payloads[0]["max_completion_tokens"] == 4096
    assert "max_tokens" not in payloads[0]


def test_llamacpp_judge_verdicts_are_scoped_to_engine(monkeypatch, tmp_path):
    from agent.eval.judge import LLMJudge
    from models import llm_models

    endpoint = "http://127.0.0.1:18090/v1"
    monkeypatch.setenv("OPENAI_BASE_URL", endpoint)
    monkeypatch.setattr(llm_models, "OPENAI_BASE_URL", endpoint)
    monkeypatch.setenv("JUDGE_SINGLE_CONTRACT_ENABLED", "true")
    args = {"model_name": "same-weights", "cache_path": str(tmp_path / "judge.db")}
    monkeypatch.delenv("LLM_INFERENCE_ENGINE", raising=False)
    previous = LLMJudge(**args)
    monkeypatch.setenv("LLM_INFERENCE_ENGINE", "llama_cpp")
    incoming = LLMJudge(**args)
    try:
        assert incoming._single_contract and not previous._single_contract
        assert incoming._cache_model_name != previous._cache_model_name
    finally:
        previous.close()
        incoming.close()


def test_alternate_ollama_selects_native_budget_and_isolates_verdicts(monkeypatch, tmp_path):
    from agent.eval.judge import LLMJudge
    from models import llm_models
    from models.inference_engine import local_inference_engine

    endpoints = [f"http://127.0.0.1:{port}/v1" for port in (11434, 18090, 18091)]
    monkeypatch.setenv("LLM_INFERENCE_ENGINE", "ollama")
    monkeypatch.setenv("JUDGE_SINGLE_CONTRACT_ENABLED", "true")
    monkeypatch.setenv("JUDGE_TOKEN_LIMIT_COMPAT_ENABLED", "true")
    cache_names = []
    for endpoint in endpoints:
        monkeypatch.setenv("OPENAI_BASE_URL", endpoint)
        monkeypatch.setattr(llm_models, "OPENAI_BASE_URL", endpoint)
        judge = LLMJudge(model_name="same-weights", cache_path=str(tmp_path / "judge.db"))
        try:
            assert local_inference_engine(endpoint) == "ollama"
            assert judge._single_contract
            assert llm_models._model_class(judge._model_config) is llm_models._OllamaChatOpenAI
            cache_names.append(judge._cache_model_name)
        finally:
            judge.close()
    assert len(set(cache_names)) == 3
    assert local_inference_engine(endpoints[1]) is None


@pytest.mark.parametrize("mode", ["invoke", "ainvoke", "stream", "astream"])
@pytest.mark.parametrize("structured", [True, False])
def test_unsupported_options_fall_back_once_with_same_output_contract(
    monkeypatch, model_factory, mode, structured
):
    monkeypatch.setenv("CONTROL_LLM_NO_THINK_ENABLED", "true")
    seen = []

    def handler(request):
        payload = json.loads(request.content)
        seen.append(payload)
        if "reasoning_effort" in payload:
            return httpx.Response(400, json={"error": {"message": "unsupported option"}})
        return completion(request)

    result = call(policy(model_factory(handler), "grade", structured), mode)
    assert result["binary_score"] == "yes" if structured else "yes" in result.content
    assert len(seen) == 2
    assert "reasoning_effort" not in seen[1]
    assert seen[1].get("response_format") == seen[0].get("response_format")


@pytest.mark.parametrize("mode", ["invoke", "ainvoke", "astream"])
def test_expired_budget_prevents_fallback_http(monkeypatch, model_factory, mode):
    monkeypatch.setenv("CONTROL_LLM_NO_THINK_ENABLED", "true")
    now = [0.0]
    budget = work.RequestBudget(timeout=1, clock=lambda: now[0])
    monkeypatch.setattr(work, "current_budget", lambda: budget)
    seen = []

    def handler(request):
        seen.append(request)
        now[0] = 2.0
        return httpx.Response(400, json={"error": {"message": "unsupported option"}})

    with pytest.raises(work.BudgetExceeded):
        call(policy(model_factory(handler), "grade"), mode)
    assert len(seen) == 1


def test_other_endpoints_and_disabled_policies_preserve_original(monkeypatch, model_factory):
    monkeypatch.setenv("CONTROL_LLM_NO_THINK_ENABLED", "false")
    from models.llm_models import bind_task_policy

    model = model_factory(completion)
    assert bind_task_policy(model, "grade", source=model) is model
    monkeypatch.setenv("CONTROL_LLM_NO_THINK_ENABLED", "true")
    other = model_factory(completion, "https://example.invalid/v1")
    assert bind_task_policy(other, "grade", source=other) is other


@pytest.mark.parametrize("model_name", ["qwen3:14b", "qwen3.5:9b"])
@pytest.mark.parametrize("asynchronous", [False, True])
def test_actual_intent_and_grade_chains_keep_policy(
    monkeypatch, model_factory, asynchronous, model_name
):
    from agent.skills.grade.skill import GradeSkill
    from core.intent.classifier import IntentClassifier

    monkeypatch.setenv("CONTROL_LLM_NO_THINK_ENABLED", "true")
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return completion(request)

    model = model_factory(handler, model_name=model_name)
    classifier = IntentClassifier(model)
    result = (
        asyncio.run(classifier.aclassify("青岚模块额定电压"))
        if asynchronous
        else classifier.classify("青岚模块额定电压")
    )
    assert result.intent.value == "rag_query"
    chain = GradeSkill(llm=model).chain
    payload = {"question": "青岚模块额定电压", "context": "额定电压24V"}
    result = asyncio.run(chain.ainvoke(payload)) if asynchronous else chain.invoke(payload)
    assert result["binary_score"] == "yes"
    assert all(row["model"] == model_name for row in seen)
    assert len(seen) == 2
    assert all(body.get("reasoning_effort") == "none" for body in seen)


@pytest.mark.parametrize("asynchronous", [False, True])
def test_failed_legacy_attempt_keeps_intent_and_grade_unavailable(
    monkeypatch, model_factory, asynchronous
):
    from agent.skills.grade.skill import GradeSkill, GradeSkillConfig
    from core.intent.classifier import IntentClassifier, IntentClassifierConfig

    monkeypatch.setenv("CONTROL_LLM_NO_THINK_ENABLED", "true")
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(400, json={"error": {"message": "rejected"}})

    model = model_factory(handler)
    classifier = IntentClassifier(model, IntentClassifierConfig(max_retries=0))
    result = (
        asyncio.run(classifier.aclassify("青岚模块额定电压"))
        if asynchronous
        else classifier.classify("青岚模块额定电压")
    )
    assert result.confidence is None and result.force_rag
    grade = GradeSkill(llm=model, config=GradeSkillConfig(max_retries=0))
    verdict = (
        asyncio.run(grade._agrade("电压", "24V")) if asynchronous else grade._grade("电压", "24V")
    )
    assert verdict is None
    assert len(seen) == 4


def test_cancellation_never_starts_legacy_attempt(monkeypatch, model_factory):
    monkeypatch.setenv("CONTROL_LLM_NO_THINK_ENABLED", "true")
    seen = []

    async def cancel_request():
        started = asyncio.Event()

        async def handler(request):
            seen.append(request)
            started.set()
            await asyncio.Event().wait()

        task = asyncio.create_task(policy(model_factory(handler), "grade").ainvoke("判断相关性"))
        await asyncio.wait_for(started.wait(), 5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 5)

    asyncio.run(cancel_request())
    assert len(seen) == 1


def test_failed_quality_candidates_remain_opt_in(monkeypatch, model_factory):
    from models.llm_models import bind_task_policy

    for key in (
        "CONTROL_LLM_NO_THINK_ENABLED",
        "FAST_LLM_NO_THINK_ENABLED",
        "OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED",
    ):
        monkeypatch.delenv(key, raising=False)
    model = model_factory(completion)
    for purpose in ("intent", "grade", "fast"):
        assert bind_task_policy(model, purpose, source=model) is model


@pytest.mark.parametrize("asynchronous", [False, True])
def test_empty_content_with_reasoning_keeps_intent_unknown(
    monkeypatch, model_factory, asynchronous
):
    from core.intent.classifier import IntentClassifier, IntentClassifierConfig

    monkeypatch.setenv("CONTROL_LLM_NO_THINK_ENABLED", "false")
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "id": "empty-final",
                "model": "qwen3.5:9b",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "", "reasoning": "仍在分析"},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    classifier = IntentClassifier(
        model_factory(handler, model_name="qwen3.5:9b"),
        IntentClassifierConfig(max_retries=0),
    )
    result = (
        asyncio.run(classifier.aclassify("青岚模块额定电压"))
        if asynchronous
        else classifier.classify("青岚模块额定电压")
    )
    assert result.confidence is None
    assert result.force_rag is True
    assert len(seen) == 1


@pytest.mark.parametrize("purpose", ["agent", "rewrite"])
def test_personal_control_uses_local_decoding_without_changing_default(
    monkeypatch, model_factory, purpose
):
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return completion(request)

    model = model_factory(handler)
    for setting in ("false", "true"):
        monkeypatch.setenv("PERSONAL_RAG_CONTROL_ENABLED", setting)
        call(policy(model, purpose, structured=False), "ainvoke")
    assert [row.get("reasoning_effort") for row in seen] == [None, "none"]


def test_personal_control_respects_custom_profile(monkeypatch, model_factory):
    from dataclasses import replace

    from core.prompts.domain_profile import DomainProfile

    monkeypatch.setenv("PERSONAL_RAG_CONTROL_ENABLED", "true")
    monkeypatch.setattr(
        "core.prompts.domain_profile.get_active_profile",
        lambda: replace(DomainProfile.general(), name="private"),
    )
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return completion(request)

    call(policy(model_factory(handler), "agent", structured=False), "invoke")
    assert "reasoning_effort" not in seen[0]
