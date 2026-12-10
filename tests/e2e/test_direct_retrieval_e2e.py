import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from langchain_core.documents import Document


@pytest.mark.parametrize("comparison", [False, True])
@pytest.mark.parametrize("joint_plan", [False, True])
@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("supported", [True, None])
def test_direct_route_keeps_grade_grounding_and_output_receipt(
    client, monkeypatch, supported, streaming, comparison, joint_plan
):
    from agent.harness.orchestrator import AgentHarness, HarnessConfig
    from core.retrieval.workflow import RetrievalWorkflow

    monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", str(not joint_plan).lower())
    monkeypatch.setenv("RAG_QUERY_PLANNING_ENABLED", str(joint_plan).lower())
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    monkeypatch.setenv("RETRIEVAL_COMPARISON_FACETS_ENABLED", str(comparison).lower())
    events = []
    from core.intent.classifier import IntentResult

    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            aclassify=AsyncMock(
                return_value=IntentResult(
                    intent="rag_query",
                    confidence=0.9,
                    retrieval_only=True,
                    retrieval_query="Who was born earlier, Ada Vale or Ben Rowe?"
                    if comparison
                    else "甲乙设备 保养周期",
                )
            )
        ),
    )

    class Retriever:
        async def aretrieve(self, query, **kwargs):
            events.append(("retrieve", query, kwargs.get("filter_expr")))
            if comparison:
                first = query.startswith("Ada")
                return [
                    Document(
                        page_content=f"{name} was born in {year}.",
                        metadata={
                            "source": source,
                            "rerank_applied": True,
                            "rerank_score": score if matched else -4.0,
                        },
                    )
                    for name, year, source, score, matched in [
                        ("Ada Vale", 1954, "a.txt", 4.0, first),
                        ("Ben Rowe", 1882, "b.txt", 3.0, not first),
                    ]
                ]
            return [
                Document(
                    page_content="甲设备每月保养一次。",
                    metadata={"source": "a.txt", "rerank_probability": 0.95},
                ),
                Document(
                    page_content="乙设备每周保养一次。",
                    metadata={"source": "b.txt", "rerank_probability": 0.9},
                ),
            ]

    class Grade:
        async def ainvoke(self, payload):
            events.append(("grade", payload))
            return {"binary_score": "yes"}

    class Generate:
        async def astream(self, payload):
            events.append(("generate", payload))
            if comparison:
                assert "Ada Vale was born in 1954" in payload["context"]
                assert "Ben Rowe was born in 1882" in payload["context"]
                yield "Ada Vale出生于1954年[证据1]。Ben Rowe出生于1882年，因此更早出生[证据2]。"
            else:
                yield "甲设备每月保养一次[证据1]。乙设备每周保养一次[证据2]。"

    class Judge:
        available = True

        async def aentail(self, claim, context):
            events.append(("judge", claim, context))
            return SimpleNamespace(supported=supported) if supported is not None else None

    harness = AgentHarness(config=HarnessConfig(use_memory=False)).register_defaults()
    agent = harness.registry.require("agent")
    agent._ainvoke_model = AsyncMock(side_effect=AssertionError("redundant model decision"))
    harness.registry.require("retrieve")._workflow = RetrievalWorkflow(retriever=Retriever())
    harness.registry.require("grade")._chain = Grade()
    harness.registry.require("generate")._chain = Generate()
    harness.lifecycle.on_before_skill(lambda name, _: events.append(("before", name)), name="audit")
    monkeypatch.setattr("agent.harness.get_agent_harness", lambda: harness)
    monkeypatch.setattr("agent.eval.judge.get_judge", lambda: Judge())
    monkeypatch.setattr("agent.guardrails.grounding_guardrail._guardrail", None)
    try:
        response = client.post(
            "/api/chat/stream" if streaming else "/api/chat",
            json={
                "message": "Who was born earlier, Ada Vale or Ben Rowe?"
                if comparison
                else "查询甲乙设备维护周期",
                "session_id": "direct-test",
                "mode": "thinking",
            },
        )
        assert response.status_code == 200
        if streaming:
            body = next(
                json.loads(line[6:])
                for line in response.text.splitlines()
                if line.startswith("data: ") and json.loads(line[6:]).get("type") == "done"
            )
        else:
            body = response.json()
        assert body["metadata"]["route"] == "rag"
        assert [e[1] for e in events if e[0] == "before"] == [
            "agent",
            "tools",
            "retrieve",
            "grade",
            "generate",
        ]
        assert sum(e[0] == "grade" for e in events) == 1
        assert sum(e[0] == "generate" for e in events) == 1
        assert sum(e[0] == "judge" for e in events) == 2
        if joint_plan and not comparison:
            assert next(e[1] for e in events if e[0] == "retrieve") == "甲乙设备 保养周期"
        grounding = body["metadata"]["answer_validation"]["grounding"]
        assert grounding["total"] == 2
        assert grounding["judged"] == (2 if supported else 0)
        assert grounding["raw_score"] == (1.0 if supported else None)
        assert grounding["degraded"] is (supported is None)
        agent._ainvoke_model.assert_not_called()
    finally:
        harness.close()
