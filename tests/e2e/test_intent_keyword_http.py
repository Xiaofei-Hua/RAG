import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from core.intent.classifier import IntentClassifier, IntentResult, IntentType


@pytest.mark.parametrize("streaming", [False, True])
def test_real_keyword_classifier_does_not_bypass_retrieval(
    client, fake_llm, monkeypatch, streaming
):
    classify = AsyncMock(return_value=IntentResult(intent=IntentType.RAG_QUERY, confidence=0.95))
    classifier = IntentClassifier(fake_llm)
    classifier._chain = SimpleNamespace(ainvoke=classify)
    monkeypatch.setattr("core.intent.classifier.get_intent_classifier", lambda: classifier)
    response = client.post(
        "/api/chat/stream" if streaming else "/api/chat",
        json={"message": "Which handbook describes Git merge conflicts?", "mode": "thinking"},
    )
    assert response.status_code == 200
    assert classify.await_count == 1
    if streaming:
        events = [
            json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
        ]
        body = next(event for event in events if event["type"] == "done")
    else:
        body = response.json()
    assert body["metadata"]["route"] == "rag"
    assert body["sources"][0]["source"] == "git_guide"
