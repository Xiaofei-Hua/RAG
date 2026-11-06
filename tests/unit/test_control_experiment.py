from types import SimpleNamespace


def test_experiment_flags_are_independent_and_defaults_stay_off():
    from scripts.control_call_options import policy_environment

    assert set(policy_environment(SimpleNamespace()).values()) == {"false"}
    for attribute, key in [
        ("query_planning", "RAG_QUERY_PLANNING_ENABLED"),
        ("control_no_think", "CONTROL_LLM_NO_THINK_ENABLED"),
        ("fast_no_think", "FAST_LLM_NO_THINK_ENABLED"),
        ("fast_citation_prompt", "FAST_CITATION_PROMPT_ENABLED"),
        ("supported_comparison_selection", "RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED"),
        ("supported_comparison_grade", "GRADE_SUPPORTED_COMPARISON_ENABLED"),
        ("deep_comparison_plan", "DEEP_COMPARISON_PLAN_ENABLED"),
        ("token_limit_compat", "OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED"),
    ]:
        settings = policy_environment(SimpleNamespace(**{attribute: True}))
        assert settings[key] == "true"
        assert list(settings.values()).count("true") == 1


def test_stream_measurement_preserves_receipt_session_and_checked_body():
    import asyncio
    import json

    import httpx

    from scripts.load_test import run_one

    def handler(request):
        assert json.loads(request.content)["session_id"] == "receipt-session"
        events = [
            {"type": "status", "message": "仍在检查"},
            {"type": "token", "content": "受检正文"},
            {"type": "done", "full_response": "受检正文", "metadata": {"route": "rag"}},
        ]
        return httpx.Response(200, text="".join("data: " + json.dumps(e) + "\n\n" for e in events))

    async def measure():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await run_one(
                client,
                asyncio.Semaphore(1),
                "http://test/chat/stream",
                "问题",
                "thinking",
                session_id="receipt-session",
            )

    sample = asyncio.run(measure())
    assert sample.ok and sample.answer == "受检正文"
    assert sample.ttft_ms is not None and sample.ttft_ms <= sample.latency_ms
    assert sample.token_events == 1


def test_probe_counts_attempts_without_responses_and_ignores_unparseable_capture():
    import httpx
    import pytest

    from scripts.run_control_call_probe import capture_hooks

    attempts = []

    def handler(request):
        if request.url.path == "/timeout":
            raise httpx.ReadTimeout("unavailable", request=request)
        return httpx.Response(502, text="not JSON")

    with httpx.Client(
        transport=httpx.MockTransport(handler), event_hooks=capture_hooks(attempts)
    ) as client:
        with pytest.raises(httpx.ReadTimeout):
            client.post("http://test/timeout", json={"model": "test"})
        response = client.post("http://test/invalid", json={"model": "test"})
        assert response.status_code == 502
    assert len(attempts) == 2
    assert attempts[0]["status"] is None
    assert attempts[0]["response"] is None
    assert attempts[1]["status"] == 502
    assert attempts[1]["response"] is None


def test_failed_attempts_cannot_disappear_from_latency_summary():
    from scripts.control_call_options import observed_latency_summary

    report = observed_latency_summary([(True, 100, 80), (False, 60000, None)])
    assert report["attempts"] == 2 and report["failed"] == 1
    assert report["latency_all_observed_ms"]["p95"] == 60000
    assert report["checked_body_observed"] == 1 and report["checked_body_missing"] == 1
    assert report["first_checked_body_ms"]["p95"] == 80


def test_fast_benchmark_uses_own_runtime_and_matching_retrieval_budget(monkeypatch, tmp_path):
    import asyncio

    import pytest

    import scripts.run_acceptance as acceptance

    class BeforeServerStart(Exception):
        pass

    def inspect_start(command, **kwargs):
        assert command[2] == "scripts.acceptance_runtime"
        assert kwargs["env"]["RETRIEVAL_CANDIDATE_FUNNEL_ENABLED"] == "false"
        assert kwargs["env"]["FAST_LLM_NO_THINK_ENABLED"] == "true"
        assert kwargs["env"]["OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED"] == "false"
        raise BeforeServerStart

    monkeypatch.setattr(acceptance.subprocess, "Popen", inspect_start)
    args = SimpleNamespace(
        model="test",
        embedding="test",
        reranker="test",
        control_call_experiment=True,
        fast_no_think=True,
    )
    with pytest.raises(BeforeServerStart):
        asyncio.run(acceptance.measure_scenario(args, tmp_path, "fast", 4))
