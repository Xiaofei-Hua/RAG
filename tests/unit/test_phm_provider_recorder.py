from scripts.phm_system_eval.recorder import usage_evidence


def test_missing_usage_is_unknown_and_cached_input_is_not_subtracted():
    assert usage_evidence(b'data: {"choices":[]}\n\ndata: [DONE]\n\n')["input_tokens"] is None
    body = b'data: {"usage":{"prompt_tokens":60000,"completion_tokens":100,"total_tokens":60100,"prompt_tokens_details":{"cached_tokens":55000}}}\n\ndata: [DONE]\n\n'
    result = usage_evidence(body)
    assert result["input_tokens"] == 60000
    assert result["cached_input_tokens"] == 55000
    assert result["output_tokens"] == 100
    assert result["usage_available"] is True


def test_invalid_counts_and_partial_stream_are_not_valid_usage():
    body = b'data: {"usage":{"prompt_tokens":true,"completion_tokens":-1}}\n\n'
    result = usage_evidence(body)
    assert result["input_tokens"] is None and result["output_tokens"] is None
    assert result["stream_done"] is False
