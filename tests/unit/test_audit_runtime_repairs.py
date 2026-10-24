"""Permanent regressions for the runtime findings in the October audit."""

from __future__ import annotations

import asyncio
import concurrent.futures
import json
import sys
import threading
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.documents import Document

from core.retrieval import hybrid_retriever as hybrid
from core.retrieval.cache import get_retrieval_cache
from core.retrieval.planner import QueryType, RetrievalPlanner, safe_default_plan
from core.retrieval.workflow import RetrievalWorkflow


def _config(**overrides):
    values = dict(
        enable_dense=True,
        enable_sparse=False,
        enable_graph=False,
        enable_parallel=False,
        enable_native_sparse=False,
        enable_reranker=False,
        enable_mmr=False,
        enable_time_decay=False,
    )
    values.update(overrides)
    return hybrid.HybridRetrieverConfig(**values)


def _manager(collection="collection-a", model="model-a", head="head-a", uri="memory-a"):
    embedding = SimpleNamespace(model_name=model, hybrid_head_fingerprint=head, dimension=2)
    return SimpleNamespace(
        config=SimpleNamespace(collection_name=collection, uri=uri, dense_dim=2),
        _embedding_fn=embedding,
        embedding_function=embedding,
    )


def _doc(text="evidence", **metadata):
    return Document(
        page_content=text,
        metadata={"source": text, "rerank_probability": 0.9, **metadata},
    )


@pytest.fixture
def retrievers(monkeypatch):
    instances = []
    monkeypatch.setenv("RETRIEVAL_CACHE_ENABLED", "true")
    get_retrieval_cache().clear()

    def create(manager=None, **config):
        retriever = hybrid.HybridRetriever(
            dense_manager=manager or _manager(), config=_config(**config)
        )
        instances.append(retriever)
        return retriever

    yield create
    for retriever in instances:
        retriever.close()
    get_retrieval_cache().clear()


def _dense_result(text):
    return hybrid.RetrievalResult(_doc(text, nested={"labels": ["original"]}), 0.9, "dense", 1)


@pytest.mark.parametrize("use_async", [False, True])
def test_warm_cache_returns_independent_documents(retrievers, monkeypatch, use_async):
    retriever = retrievers()
    calls = []

    def retrieve(*args, **kwargs):
        calls.append(args)
        return [_dense_result("original")]

    monkeypatch.setattr(retriever, "_dense_retrieve", retrieve)

    def run():
        if use_async:
            return asyncio.run(retriever.aretrieve("cache ownership"))
        return retriever.retrieve("cache ownership")

    run()
    warm = run()
    warm[0].page_content = "corrupted"
    warm[0].metadata["nested"]["labels"].append("corrupted")
    final = run()
    assert len(calls) == 1
    assert final[0].page_content == "original"
    assert final[0].metadata["nested"] == {"labels": ["original"]}


@pytest.mark.parametrize("field", ["collection", "model", "head", "uri"])
def test_result_cache_isolates_backend_identity(retrievers, monkeypatch, field):
    first = retrievers()
    second = retrievers(_manager(**{field: "different"}))
    calls = []
    monkeypatch.setattr(first, "_dense_retrieve", lambda *a, **k: [_dense_result("first")])

    def second_dense(*args, **kwargs):
        calls.append(True)
        return [_dense_result("second")]

    monkeypatch.setattr(second, "_dense_retrieve", second_dense)
    first.retrieve("same query")
    result = second.retrieve("same query")
    assert calls == [True]
    assert result[0].page_content == "second"


@pytest.mark.parametrize("manager", [SimpleNamespace(), _manager(model=object())])
def test_unknown_cache_identity_bypasses_cache(retrievers, monkeypatch, manager):
    retriever = retrievers(manager)
    calls = []

    def dense(*args, **kwargs):
        calls.append(True)
        return [_dense_result(str(len(calls)))]

    monkeypatch.setattr(retriever, "_dense_retrieve", dense)
    assert retriever.retrieve("unknown identity")[0].page_content == "1"
    assert retriever.retrieve("unknown identity")[0].page_content == "2"


def test_cache_identity_does_not_load_embedding(retrievers):
    class Manager:
        config = SimpleNamespace(collection_name="c", uri="memory", dense_dim=2)
        _embedding_fn = None

        @property
        def embedding_function(self):
            raise AssertionError("cache identity must not load a model")

        def _embedding_model_name(self):
            return "configured-model#hybrid-heads:fixture"

    retriever = retrievers(Manager())
    assert retriever._cache_key_for("query", None, retriever.config.resolve_budgets())


@pytest.mark.parametrize("mode", ["facets", "multi_query", "single"])
def test_async_workflow_collects_each_child_execution(monkeypatch, mode):
    plan = replace(safe_default_plan(), retry_budget=0)
    if mode == "facets":
        plan = replace(plan, facets=("one", "two"))
    elif mode == "multi_query":
        plan = replace(plan, query_transform="multi_query")
        monkeypatch.setattr(
            RetrievalWorkflow, "_transformed_queries", staticmethod(lambda *a: ["one", "two"])
        )

    class Retriever:
        async def aretrieve(self, query, **kwargs):
            hybrid._request_execution_info.set(
                hybrid.RetrievalExecutionInfo(
                    identity=query,
                    statuses=(("dense", "contributed"),),
                    degraded=query == "two",
                    relevance_score=None,
                )
            )
            return [_doc(query)]

    workflow = RetrievalWorkflow(
        retriever=Retriever(), planner=SimpleNamespace(plan=lambda *a, **k: plan)
    )
    result = asyncio.run(workflow.aretrieve("one"))
    assert result.diagnostics["primary_channel_status"]["dense"] == "contributed"
    assert result.diagnostics["retrieval_identity"] is not None
    assert result.degraded is (mode != "single")


@pytest.mark.parametrize("use_async", [False, True])
@pytest.mark.parametrize("second_known", [False, True])
def test_workflow_cache_hit_requires_diagnostics_from_every_call(use_async, second_known):
    plan = replace(safe_default_plan(), facets=("first", "second"), retry_budget=0)

    class Retriever:
        def retrieve(self, query, **kwargs):
            if query == "first" or second_known:
                hybrid._request_execution_info.set(
                    hybrid.RetrievalExecutionInfo(
                        identity=query,
                        statuses=(("dense", "cache_hit"),),
                        cache_hit=True,
                    )
                )
            return [_doc(query, rerank_probability=0.99)]

        async def aretrieve(self, query, **kwargs):
            return self.retrieve(query, **kwargs)

    workflow = RetrievalWorkflow(
        retriever=Retriever(), planner=SimpleNamespace(plan=lambda *a, **k: plan)
    )
    result = asyncio.run(workflow.aretrieve("query")) if use_async else workflow.retrieve("query")
    assert result.diagnostics["retrieval_cache_hit"] is second_known
    assert (result.diagnostics["retrieval_identity"] is not None) is second_known
    assert result.diagnostics["primary_channel_status"] == {
        "dense": "cache_hit" if second_known else "partial"
    }
    assert len(result.documents) == 2
    assert result.should_generate is True
    assert result.degraded is False


def test_async_sync_only_retriever_captures_execution_inside_worker():
    class Retriever:
        def retrieve(self, query, **kwargs):
            hybrid._request_execution_info.set(
                hybrid.RetrievalExecutionInfo(
                    identity="worker", statuses=(("sparse", "contributed"),), degraded=True
                )
            )
            return [_doc()]

    result = asyncio.run(RetrievalWorkflow(retriever=Retriever()).aretrieve("query"))
    assert result.diagnostics["primary_channel_status"] == {"sparse": "contributed"}
    assert result.degraded is True


def test_workflow_diagnostics_do_not_inherit_previous_request():
    token = hybrid._request_execution_info.set(
        hybrid.RetrievalExecutionInfo(
            identity="previous", statuses=(("dense", "previous"),), degraded=True
        )
    )
    try:
        workflow = RetrievalWorkflow(retriever=SimpleNamespace(retrieve=lambda *a, **k: [_doc()]))
        result = workflow.retrieve("fresh request")
        invalid = workflow.retrieve("invalid", filter_expr="source ==")
    finally:
        hybrid._request_execution_info.reset(token)
    assert result.diagnostics["retrieval_identity"] is None
    assert result.diagnostics["primary_channel_status"] == {}
    assert result.degraded is False
    assert invalid.diagnostics["retrieval_identity"] is None


def test_async_concurrent_workflows_keep_execution_separate():
    async def scenario():
        both_started = asyncio.Event()
        started = []

        class Retriever:
            async def aretrieve(self, query, **kwargs):
                hybrid._request_execution_info.set(
                    hybrid.RetrievalExecutionInfo(
                        identity=query,
                        statuses=((query, "contributed"),),
                        degraded=query == "degraded",
                    )
                )
                started.append(query)
                if len(started) == 2:
                    both_started.set()
                await asyncio.wait_for(both_started.wait(), 5)
                return [_doc(query)]

        workflow = RetrievalWorkflow(retriever=Retriever())
        return await asyncio.wait_for(
            asyncio.gather(workflow.aretrieve("healthy"), workflow.aretrieve("degraded")), 5
        )

    healthy, degraded = asyncio.run(scenario())
    assert healthy.diagnostics["primary_channel_status"] == {"healthy": "contributed"}
    assert degraded.diagnostics["primary_channel_status"] == {"degraded": "contributed"}
    assert healthy.degraded is False
    assert degraded.degraded is True


@pytest.mark.parametrize("use_async", [False, True])
def test_explicit_outcomes_preserve_retry_diagnostics_golden(use_async):
    plan = replace(safe_default_plan(), query_type=QueryType.EXACT)
    calls = []

    class Retriever:
        def retrieve(self, *args, **kwargs):
            raise AssertionError("explicit execution outcome must take precedence")

        async def aretrieve(self, *args, **kwargs):
            return self.retrieve(*args, **kwargs)

        def retrieve_with_info(self, query, **kwargs):
            calls.append(kwargs["retry_identity"])
            retry = len(calls) == 2
            info = hybrid.RetrievalExecutionInfo(
                identity=kwargs["retry_identity"],
                statuses=(
                    ("dense", "cache_hit" if retry else "unavailable_or_no_match"),
                    ("sparse", "cache_hit" if retry else "contributed"),
                ),
                cache_hit=retry,
                degraded=not retry,
                relevance_score=None,
            )
            document = _doc() if retry else Document(page_content="weak", metadata={})
            return hybrid.HybridRetrievalOutcome([document], info)

        async def aretrieve_with_info(self, *args, **kwargs):
            return self.retrieve_with_info(*args, **kwargs)

    workflow = RetrievalWorkflow(
        retriever=Retriever(), planner=SimpleNamespace(plan=lambda *a, **k: plan)
    )
    result = asyncio.run(workflow.aretrieve("query")) if use_async else workflow.retrieve("query")
    expected = json.loads(
        (Path(__file__).parents[1] / "fixtures" / "audit_runtime_diagnostics.json").read_text()
    )
    assert {key: result.diagnostics[key] for key in expected} == expected
    assert len(calls) == 2 and calls[0] != calls[1]
    assert result.diagnostics["retrieval_identity"]


@pytest.mark.parametrize("use_async", [False, True])
@pytest.mark.parametrize("unavailable", [False, True])
def test_legacy_retriever_restores_context_and_exposes_failures(use_async, unavailable):
    plan = replace(safe_default_plan(), retry_budget=0)
    previous = hybrid.RetrievalExecutionInfo(identity="previous", statuses=(), degraded=True)
    token = hybrid._request_execution_info.set(previous)

    class Retriever:
        def retrieve(self, query, top_k=None, filter_expr=None):
            if unavailable:
                raise RuntimeError("backend unavailable")
            return [_doc()]

        async def aretrieve(self, query, top_k=None, filter_expr=None):
            return self.retrieve(query, top_k, filter_expr)

    try:
        workflow = RetrievalWorkflow(
            retriever=Retriever(), planner=SimpleNamespace(plan=lambda *a, **k: plan)
        )
        result = (
            asyncio.run(workflow.aretrieve("query")) if use_async else workflow.retrieve("query")
        )
        assert hybrid.get_current_retrieval_execution_info() is previous
    finally:
        hybrid._request_execution_info.reset(token)
    assert result.degraded is unavailable
    assert result.should_generate is not unavailable
    assert result.diagnostics["primary_channel_status"] == {}
    assert result.diagnostics["retrieval_identity"] != "previous"


def test_blocked_async_transform_allows_other_coroutines_to_advance(monkeypatch):
    async def scenario():
        entered = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()

        def transform(query):
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(5)
            return [query]

        monkeypatch.setattr("core.retrieval.query_transform.multi_query_expand", transform)
        plan = replace(safe_default_plan(), query_transform="multi_query", retry_budget=0)
        workflow = RetrievalWorkflow(
            retriever=SimpleNamespace(retrieve=lambda *a, **k: [_doc()]),
            planner=SimpleNamespace(plan=lambda *a, **k: plan),
        )
        task = asyncio.create_task(workflow.aretrieve("query"))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            assert not task.done()
        finally:
            release.set()
        assert (await asyncio.wait_for(task, 5)).should_generate is True

    asyncio.run(scenario())


def test_async_transform_runs_outside_the_event_loop(monkeypatch):
    observed = []

    def transform(query):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            observed.append("worker")
        else:
            observed.append("event_loop")
        raise RuntimeError("transform unavailable")

    monkeypatch.setattr("core.retrieval.query_transform.multi_query_expand", transform)
    plan = replace(safe_default_plan(), query_transform="multi_query", retry_budget=0)
    seen = []

    class Retriever:
        async def aretrieve(self, query, **kwargs):
            seen.append(query)
            return [_doc(query)]

    workflow = RetrievalWorkflow(
        retriever=Retriever(), planner=SimpleNamespace(plan=lambda *a, **k: plan)
    )
    result = asyncio.run(workflow.aretrieve("original"))
    assert observed == ["worker"]
    assert seen == ["original"]
    assert result.documents[0].page_content == "original"


@pytest.mark.parametrize("use_async", [False, True])
def test_disabled_raptor_stays_disabled_during_retry(monkeypatch, use_async):
    monkeypatch.setenv("RAPTOR_ENABLED", "false")
    calls = []

    def get_store():
        calls.append(True)
        raise RuntimeError("disabled RAPTOR must not be instantiated")

    monkeypatch.setattr("core.retrieval.raptor_store.get_raptor_store", get_store)
    workflow = RetrievalWorkflow(retriever=SimpleNamespace(retrieve=lambda *a, **k: []))
    result = (
        asyncio.run(workflow.aretrieve("总结全文")) if use_async else workflow.retrieve("总结全文")
    )
    assert calls == []
    assert result.plan.use_raptor is False
    assert result.plan.summary_weight == 0
    assert result.should_generate is False


def test_enabled_raptor_remains_available_on_retry(monkeypatch):
    monkeypatch.setenv("RAPTOR_ENABLED", "true")
    plan = RetrievalPlanner().plan("总结全文").for_retry("enable_raptor")
    assert plan.use_raptor is True
    assert plan.summary_weight > 0


def test_sync_and_async_threads_preserve_explicit_ppr_plan(retrievers, monkeypatch):
    from core.retrieval.query_representation import QueryRepresentation

    monkeypatch.setenv("RETRIEVAL_CACHE_ENABLED", "false")
    retriever = retrievers(enable_graph=True, enable_parallel=True, enable_dense=False)
    monkeypatch.setenv("RETRIEVAL_CACHE_ENABLED", "false")
    monkeypatch.setattr(
        retriever,
        "_prepare_query_representation",
        lambda query: QueryRepresentation(dense=[0.1, 0.2]),
    )
    seen = []

    def graph(query, **kwargs):
        seen.append((kwargs.get("use_ppr", False), kwargs.get("facets", ())))
        return []

    monkeypatch.setattr(
        "core.retrieval.graph_retriever.get_graph_retriever",
        lambda: SimpleNamespace(retrieve=graph),
    )
    plan = replace(safe_default_plan(), use_ppr=True, graph_weight=0.3, facets=("facet",))
    retriever.retrieve("sync", plan=plan)
    asyncio.run(retriever.aretrieve("async", plan=plan))
    assert seen == [(True, ("facet",)), (True, ("facet",))]


@pytest.mark.parametrize("kind", ["flag", "auto"])
@pytest.mark.parametrize("failure", [False, True])
def test_bge_concurrent_initialization_waits_for_complete_result(
    tmp_path, monkeypatch, kind, failure
):
    from models.bge_m3_embeddings import BGEM3Embeddings

    embedding = BGEM3Embeddings(str(tmp_path), device="cpu")
    entered = threading.Event()
    release = threading.Event()
    second_started = threading.Event()
    loaded = SimpleNamespace(to=lambda device: loaded, eval=lambda: None)
    tokenizer = object()
    calls = []

    def construct(*args, **kwargs):
        calls.append(True)
        if kind == "flag":
            entered.set()
            assert release.wait(5)
            if failure:
                raise RuntimeError("flag initialization unavailable")
        return loaded

    def tokenize(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        if failure:
            raise RuntimeError("tokenizer initialization unavailable")
        return tokenizer

    monkeypatch.setattr("models.flagembedding_dependency.require_flagembedding", lambda **k: None)
    monkeypatch.setitem(sys.modules, "FlagEmbedding", SimpleNamespace(BGEM3FlagModel=construct))
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(float16="float16", float32="float32"))
    monkeypatch.setitem(
        sys.modules,
        "transformers",
        SimpleNamespace(
            AutoModel=SimpleNamespace(from_pretrained=construct),
            AutoTokenizer=SimpleNamespace(from_pretrained=tokenize),
        ),
    )
    ensure = getattr(embedding, f"_ensure_{kind}_model")

    def second():
        second_started.set()
        return ensure()

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(ensure)
        assert entered.wait(5)
        other = pool.submit(second)
        try:
            assert second_started.wait(5)
            with pytest.raises(concurrent.futures.TimeoutError):
                other.result(timeout=0.1)
        finally:
            release.set()
        if failure:
            for future in (first, other):
                with pytest.raises(RuntimeError):
                    future.result(timeout=5)
            assert getattr(embedding, f"_{kind}_model") is None
            assert embedding._tokenizer is None
        else:
            expected = loaded if kind == "flag" else (loaded, tokenizer)
            assert first.result(timeout=5) == expected
            assert other.result(timeout=5) == expected
    assert calls == [True]


def test_flag_initialization_failure_remains_sticky(tmp_path, monkeypatch):
    from core.retrieval.query_representation import QueryRepresentationProvider
    from models.bge_m3_embeddings import BGEM3Embeddings

    calls = []

    def fail(*args, **kwargs):
        calls.append(True)
        raise RuntimeError("model unavailable")

    monkeypatch.setattr("models.flagembedding_dependency.require_flagembedding", lambda **k: None)
    monkeypatch.setitem(sys.modules, "FlagEmbedding", SimpleNamespace(BGEM3FlagModel=fail))
    embedding = BGEM3Embeddings(str(tmp_path), device="cpu")
    provider = QueryRepresentationProvider(embedding)
    for _ in range(2):
        result = provider.encode("query")
        assert result.degraded is True
        assert result.dense is result.sparse is None
    assert calls == [True]


def test_explicit_llm_model_overrides_configured_default(monkeypatch):
    import models.llm_models as llm_models

    monkeypatch.setattr(llm_models, "LLM_MODEL", "default-model")
    monkeypatch.setattr(llm_models, "ChatOpenAI", lambda **kwargs: kwargs)
    assert llm_models.LLMConfig().model_name == "default-model"
    assert llm_models.LLMConfig(model_name="explicit-model").model_name == "explicit-model"
    assert llm_models.create_custom_llm(model_name="custom-model")["model"] == "custom-model"
