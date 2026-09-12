import json

import httpx
from fastapi.testclient import TestClient

from scripts.phm_system_eval.recorder import create_recorder


def test_recorder_forwards_real_body_and_keeps_missing_usage_null(tmp_path):
    calls = []

    def upstream(request):
        calls.append(request)
        return httpx.Response(
            200,
            content=b'data: {"choices":[]}\n\ndata: [DONE]\n\n',
            headers={"content-type": "text/event-stream"},
        )

    app = create_recorder(
        tmp_path / "records",
        "http://127.0.0.1:11434",
        "fixture:9b",
        transport=httpx.MockTransport(upstream),
        count_tokens=len,
    )
    payload = {
        "model": "fixture:9b",
        "messages": [{"role": "user", "content": "synthetic history"}],
        "stream": True,
    }
    with TestClient(app) as client:
        result = client.post(
            "/v1/chat/completions",
            json=payload,
            headers={"x-session-id": "ses_fixture", "authorization": "sentinel"},
        )
        assert result.status_code == 200
    assert json.loads(calls[0].content) == payload
    assert "authorization" not in calls[0].headers
    record = json.loads(next((tmp_path / "records").glob("*/record.json")).read_text())
    assert record["session_id"] == "ses_fixture"
    assert record["input_tokens"] is None
    assert record["request_json_tokens_estimated"] > 0
    assert record["status"] == "completed"
    assert "sentinel" not in "".join(
        p.read_text() for p in (tmp_path / "records").rglob("*") if p.is_file()
    )


def test_wrong_model_and_recorder_size_limit_never_reach_upstream(tmp_path):
    def upstream(request):
        raise AssertionError("rejected request reached upstream")

    app = create_recorder(
        tmp_path / "records",
        "http://127.0.0.1:11434",
        "fixture:9b",
        transport=httpx.MockTransport(upstream),
        max_request_bytes=256,
    )
    with TestClient(app) as client:
        assert client.post("/v1/chat/completions", json={"model": "other:9b"}).status_code == 400
        assert client.post("/v1/chat/completions", content=b"x" * 257).status_code == 413
        assert client.get("/arbitrary").status_code == 404
