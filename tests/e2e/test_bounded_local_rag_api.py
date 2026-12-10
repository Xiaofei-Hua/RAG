"""Exercise actual graph generation and publication through the chat API."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.documents import Document

from core.fast_mode import fast_generate_async as real_fast_generate_async


@pytest.fixture(autouse=True)
def close_inference_store():
    yield
    import agent.eval.inference_store as sampler

    with sampler._store_lock:
        if sampler._store is not None:
            sampler._store.close()
            sampler._store = None


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("check_fails", [False, True])
@pytest.mark.parametrize(
    "mode,choice",
    [(mode, choice) for mode in ("fast", "thinking") for choice in (None, True, False)]
    + [("thinking", field) for field in ("免费试用期限", "退换期限", "租赁期限")],
)
def test_bounded_api_checks_before_publishing(
    client,
    monkeypatch,
    fake_session_memory,
    bounded_local_model,
    mode,
    streaming,
    check_fails,
    choice,
):
    from agent.guardrails.manager import GuardrailManager
    from agent.harness import AgentHarness, HarnessConfig
    from core import fast_mode
    from core.intent.classifier import IntentClassifier

    model, calls, output = bounded_local_model
    value = json.loads(output["text"])
    value["conclusion"]["text"] = "周期120日，联系人电话13800138000。"
    value["conclusion"]["source_ids"] = [2, 3]
    output["text"] = json.dumps(value, ensure_ascii=False)
    documents = [
        Document(
            page_content="正常连续使用周期120日。",
            metadata={"source": "维护记录.txt", "rerank_prob": 0.9},
        ),
        Document(
            page_content="校准间隔为120日。",
            metadata={"source": "维护记录.txt", "rerank_prob": 0.9},
        ),
        Document(
            page_content="连续使用按120日校准。",
            metadata={"source": "说明书.txt", "rerank_prob": 0.9},
        ),
    ]
    question = "Which calibration interval applies to this device?"
    diagnostics = {"state": "accept"}
    if choice is not None:
        monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "true")
        question = "根据维护记录，设备的校准间隔是多少日？"
        output["text"] = json.dumps({"supported": choice})
        documents = [documents[1]]
        documents[0].metadata.update(rerank_score=4, rerank_applied=True)
        diagnostics.update(should_generate=True, degraded=False, document_count=1)
    if isinstance(choice, str):
        question = f"根据出借须知，设备的{choice}是多少周？"
        output["text"] = json.dumps({"supported": choice == "租赁期限"})
        documents[0].page_content = (
            "设备的租用期限为6周。设备租用期满后需要办理归还手续。"
            "短期租用和长期租用的办理地点均为一楼服务中心。"
        )
        documents[0].metadata = {
            "source": "出借须知.txt",
            "rerank_score": 0.583 if choice == "免费试用期限" else 0.752,
            "rerank_output_space": "probability",
            "rerank_applied": True,
        }
        if choice != "租赁期限":
            meta = documents[0].metadata
            meta.update(
                expanded_from_child=True,
                child_evidence={
                    "content": documents[0].page_content,
                    "source": meta["source"],
                    "title": "",
                    "metadata": dict(meta),
                    "score": meta["rerank_score"],
                    "degraded": False,
                },
            )
    retrieval = SimpleNamespace(documents=documents, should_generate=True, diagnostics=diagnostics)
    monkeypatch.setattr(
        "core.retrieval.workflow.get_retrieval_workflow",
        lambda: SimpleNamespace(
            aretrieve=AsyncMock(return_value=retrieval), retrieve=lambda *a, **k: retrieval
        ),
    )
    monkeypatch.setattr("models.llm_models.get_llm", lambda *a, **k: model)
    monkeypatch.setattr(fast_mode, "fast_generate_async", real_fast_generate_async)
    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier", lambda: IntentClassifier(llm=model)
    )
    getter = Mock(side_effect=AssertionError("online judge called"))
    monkeypatch.setattr("agent.eval.judge.get_judge", getter)
    harness = AgentHarness(llm=model, config=HarnessConfig(use_memory=False))
    harness.register_defaults()
    from core.retrieval.workflow import get_retrieval_workflow

    harness.registry.get("retrieve")._workflow = get_retrieval_workflow()
    manager = GuardrailManager()
    harness.lifecycle.on_after_skill(manager.create_after_hook())
    monkeypatch.setattr("agent.harness.get_agent_harness", lambda *a, **k: harness)
    if check_fails:
        monkeypatch.setattr(
            GuardrailManager, "check_output", Mock(side_effect=RuntimeError("broken"))
        )
    response = client.post(
        "/api/chat/stream" if streaming else "/api/chat",
        json={
            "message": question,
            "mode": mode,
            "session_id": "bounded-api",
        },
    )
    assert response.status_code == 200, response.text
    if streaming:
        events = [
            json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
        ]
        done = next(event for event in events if event["type"] == "done")
        body, metadata = done["full_response"], done["metadata"]
        tokens = "".join(event["content"] for event in events if event["type"] == "token")
        assert tokens == body
    else:
        body, metadata = response.json()["response"], response.json()["metadata"]
    assert "13800138000" not in body
    if check_fails:
        assert "输出检查" in body
    elif choice is None:
        assert "120" in body and "[维护记录.txt][说明书.txt]" in body
    elif isinstance(choice, str):
        if choice == "租赁期限":
            assert body.startswith("设备的租用期限为6周。[出借须知.txt]")
            assert not metadata.get("refused")
        else:
            assert body.startswith(f"现有资料无法确认所问的{choice}。[出借须知.txt]")
            assert "6" not in body.split("[出借须知.txt]")[0]
            assert metadata["refused"] is True
            assert metadata["reason"] == "unsupported_passage"
            assert metadata["confidence"] is None and metadata["confidence_level"] == "unknown"
    elif choice:
        assert body.startswith("校准间隔为120日。[维护记录.txt]")
    else:
        assert body.startswith("现有资料无法确认所问的数值。[维护记录.txt]")
        assert "120" not in body
        assert metadata["refused"] is True
        assert metadata["reason"] == "unsupported_passage"
        assert metadata["confidence"] is None and metadata["confidence_level"] == "unknown"
    assert metadata["grounding_faithfulness"] is None
    assert metadata["confidence_degraded"] is True
    assert sum(c.get("response_format", {}).get("type") == "json_schema" for c in calls) == 1
    getter.assert_not_called()
    history = asyncio.run(fake_session_memory.get_messages("bounded-api"))
    assert all("13800138000" not in message.content for message in history)
    if isinstance(choice, str):
        assert history[0].content == body
    harness.close()
