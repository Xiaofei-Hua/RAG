import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from langchain_core.documents import Document

from core.fast_mode import fast_generate_async as real_fast_generate
from core.intent.classifier import IntentResult, IntentType
from core.retrieval.workflow import RetrievalWorkflow


@pytest.mark.parametrize("oversize,streaming", [(False, False), (True, False), (True, True)])
def test_fast_chat_uses_the_only_answer_that_fits(client, monkeypatch, oversize, streaming):
    import core.fast_mode as fast

    fact = "寄件截止时间为十八点。"
    docs = [
        Document(
            page_content="资料" * 595,
            metadata={"source": name, "status": "active", "grade_score": 0.01},
        )
        for name in ("会议室", "绿化")
    ]
    docs.append(
        Document(
            page_content=fact + "甲" * (3900 if oversize else 1180),
            metadata={"source": "寄件规则", "grade_score": 0.93},
        )
    )
    backend = SimpleNamespace(retrieve=lambda *args, **kwargs: docs)
    monkeypatch.setattr("core.retrieval.workflow._workflow", RetrievalWorkflow(backend))
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    monkeypatch.setattr(fast, "fast_generate_async", real_fast_generate)
    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            aclassify=AsyncMock(
                return_value=IntentResult(intent=IntentType.RAG_QUERY, confidence=0.95)
            )
        ),
    )
    chain = SimpleNamespace(ainvoke=AsyncMock(return_value=fact + "[证据1]"))
    monkeypatch.setattr(fast, "_get_chain", lambda _: chain)
    response = client.post(
        "/api/chat/stream" if streaming else "/api/chat",
        json={"message": "寄件截止时间是几点？", "mode": "fast"},
    )
    assert response.status_code == 200
    if streaming:
        events = [
            json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
        ]
        data = next(event for event in events if event["type"] == "done")
    else:
        data = response.json()
    meta = data["metadata"]
    assert meta["retrieval_diagnostics"]["should_generate"] is not oversize
    assert meta["request_cost"]["operations"].get("generate", {}).get("started", 0) == int(
        not oversize
    )
    if oversize:
        assert fact not in data.get("response", data.get("full_response", ""))
        chain.ainvoke.assert_not_awaited()
    else:
        assert fact in chain.ainvoke.call_args.args[0]["context"]
        assert data["sources"][0]["source"] == "寄件规则"
