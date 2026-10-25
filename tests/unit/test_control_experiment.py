from types import SimpleNamespace


def test_experiment_flags_are_independent_and_defaults_stay_off():
    from scripts.control_call_options import policy_environment

    assert set(policy_environment(SimpleNamespace()).values()) == {"false"}
    for attribute, key in [
        ("query_planning", "RAG_QUERY_PLANNING_ENABLED"),
        ("control_no_think", "CONTROL_LLM_NO_THINK_ENABLED"),
        ("fast_no_think", "FAST_LLM_NO_THINK_ENABLED"),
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
