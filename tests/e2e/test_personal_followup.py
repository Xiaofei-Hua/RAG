"""Verify contextual routing and delivered turn boundaries through both transports."""

import asyncio
from unittest.mock import AsyncMock

import pytest
from langchain_core.messages import AIMessage, HumanMessage


@pytest.mark.parametrize("streaming", [False, True])
def test_personal_followup_uses_only_current_users_scope(
    client, monkeypatch, fake_session_memory, streaming
):
    from types import SimpleNamespace

    from core.intent.classifier import IntentResult, IntentType

    question = "下雨后到哪里找他们？"
    seed = "这次问的是社区维修队内场值班员。"
    monkeypatch.setenv("PERSONAL_RAG_CONTROL_ENABLED", "true")
    monkeypatch.setenv("CONVERSATIONAL_RAG_ENABLED", "true")
    asyncio.run(
        fake_session_memory.save_exchange(
            "ours", HumanMessage(content=seed), AIMessage(content="助手猜测的地址")
        )
    )
    asyncio.run(
        fake_session_memory.save_exchange(
            "other", HumanMessage(content="跨会话私密范围"), AIMessage(content="好")
        )
    )
    seen = []

    async def classify(text):
        seen.append(text)
        return IntentResult(intent=IntentType.RAG_QUERY, confidence=0.95)

    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier", lambda: SimpleNamespace(aclassify=classify)
    )
    response = client.post(
        "/api/chat/stream" if streaming else "/api/chat",
        json={"message": question, "mode": "thinking", "session_id": "ours"},
    )
    assert response.status_code == 200
    assert len(seen) == 1 and question in seen[0] and seed in seen[0]
    assert "助手猜测的地址" not in seen[0] and "跨会话私密范围" not in seen[0]
    history = asyncio.run(fake_session_memory.get_messages("ours"))
    assert history[1].content == question


@pytest.mark.parametrize("streaming", [False, True])
def test_general_chat_stops_before_generated_user_turn(
    client, monkeypatch, fake_session_memory, streaming
):
    from types import SimpleNamespace

    from core.intent.classifier import IntentResult, IntentType

    question = "你对这个说法有什么看法？"
    body = "目前信息不够。"
    parts = [body + "<|end", "oftext|><|im_sta", "rt|>user\n虚构用户接话"]

    async def stream(*args):
        for part in parts:
            yield AIMessage(content=part)

    llm = SimpleNamespace(
        astream=stream, ainvoke=AsyncMock(return_value=AIMessage(content="".join(parts)))
    )
    monkeypatch.setattr("models.llm_models.get_llm", lambda: llm)
    result = IntentResult(intent=IntentType.GENERAL_CHAT, confidence=0.95)
    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(aclassify=AsyncMock(return_value=result)),
    )
    response = client.post(
        "/api/chat/stream" if streaming else "/api/chat",
        json={"message": question, "mode": "thinking", "session_id": "general"},
    )
    assert response.status_code == 200
    assert (
        body in response.text
        and "虚构用户接话" not in response.text
        and "<|im_start|>" not in response.text
    )
    history = asyncio.run(fake_session_memory.get_messages("general"))
    assert body in history[0].content and "虚构" not in history[0].content
