import json
from pathlib import Path

from core.intent.classifier import IntentResult, IntentType
from core.prompts.domain_profile import DomainProfile


def test_optional_retrieval_decision_golden():
    fixture = json.loads(
        (Path(__file__).parents[1] / "fixtures/intent_retrieval_decision.json").read_text()
    )
    assert DomainProfile.general().prompts["intent_retrieval_decision"] == fixture["instruction"]
    for row in fixture["outputs"]:
        result = IntentResult(
            intent="rag_query", confidence=0.9, retrieval_only=row["retrieval_only"]
        )
        assert result.intent is IntentType.RAG_QUERY
        assert result.confidence == 0.9
        assert result.retrieval_only is row["expected"]
    assert IntentResult(intent="rag_query").retrieval_only is None


def test_request_boundary_clears_prior_intent_decision():
    from agent.harness.orchestrator import _build_request_shared_state

    assert (
        _build_request_shared_state({"intent_retrieval_only": True})["intent_retrieval_only"]
        is True
    )
    assert _build_request_shared_state()["intent_retrieval_only"] is None


def test_intent_dispatch_prompt_is_opt_in_and_reuses_one_model_call(monkeypatch):
    from types import SimpleNamespace

    from langchain_core.runnables import RunnableLambda

    from core.intent.classifier import IntentClassifier

    seen = []

    def invoke(prompt):
        seen.append(prompt.to_string())
        return IntentResult(intent="rag_query", confidence=0.9, retrieval_only=True)

    model = SimpleNamespace(with_structured_output=lambda *a, **kw: RunnableLambda(invoke))
    monkeypatch.delenv("RAG_DIRECT_RETRIEVAL_ENABLED", raising=False)
    IntentClassifier(model).classify("Who built the engine?")
    monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", "true")
    IntentClassifier(model).classify("Who built the engine?")
    assert len(seen) == 2
    assert "retrieval_only" not in seen[0]
    assert "retrieval_only" in seen[1]
    assert "混合任务" in seen[1]
