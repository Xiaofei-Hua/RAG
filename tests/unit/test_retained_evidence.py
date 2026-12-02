import asyncio
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.documents import Document

from core import fast_mode, request_budget
from core.request_scope import bind_budget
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


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("verdict", ["support", "wrong", "missing", "bad_quote", "error", "off"])
def test_optional_api_support_grade_is_bounded_and_grounded(monkeypatch, asynchronous, verdict):
    import json

    monkeypatch.setenv("EMBEDDING_PROVIDER", "api")
    monkeypatch.setenv("RETRIEVAL_SUPPORT_GRADE_ENABLED", str(verdict != "off"))
    docs = [
        Document(page_content=text, metadata={"source": str(i), "score": 1 / 61})
        for i, text in enumerate(
            ["寄件截止时间为十八点。", "柜台十八点开门。", "资料未给出时间。", "末项"]
        )
    ]
    supported = verdict in {"support", "bad_quote"}
    rows = [
        {
            "id": 1,
            "supported": supported,
            "quote": "虚构句" if verdict == "bad_quote" else docs[0].page_content,
        }
    ]
    if verdict == "missing":
        rows = []
    message = SimpleNamespace(content=json.dumps({"verdicts": rows}, ensure_ascii=False))
    wire = SimpleNamespace(choices=[SimpleNamespace(message=message)])
    call = Mock(return_value=wire)
    acall = AsyncMock(return_value=wire)
    if verdict == "error":
        call.side_effect = acall.side_effect = TimeoutError()
    model = Mock(model_name="configured-model")
    model.root_client.with_options.return_value.chat.completions.create = call
    model.root_async_client.with_options.return_value.chat.completions.create = acall
    monkeypatch.setattr("models.llm_models.get_llm", lambda: model)
    workflow = fixed_workflow(docs, budget=1)
    monkeypatch.setattr(workflow, "_transformed_queries", lambda q, p: [q])
    budget = request_budget.RequestBudget()
    with bind_budget(budget):

        def run():
            if asynchronous:
                return asyncio.run(workflow.aretrieve("寄件截止时间？", include_corrections=False))
            return workflow.retrieve("寄件截止时间？", include_corrections=False)

        result = run()
        run()
    assert result.should_generate is (verdict == "support")
    assert (call.call_count + acall.call_count) == (0 if verdict == "off" else 1)
    if verdict != "off":
        invoke = acall if asynchronous else call
        messages = invoke.call_args.kwargs["messages"]
        assert "末项" not in str(messages)
        root = model.root_async_client if asynchronous else model.root_client
        assert root.with_options.call_args.kwargs["max_retries"] == 0
        assert budget.snapshot()["operations"]["support_grade"]["started"] == 1
    if verdict in {"off", "bad_quote", "missing", "error"}:
        assert result.degraded and result.diagnostics["max_relevance"] is None
    if verdict == "wrong":
        assert result.diagnostics["max_relevance"] == 0.0
    assert all("grade_score" not in doc.metadata for doc in docs)


@pytest.mark.anyio
async def test_concurrent_api_lookups_share_one_support_grade(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "api")
    monkeypatch.setenv("RETRIEVAL_SUPPORT_GRADE_ENABLED", "true")
    workflow = fixed_workflow([passage("寄件截止十八点。", "manual")])
    entered, release = asyncio.Event(), asyncio.Event()

    async def judge(**_kwargs):
        entered.set()
        await release.wait()
        message = SimpleNamespace(
            content='{"verdicts":[{"id":1,"supported":true,"quote":"十八点"}]}'
        )
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    model = Mock(model_name="api-model")
    model.root_async_client.with_options.return_value.chat.completions.create = judge
    monkeypatch.setattr("models.llm_models.get_llm", lambda: model)
    budget = request_budget.RequestBudget()
    with bind_budget(budget):
        task = asyncio.create_task(workflow.aretrieve("寄件截止？", include_corrections=False))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            denied = await asyncio.wait_for(
                workflow.aretrieve("其他？", include_corrections=False), 5
            )
            assert denied.degraded and denied.diagnostics["max_relevance"] is None
        finally:
            release.set()
            result = await asyncio.wait_for(task, 5)
    assert result.should_generate
    counts = budget.snapshot()["operations"]["support_grade"]
    assert counts["started"] == counts["denied"] == 1


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "variant", ["complement", "shared", "different_source", "revoked", "conflict"]
)
def test_retry_searches_only_the_missing_facet_and_rechecks_union(
    monkeypatch, asynchronous, variant
):
    facets = ("Alpha", "Beta")
    workflow = fixed_workflow([], facets=facets, budget=1)
    calls = []
    shared = {"status": "active", "authority": "official", "document_family": "limit"}
    a = passage("甲乙限值见表", "manual", 0.9, chunk_id="A", revision="1", **shared)
    b = passage("乙限值为十", "later", 0.9, chunk_id="B", revision="1", **shared)
    if variant == "shared":
        b = a
    if variant == "different_source":
        b = Document(page_content=a.page_content, metadata={**a.metadata, "source": "later"})

    def retrieve(query, **kwargs):
        calls.append((query, kwargs["filter_expr"]))
        if len(calls) == 1:
            return [a]
        if len(calls) == 2:
            return []
        if variant == "conflict":
            other = passage("乙限值为九", "older", 0.7, chunk_id="C", revision="2", **shared)
            return [b, other]
        return [b]

    workflow._retriever.retrieve = retrieve
    if variant == "revoked":
        registry = SimpleNamespace(
            visible_metadata=lambda rows: [
                not (len(calls) >= 3 and row.get("chunk_id") == "A") for row in rows
            ]
        )
        monkeypatch.setattr("documents.document_registry.get_document_registry", lambda: registry)
    scope = 'source in ["manual", "later", "older"]'
    options = dict(include_corrections=False, final_k=2, filter_expr=scope)
    result = (
        asyncio.run(workflow.aretrieve("Alpha vs Beta", **options))
        if asynchronous
        else workflow.retrieve("Alpha vs Beta", **options)
    )
    assert calls == [(facet, scope) for facet in ("Alpha", "Beta", "Beta")]
    assert result.should_generate is (variant in {"complement", "shared", "different_source"})
    if result.should_generate:
        assert len(result.diagnostics["facet_coverage"]["supported"]) == 2
        assert len(result.documents) == (1 if variant == "shared" else 2)
    if variant == "conflict":
        assert result.state.value == "conflict"
    if variant == "revoked":
        assert all(doc.metadata["chunk_id"] != "A" for doc in result.documents)
