import asyncio

import pytest
from langchain_core.documents import Document


@pytest.mark.anyio
async def test_disabled_optional_indexes_preserve_native_result_without_worker(monkeypatch):
    from core.retrieval.hybrid_retriever import RetrievalExecutionInfo, _request_execution_info
    from core.retrieval.planner import RetrievalPlanner
    from core.retrieval.workflow import RetrievalWorkflow

    document = Document(page_content="reference")
    info = RetrievalExecutionInfo("isolation", ())

    class Backend:
        async def aretrieve(self, question, **options):
            _request_execution_info.set(info)
            return [document]

    calls = []
    original = asyncio.to_thread

    async def observe(operation, *args, **kwargs):
        calls.append(operation)
        return await original(operation, *args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", observe)
    plan = RetrievalPlanner().plan("reference")
    assert not plan.use_visual and not plan.use_raptor
    batch = await RetrievalWorkflow(Backend())._call_aretriever("reference", None, plan, "initial")

    assert batch.documents == [document]
    assert batch.executions == (info,)
    assert _request_execution_info.get() is None
    assert not calls


@pytest.mark.anyio
async def test_disabled_colbert_reuses_order_without_worker(monkeypatch):
    from core.retrieval.hybrid_retriever import HybridRetriever

    monkeypatch.setenv("COLBERT_RERANK_ENABLED", "false")
    documents = [Document(page_content="ranked")]

    async def unexpected_worker(*args, **kwargs):
        pytest.fail("disabled scorer occupied a worker")

    monkeypatch.setattr(asyncio, "to_thread", unexpected_worker)
    retriever = HybridRetriever()
    try:
        assert await retriever._acolbert_rerank(documents, 1) is documents
    finally:
        retriever.close()


def test_shutdown_releases_only_existing_retriever(monkeypatch):
    from unittest.mock import Mock

    from core.retrieval import hybrid_retriever as hybrid

    factory = Mock()
    monkeypatch.setattr(hybrid, "HybridRetriever", factory)
    monkeypatch.setattr(hybrid, "_hybrid_retriever", None)
    hybrid.reset_hybrid_retriever()
    factory.assert_not_called()
    retriever = hybrid.get_hybrid_retriever()
    hybrid.reset_hybrid_retriever()
    hybrid.reset_hybrid_retriever()
    retriever.close.assert_called_once_with()
    assert hybrid._hybrid_retriever is None
