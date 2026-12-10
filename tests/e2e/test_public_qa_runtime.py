import json

import pytest

from scripts.public_qa_runtime import ScopedHarness


@pytest.mark.parametrize("stream", [False, True])
def test_public_qa_scope_and_evidence_survive_real_chat_route(client, monkeypatch, stream):
    import agent.harness as harness_module

    monkeypatch.setenv("REQUEST_PROFILE_ENABLED", "true")
    real_fake = harness_module.get_agent_harness()
    seen = []
    method_name = "astream" if stream else "ainvoke"
    original = getattr(real_fake, method_name)

    async def invoke(query, **kwargs):
        seen.append(kwargs["shared_state"]["filter_expr"])
        return await original(query, **kwargs)

    async def streaming(query, **kwargs):
        seen.append(kwargs["shared_state"]["filter_expr"])
        async for item in original(query, **kwargs):
            yield item

    monkeypatch.setattr(real_fake, method_name, streaming if stream else invoke)
    proxy = ScopedHarness(
        real_fake, [{"query": "git 合并冲突如何解决？", "allowed_sources": ["original.txt"]}]
    )
    monkeypatch.setattr(harness_module, "get_agent_harness", lambda: proxy)
    response = client.post(
        "/api/chat/stream" if stream else "/api/chat",
        json={"message": "git 合并冲突如何解决？", "session_id": "public-eval", "mode": "thinking"},
    )
    assert response.status_code == 200
    if stream:
        events = [
            json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
        ]
        assert any(event.get("type") == "done" for event in events)
    else:
        assert "operation_spans" in response.json()["metadata"]["request_cost"]
    assert seen == ['source in ["original.txt"]']
    assert proxy.receipts["public-eval"]["generation_sources"] == ["git_guide"]
