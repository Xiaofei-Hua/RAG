from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.documents import Document

from core import fast_mode
from core.retrieval.planner import RetrievalPlanner
from core.retrieval.workflow import RetrievalWorkflow


def passage(text, source, score=None, **metadata):
    return Document(
        page_content=text,
        metadata={"source": source, "rerank_probability": score, **metadata},
    )


def fixed_workflow(docs, *, facets=(), budget=0):
    plan = replace(RetrievalPlanner().plan("普通问题"), retry_budget=budget, facets=facets)
    backend = SimpleNamespace(retrieve=lambda *_a, **_kw: docs)
    return RetrievalWorkflow(
        backend, SimpleNamespace(plan=lambda *_a, final_k=5, **_kw: replace(plan, final_k=final_k))
    )


@pytest.mark.parametrize("variant", ["fits", "crowded", "oversize", "child", "wire"])
def test_fast_generation_and_citations_use_retained_support(monkeypatch, variant):
    from core.retrieval.evidence import document_to_evidence

    question = "寄件截止时间是几点？"
    strong = passage("寄件截止时间为十八点。" + "甲" * 1150, "寄件手册", 0.95)
    distractors = [
        passage("乙" * 1190, "桌椅清单", 0.02, status="active"),
        passage("丙" * 1190, "绿化记录", 0.01, status="active"),
    ]
    if variant == "fits":
        for doc in distractors:
            doc.page_content = doc.page_content[:3]
    if variant in {"oversize", "child"}:
        child = document_to_evidence(strong)
        strong.page_content += "甲" * 2700
        if variant == "child":
            strong.metadata.update(expanded_from_child=True, child_evidence=child)
    if variant == "wire":
        strong.page_content = "x" * 4300 + "截止时间为十八点。"
        distractors = []
    workflow = fixed_workflow([strong, *distractors])
    monkeypatch.setattr("core.retrieval.workflow._workflow", workflow)
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")
    monkeypatch.setattr("models.llm_models.get_llm", lambda: object())
    chain = Mock()
    chain.invoke.return_value = "寄件截至十八点。"
    monkeypatch.setattr(fast_mode, "_get_chain", lambda _: chain)
    result = fast_mode.fast_generate(question)
    if variant in {"oversize", "wire"}:
        chain.invoke.assert_not_called()
        assert result.retrieval_diagnostics["should_generate"] is False
        assert result.retrieval_diagnostics["max_relevance"] == (0.02 if distractors else None)
    else:
        assert "十八点" in chain.invoke.call_args.args[0]["context"]
        assert any(source["source"] == "寄件手册" for source in result.sources)
        assert result.retrieval_diagnostics["document_count"] == len(result.sources)
        if variant == "fits":
            assert result.sources[0]["source"] == "桌椅清单"
