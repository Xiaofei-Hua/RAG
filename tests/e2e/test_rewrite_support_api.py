"""Exercise repeated retrieval, real publication visibility and the streamed answer."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage

from agent.harness import AgentHarness, HarnessConfig
from core.intent.classifier import IntentResult
from core.retrieval.workflow import RetrievalWorkflow
from documents.document_registry import chunk_identity, get_document_registry

CASE = json.loads((Path(__file__).parents[1] / "fixtures/rewrite_attribute.json").read_text())


@pytest.mark.parametrize(
    "scenario,limit",
    [(name, 2) for name in ("whole", "off", "other", "second", "error", "unknown", "guard")]
    + [("off", 3), ("other", 3), ("second", 3)],
)
@pytest.mark.parametrize("stream", [True, False])
def test_renewal_after_rewrite(
    client, monkeypatch, bounded_local_model, fake_session_memory, scenario, limit, stream
):
    from agent.guardrails.manager import GuardrailManager

    monkeypatch.setenv("THINKING_RETRIEVAL_EARLY_STOP_ENABLED", str(scenario != "off"))
    monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "true")
    monkeypatch.setenv("LOCAL_RAG_SINGLE_PASSAGE", "true")
    monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", "false")
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            aclassify=AsyncMock(return_value=IntentResult(intent="rag_query", confidence=0.99))
        ),
    )
    model, calls, out = bounded_local_model
    registry = get_document_registry()
    fact = "设备的最长续租期限为2周。"
    recover = scenario in {"other", "second"}

    def publish(doc, name, texts):
        registry.put(doc, name, "processing", 0, "2026-12-10", 128, doc)
        registry.begin_ingestion(doc, "v1")
        registry.set_manifest(
            doc, "v1", [chunk_identity(doc, i, text) for i, text in enumerate(texts)]
        )
        registry.publish_ingestion(doc, "v1")

    publish("a", CASE["source"], [CASE["text"], fact] if scenario == "second" else [CASE["text"]])
    if scenario == "other":
        publish("b", "出借须知.md", [fact])
    if scenario == "error":

        def unavailable(*args, **kwargs):
            raise RuntimeError("registry unavailable")

        monkeypatch.setattr(registry, "covers_published_file", unavailable)
    queries = []

    class Retriever:
        async def aretrieve(self, query, **kwargs):
            queries.append(query)
            hit = len(queries) == 3 and recover
            text = fact if hit else CASE["text"]
            alt = hit and scenario == "other"
            doc = "b" if alt else "a"
            return [
                Document(
                    page_content=text,
                    metadata=dict(
                        document_id=doc,
                        ingestion_generation="v1",
                        file_hash=doc,
                        source="出借须知.md" if alt else CASE["source"],
                        chunk_id=chunk_identity(doc, 1 if hit and not alt else 0, text),
                        rerank_applied=True,
                        rerank_score=CASE["scores"][len(queries) - 1],
                        rerank_output_space="logit",
                    ),
                )
            ]

    async def decide(messages):
        query = CASE["query"] if queries else CASE["question"]
        return AIMessage(
            content="",
            tool_calls=[dict(name="rag_retrieve", args={"query": query}, id=str(len(queries)))],
        )

    out["text"] = json.dumps(
        {
            "basis": [dict(text=fact if recover else CASE["fact"], source_ids=[1])],
            "conditions": [],
            "conclusion": dict(text=fact if recover else "不同义", source_ids=[1]),
        }
    )
    harness = AgentHarness(
        llm=model, config=HarnessConfig(use_memory=False, max_rewrites=limit)
    ).register_defaults()
    skills = harness.registry
    skills.require("agent")._ainvoke_model = decide
    skills.require("retrieve")._workflow = RetrievalWorkflow(retriever=Retriever())
    negative = {"binary_score": "no"}
    skills.require("grade")._chain = SimpleNamespace(
        ainvoke=AsyncMock(side_effect=[negative, None if scenario == "unknown" else negative])
    )
    rewrite = AsyncMock(return_value=CASE["question"])
    skills.require("rewrite")._chain = SimpleNamespace(ainvoke=rewrite)
    manager = GuardrailManager()
    harness.lifecycle.on_after_skill(manager.create_after_hook())
    if scenario == "guard":

        def fail(*args, **kwargs):
            raise RuntimeError("unavailable")

        monkeypatch.setattr(GuardrailManager, "check_output", fail)
    monkeypatch.setattr("agent.harness.get_agent_harness", lambda: harness)
    try:
        response = client.post(
            "/api/chat/stream" if stream else "/api/chat",
            json=dict(message=CASE["question"], mode="thinking", session_id="renew"),
        )
        assert response.status_code == 200
        if stream:
            events = [
                json.loads(line[6:])
                for line in response.text.splitlines()
                if line.startswith("data: ")
            ]
            done = next(e for e in events if e["type"] == "done")
            body = done["full_response"]
            assert "".join(e["content"] for e in events if e["type"] == "token") == body
        else:
            done = response.json()
            body = done["response"]
        meta = done["metadata"]
        assert len(queries) == (2 if scenario in {"whole", "guard"} else 3)
        assert rewrite.await_count == len(queries) - 1
        counts = meta["request_cost"]["operations"]
        assert counts["rewrite"]["completed"] == len(queries) - 1
        assert counts["grade"]["started"] == counts["grade"]["completed"] == 2
        assert counts["grade"]["denied"] == 0
        assert sum(c.get("response_format", {}).get("type") == "json_schema" for c in calls) == 1
        assert "thinking_progress" not in meta["retrieval_diagnostics"]
        if scenario == "guard":
            assert "输出检查" in body and "不同义" not in body
            assert CASE["missing"] not in body and CASE["fact"] not in body
        elif recover:
            assert "2周" in body and "6周" not in body and not meta.get("refused")
            assert done["sources"][0]["source"] == (
                "出借须知.md" if scenario == "other" else CASE["source"]
            )
        else:
            assert body.startswith(CASE["missing"]) and "6周" not in body
            assert meta["refused"] and meta["confidence"] is None
            assert done["sources"][0]["source"] == CASE["source"]
        history = asyncio.run(fake_session_memory.get_messages("renew"))
        assert history[0].content == body
    finally:
        harness.close()
