from __future__ import annotations


def body(**changes):
    return {
        "question": "设备 A12 的维护周期？",
        "corrected_answer": "每 60 天维护一次。",
        "session_id": "correction-e2e",
        "message_id": "answer-1",
        **changes,
    }


def test_pending_auth_approval_edit_disable_and_history(client, monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "test-correction-key")
    pending = client.post("/api/feedback/corrections", json=body()).json()
    assert pending["status"] == "pending"
    assert client.post("/api/feedback/corrections/publish", json=body()).status_code == 401
    headers = {"X-Admin-Key": "test-correction-key"}
    url = "/api/feedback/corrections/" + pending["id"]
    approved = client.patch(url, headers=headers, json={"expected_revision": 1, "status": "active"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "active"
    stale = client.patch(url, headers=headers, json={"expected_revision": 1, "status": "disabled"})
    assert stale.status_code == 409
    edited = client.patch(
        url,
        headers=headers,
        json={"expected_revision": 2, "corrected_answer": "每 90 天维护一次。"},
    )
    assert edited.json()["revision"] == 3
    assert (
        client.patch(
            url, headers=headers, json={"expected_revision": 3, "status": "disabled"}
        ).json()["status"]
        == "disabled"
    )
    assert len(client.get(url + "/history", headers=headers).json()["history"]) == 4


def test_correction_after_thumbs_down_and_duplicate(client):
    assert (
        client.post(
            "/api/feedback",
            json={
                "session_id": "correction-e2e",
                "message_id": "answer-1",
                "feedback_type": "THUMBS_DOWN",
            },
        ).status_code
        == 200
    )
    first = client.post("/api/feedback/corrections", json=body())
    second = client.post("/api/feedback/corrections", json=body())
    assert first.status_code == 200
    assert first.json()["id"] == second.json()["id"]


def test_empty_rejected_pii_redacted_and_state_cannot_be_forged(client):
    assert (
        client.post("/api/feedback/corrections", json=body(corrected_answer=" ")).status_code == 422
    )
    assert client.post("/api/feedback/corrections", json=body(status="active")).status_code == 422
    result = client.post(
        "/api/feedback/corrections", json=body(corrected_answer="请联系 user@example.com")
    )
    assert result.status_code == 200
    assert "user@example.com" not in result.text


def test_write_failure_is_explicit(client, monkeypatch):
    import agent.feedback.corrections as corrections

    def unavailable():
        raise OSError("private failure")

    monkeypatch.setattr(corrections, "get_correction_store", unavailable)
    response = client.post("/api/feedback/corrections", json=body())
    assert response.status_code == 503
    assert "private failure" not in response.text


def test_legacy_correction_sanitized_before_persistence(client):
    from agent.feedback.collector import get_feedback_collector

    response = client.post(
        "/api/feedback",
        json={**body(corrected_answer="联系 user@example.com"), "feedback_type": "CORRECTION"},
    )
    assert response.status_code == 200
    assert (
        "user@example.com"
        not in get_feedback_collector().get_feedback("correction-e2e")[0].corrected_answer
    )


def test_legacy_canonical_origin_limits_checked_before_writing(client, monkeypatch):
    from types import SimpleNamespace

    from agent.feedback.collector import get_feedback_collector

    record = SimpleNamespace(
        session_id="correction-e2e", message_id="answer-1", query="问题", answer="长" * 6001
    )
    monkeypatch.setattr(
        "agent.eval.inference_store.get_inference_store",
        lambda: SimpleNamespace(get_by_message=lambda _message: record),
    )
    response = client.post("/api/feedback", json={**body(), "feedback_type": "CORRECTION"})
    assert response.status_code == 422
    assert get_feedback_collector().get_feedback("correction-e2e") == []


def test_new_correction_preserves_feedback_flywheel_once(client, monkeypatch):
    from unittest.mock import Mock

    from agent.feedback.collector import get_feedback_collector

    trigger = Mock()
    monkeypatch.setattr("agent.eval.flywheel.on_negative_feedback", trigger)
    for _ in range(2):
        response = client.post(
            "/api/feedback/corrections", json=body(corrected_answer="联系 user@example.com")
        )
        assert response.status_code == 200
    trigger.assert_called_once()
    assert "user@example.com" not in str(trigger.call_args)
    assert len(get_feedback_collector().get_feedback("correction-e2e")) == 1


def test_auxiliary_feedback_failure_does_not_lose_saved_correction(client, monkeypatch):
    from unittest.mock import Mock

    monkeypatch.setattr(
        "agent.feedback.collector.get_feedback_collector", Mock(side_effect=OSError("private"))
    )
    response = client.post("/api/feedback/corrections", json=body())
    assert response.status_code == 200
    assert response.json()["status"] == "pending"


def test_correction_does_not_consume_the_vote_channel(client):
    from agent.feedback.collector import get_feedback_collector

    client.post("/api/feedback/corrections", json=body())
    client.post(
        "/api/feedback",
        json={
            "session_id": "correction-e2e",
            "message_id": "answer-1",
            "feedback_type": "THUMBS_UP",
        },
    )
    assert {
        entry.feedback_type.value
        for entry in get_feedback_collector().get_feedback("correction-e2e")
    } == {"correction", "thumbs_up"}


def test_legacy_feedback_and_proposal_share_one_resolved_origin(client, monkeypatch):
    from unittest.mock import Mock

    from agent.feedback.collector import get_feedback_collector
    from agent.feedback.corrections import get_correction_store
    from api.routers import corrections

    origin = Mock(
        side_effect=lambda data: {
            **data,
            "question": "original question",
            "original_answer": "original answer",
        }
    )
    monkeypatch.setattr(corrections, "resolve_origin", origin)
    monkeypatch.setattr("agent.eval.flywheel.on_negative_feedback", Mock())
    response = client.post("/api/feedback", json=body(feedback_type="correction"))
    assert response.status_code == 200
    origin.assert_called_once()
    assert (
        get_feedback_collector().get_feedback("correction-e2e")[0].original_answer
        == "original answer"
    )
    saved = get_correction_store().list(profile="general")["items"][0]
    assert (
        saved["question"] == "original question" and saved["original_answer"] == "original answer"
    )
