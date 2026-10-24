from scripts.ollama_profile import native_request, timing_summary


def test_openai_replay_preserves_text_tools_options_and_reasoning():
    request = native_request(
        {
            "model": "qwen3:14b",
            "messages": [
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call-a",
                            "type": "function",
                            "function": {"name": "search", "arguments": '{"query":"a"}'},
                        }
                    ],
                },
                {"role": "tool", "tool_call_id": "call-a", "content": "evidence"},
            ],
            "temperature": 0,
            "max_tokens": 300,
            "stop": "END",
            "reasoning_effort": "none",
            "response_format": {
                "type": "json_schema",
                "json_schema": {"schema": {"type": "object"}},
            },
        }
    )
    assert request["think"] is False
    assert request["stream"] is False
    assert request["options"] == {
        "temperature": 0,
        "top_p": 1.0,
        "num_predict": 300,
        "stop": ["END"],
    }
    assert request["messages"][0]["tool_calls"][0]["function"]["arguments"] == {"query": "a"}
    assert request["messages"][1]["tool_name"] == "search"
    assert request["format"] == {"type": "object"}


def test_timings_keep_missing_cache_and_components_unknown():
    measured = timing_summary(
        {
            "total_duration": 10_000_000,
            "load_duration": 1_000_000,
            "prompt_eval_duration": 2_000_000,
            "eval_duration": 6_000_000,
            "prompt_eval_count": 100,
            "eval_count": 12,
        },
        wall_ms=12,
    )
    assert measured["residual_ms"] == 1
    assert measured["client_overhead_ms"] == 2
    assert measured["cached_tokens"] is None
    assert measured["decode_tokens_per_second"] == 2000
    missing = timing_summary({}, wall_ms=12)
    assert missing["total_ms"] is None
    assert missing["residual_ms"] is None
