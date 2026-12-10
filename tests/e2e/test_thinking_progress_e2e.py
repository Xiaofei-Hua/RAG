import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage

from agent.harness import AgentHarness, HarnessConfig
from core.intent.classifier import IntentResult
from core.retrieval.workflow import RetrievalWorkflow


@pytest.mark.parametrize(
    "scenario, rounds", [("stall", 2), ("recover", 2), ("later", 3), ("saturated", 3), ("off", 3)]
)
def test_thinking_sse_rewrite_budget(client, monkeypatch, scenario, rounds):
    monkeypatch.setenv("THINKING_RETRIEVAL_EARLY_STOP_ENABLED", str(scenario != "off"))
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", "false")
    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            aclassify=AsyncMock(return_value=IntentResult(intent="rag_query", confidence=0.99))
        ),
    )
    question = "根据场馆指南，副厅有多少个座位？"
    queries, prompts = [], []
    missing = "场馆指南只记录主厅座位数，无法确认副厅容量[证据1]。"
    supported = "副厅有30个座位[证据1]。"

    class Retriever:
        async def aretrieve(self, query, **kwargs):
            queries.append(query)
            text = "场馆指南记录主厅有480个座位。"
            if scenario == "later" and len(queries) == 2:
                text = "场馆指南显示副厅设有座椅。"
            if scenario in {"recover", "later", "saturated"} and len(queries) == rounds:
                text = "副厅有30个座位。"
            return [
                Document(
                    page_content=text,
                    metadata={
                        "source": "场馆指南.txt",
                        "rerank_applied": True,
                        "rerank_score": 4.0,
                    },
                )
            ]

    async def decide(messages):
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "rag_retrieve",
                    "args": {
                        "query": messages[-1].content,
                        "top_k": 1 if scenario == "saturated" else 4,
                    },
                    "id": f"r{len(queries)}",
                }
            ],
        )

    class Generate:
        async def astream(self, payload):
            prompts.append(payload)
            yield supported if "30个座位" in payload["context"] else missing

    harness = AgentHarness(
        config=HarnessConfig(use_memory=False, max_rewrites=2)
    ).register_defaults()
    registry = harness.registry
    registry.require("agent")._ainvoke_model = decide
    registry.require("retrieve")._workflow = RetrievalWorkflow(retriever=Retriever())
    registry.require("grade")._agrade = AsyncMock(side_effect=lambda q, text: "30个座位" in text)
    rewrite = AsyncMock(side_effect=["场馆指南 座位", "场馆指南 座位分布"])
    registry.require("rewrite")._chain = SimpleNamespace(ainvoke=rewrite)
    registry.require("generate")._chain = Generate()
    monkeypatch.setattr("agent.harness.get_agent_harness", lambda: harness)
    judge = SimpleNamespace(
        available=True, aentail=AsyncMock(return_value=SimpleNamespace(supported=True))
    )
    monkeypatch.setattr("agent.eval.judge.get_judge", lambda: judge)
    monkeypatch.setattr("agent.guardrails.grounding_guardrail._guardrail", None)
    try:
        response = client.post(
            "/api/chat/stream",
            json={"message": question, "mode": "thinking", "session_id": "rewrite-progress"},
        )
        events = [
            json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
        ]
        done = next(event for event in events if event["type"] == "done")
        assert queries == [question, "场馆指南 座位", "场馆指南 座位分布"][:rounds]
        assert rewrite.await_count == rounds - 1
        assert "thinking_progress" not in done["metadata"]["retrieval_diagnostics"]
        assert len(prompts) == 1 and done["metadata"]["answer_validation"]["grounding"]["judged"]
        assert done["sources"][0]["source"] == "场馆指南.txt"
        answer = done["full_response"]
        assert "".join(e["content"] for e in events if e["type"] == "token") == answer
        assert (supported if scenario in {"recover", "later", "saturated"} else missing) in answer
        if scenario == "stall":
            assert prompts[0]["question"] == question
    finally:
        harness.close()
