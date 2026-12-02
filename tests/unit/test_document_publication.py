"""Only complete verified ingestion generations become publicly retrievable."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.documents import Document


def manager_for(monkeypatch, tmp_path, vectors, receipt):
    from documents.milvus_db import MilvusConfig, MilvusManager

    manager = MilvusManager(
        MilvusConfig(uri=str(tmp_path / "isolated.db"), dense_dim=2, enable_sparse=False)
    )
    manager._embedding_fn = SimpleNamespace(embed_documents=lambda _texts: vectors)
    manager._client = SimpleNamespace(insert=Mock(return_value=receipt), close=lambda: None)
    monkeypatch.setattr(manager, "_ensure_collection_loaded", lambda: None)
    monkeypatch.setattr(manager, "_assert_collection_compatible", lambda: None)
    return manager


@pytest.mark.parametrize(
    "vectors", [[[1, 0]], [[1, 0], [0, 0]], [[1, 0], [float("nan"), 1]], [[1, 0, 0], [1, 0, 0]]]
)
def test_incomplete_or_invalid_embeddings_never_insert(monkeypatch, tmp_path, vectors):
    manager = manager_for(monkeypatch, tmp_path, vectors, {"insert_count": 2, "ids": [1, 2]})
    try:
        result = manager.add_documents([Document(page_content="one"), Document(page_content="two")])
        assert result["inserted"] == 0 and result["failed"] == 2
        manager.client.insert.assert_not_called()
        assert result["write_outcome_unknown"] is False
    finally:
        manager.close()


@pytest.mark.parametrize(
    "receipt",
    [
        None,
        {},
        {"insert_count": 1, "ids": [1]},
        {"insert_count": 2, "ids": [1, 1]},
        {"insert_count": True, "ids": [1, 2]},
    ],
)
def test_bad_insert_receipt_is_not_full_success(monkeypatch, tmp_path, receipt):
    manager = manager_for(monkeypatch, tmp_path, [[1, 0], [1, 0]], receipt)
    try:
        result = manager.add_documents([Document(page_content="one"), Document(page_content="two")])
        assert result["inserted"] < 2
        assert result["failed"] > 0
        assert result["write_outcome_unknown"] is True
    finally:
        manager.close()


def test_complete_receipt_and_strong_manifest_readback(monkeypatch, tmp_path):
    manager = manager_for(
        monkeypatch, tmp_path, [[1, 0], [1, 0]], {"insert_count": 2, "ids": [1, 2]}
    )
    docs = [
        Document(
            page_content=str(i),
            metadata={
                "source": "manual.txt",
                "document_id": "doc",
                "ingestion_generation": "gen",
                "file_hash": "hash",
                "chunk_id": str(i),
            },
        )
        for i in range(2)
    ]
    rows = [dict(d.metadata) for d in docs]
    query = Mock(side_effect=[[{"count(*)": 2}], rows])
    manager.client.query = query
    try:
        assert manager.add_documents(docs)["inserted"] == 2
        assert manager.verify_documents(docs) is True
        assert all(call.kwargs["consistency_level"] == "Strong" for call in query.call_args_list)
        query.side_effect = [[{"count(*)": 2}], [rows[0], rows[0]]]
        with pytest.raises(ValueError):
            manager.verify_documents(docs)
    finally:
        manager.close()


@pytest.fixture
def publication(tmp_path, monkeypatch):
    from documents.document_registry import DocumentRegistry

    path = str(tmp_path / "registry.db")
    writer, reader = DocumentRegistry(path), DocumentRegistry(path)
    monkeypatch.setattr("documents.document_registry.get_document_registry", lambda: reader)
    writer.put("doc", "manual.txt", "indexed", 2, 1, 20, "hash")
    yield writer, reader
    writer.close()
    reader.close()


def managed(generation="one"):
    return Document(
        page_content="manual fact",
        metadata={
            "source": "manual.txt",
            "document_id": "doc",
            "ingestion_generation": generation,
            "file_hash": "hash",
            "chunk_id": "chunk",
        },
    )


def test_publication_revocation_survives_connection_cache_and_tombstone(publication):
    from documents.publication import select_visible

    writer, reader = publication
    document = managed()
    writer.begin_ingestion("doc", "one")
    assert select_visible([document]).documents == []
    writer.set_manifest("doc", "one", ["chunk"])
    writer.publish_ingestion("doc", "one")
    assert select_visible([document]).documents == [document]
    assert reader.get("doc")["chunks"] == 1
    writer.begin_ingestion("doc", "two")
    assert select_visible([document]).documents == []
    writer.set_manifest("doc", "two", ["chunk"])
    writer.publish_ingestion("doc", "two")
    assert select_visible([document, managed("two")]).documents == [managed("two")]
    writer.retire("doc")
    assert select_visible([managed("two")]).documents == []
    writer.delete("doc")
    assert select_visible([managed("two")]).documents == []
    assert (
        select_visible(
            [Document(page_content="washed", metadata={"source": "manual.txt"})]
        ).documents
        == []
    )


def test_missing_identity_cannot_be_washed_to_legacy(publication):
    from documents.publication import select_visible

    writer, _ = publication
    legacy = Document(page_content="old", metadata={"source": "manual.txt"})
    assert select_visible([legacy]).documents == [legacy]
    writer.begin_ingestion("doc", "one")
    writer.set_manifest("doc", "one", ["chunk"])
    writer.publish_ingestion("doc", "one")
    assert select_visible([legacy]).documents == []
    unrelated = Document(page_content="legacy", metadata={"source": "/unrelated/manual.txt"})
    assert select_visible([unrelated]).documents == [unrelated]


def test_unavailable_publication_is_not_healthy_empty(publication):
    from documents.publication import select_visible

    _, reader = publication
    reader.close()
    selection = select_visible([managed()])
    assert selection.documents == []
    assert selection.available is False
    assert selection.reason == "publication_unavailable"


def test_generation_manifest_cannot_publish_empty_or_stale_attempt(publication):
    writer, _ = publication
    writer.begin_ingestion("doc", "one")
    with pytest.raises(ValueError):
        writer.publish_ingestion("doc", "one")
    with pytest.raises(ValueError):
        writer.set_manifest("doc", "one", ["same", "same"])
    writer.begin_ingestion("doc", "two")
    with pytest.raises(ValueError):
        writer.set_manifest("doc", "one", ["chunk"])


def publish(writer):
    writer.begin_ingestion("doc", "one")
    writer.set_manifest("doc", "one", ["chunk"])
    writer.publish_ingestion("doc", "one")


def test_dense_and_sparse_conversion_filters_managed_hits(publication, monkeypatch, tmp_path):
    writer, reader = publication
    publish(writer)
    manager = manager_for(monkeypatch, tmp_path, [], {})
    hit = [[{"id": 1, "distance": 0.8, "entity": {**managed().metadata, "text": "fact"}}]]
    try:
        assert len(manager._convert_search_results(hit)) == 1
        writer.retire("doc")
        assert manager._convert_search_results(hit) == []
        reader.close()
        from documents.publication import PublicationUnavailable

        with pytest.raises(PublicationUnavailable):
            manager._convert_search_results(hit)
    finally:
        manager.close()


def test_bm25_and_warm_hybrid_cache_recheck_publication(publication, monkeypatch):
    import asyncio

    from core.retrieval.bm25_retriever import BM25Retriever
    from core.retrieval.cache import get_retrieval_cache
    from core.retrieval.hybrid_retriever import (
        HybridRetriever,
        HybridRetrieverConfig,
        get_current_retrieval_execution_info,
    )
    from documents.milvus_db import SearchResult

    writer, _ = publication
    publish(writer)
    document = managed()
    sparse = BM25Retriever()
    monkeypatch.setattr(sparse, "_tokenize", lambda text: text.split())
    sparse.add_documents([document])
    dense = SimpleNamespace(
        config=SimpleNamespace(uri="memory", collection_name="publication-test"),
        _embedding_model_name=lambda: "fake-publication-model",
        search=lambda *args, **kw: [
            SearchResult(id=1, text=document.page_content, score=0.9, metadata=document.metadata)
        ],
    )
    retriever = HybridRetriever(
        dense_manager=dense,
        sparse_retriever=sparse,
        config=HybridRetrieverConfig(
            enable_native_sparse=False,
            enable_reranker=False,
            enable_mmr=False,
            enable_time_decay=False,
            enable_graph=False,
            enable_parallel=False,
        ),
    )
    cache = get_retrieval_cache()
    cache.clear()
    try:
        assert sparse.retrieve("manual")
        assert retriever.retrieve("manual")
        assert retriever.retrieve("manual")
        assert get_current_retrieval_execution_info().cache_hit
        assert asyncio.run(retriever.aretrieve("manual"))
        writer.retire("doc")
        assert sparse.retrieve("manual") == []
        assert retriever.retrieve("manual") == []
        info = get_current_retrieval_execution_info()
        assert info.degraded and dict(info.statuses)["publication"] == "publication_filtered"
        assert asyncio.run(retriever.aretrieve("manual")) == []
    finally:
        retriever.close()
        cache.clear()


def test_final_context_and_workflow_never_restore_withdrawn_content(publication, monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock

    from core.retrieval.corrective import EvidenceState
    from core.retrieval.evidence import documents_to_evidence, prepare_evidence
    from core.retrieval.workflow import RetrievalWorkflow, RetrievalWorkflowResult

    writer, _ = publication
    publish(writer)
    evidence = documents_to_evidence([managed()])
    result = RetrievalWorkflowResult([managed()], None, EvidenceState.ACCEPT, True, None, False, {})
    workflow = RetrievalWorkflow()
    monkeypatch.setattr(workflow, "_retrieve", lambda *args, **kw: result)
    monkeypatch.setattr(workflow, "_aretrieve", AsyncMock(return_value=result))
    writer.retire("doc")
    prepared = prepare_evidence(evidence, token_budget=1000)
    assert prepared["evidence"] == []
    assert prepared["degraded"] is True
    for filtered in [
        workflow.retrieve("q", include_corrections=False),
        asyncio.run(workflow.aretrieve("q", include_corrections=False)),
    ]:
        assert filtered.documents == [] and not filtered.should_generate
        assert filtered.degraded
        assert filtered.diagnostics["publication"]["reason"] == "publication_filtered"


def test_publication_reads_and_parses_manifest_once_per_document(publication, monkeypatch):
    from documents import document_registry as module

    writer, reader = publication
    chunks = [str(i) for i in range(200)]
    writer.begin_ingestion("doc", "one")
    writer.set_manifest("doc", "one", chunks)
    writer.publish_ingestion("doc", "one")
    loads = Mock(wraps=module.json.loads)
    monkeypatch.setattr(module.json, "loads", loads)
    statements = []
    reader._conn.set_trace_callback(statements.append)
    docs = [{**managed().metadata, "chunk_id": c} for c in chunks]
    assert all(reader.visible_metadata(docs))
    assert loads.call_count == 1
    assert len([s for s in statements if "document_publication" in s and "SELECT" in s]) == 1
    writer.retire("doc")
    assert not any(reader.visible_metadata(docs))


def test_first_sparse_hydration_preserves_old_and_new_documents(monkeypatch):
    from core.retrieval.bm25_retriever import BM25Retriever
    from core.retrieval.hybrid_retriever import HybridRetriever, HybridRetrieverConfig

    sparse = BM25Retriever()
    monkeypatch.setattr(sparse, "_tokenize", lambda text: text.split())
    old = Document(page_content="quartz old", metadata={"source": "old.txt", "chunk_id": "old"})
    new = Document(page_content="quartz new", metadata={"source": "new.txt", "chunk_id": "new"})
    sparse.add_documents([new])
    iterator = Mock(return_value=iter([{**d.metadata, "text": d.page_content} for d in [old, new]]))
    retriever = HybridRetriever(
        dense_manager=SimpleNamespace(iter_raw_documents=iterator),
        sparse_retriever=sparse,
        config=HybridRetrieverConfig(),
    )
    try:
        assert {
            r.document.metadata["source"] for r in retriever.sparse_retriever.retrieve("quartz")
        } == {"old.txt", "new.txt"}
        assert retriever.sparse_retriever.stats["document_count"] == 2
        assert iterator.call_count == 1
    finally:
        retriever.close()


def test_hydration_then_incremental_publish_does_not_duplicate_managed_chunks(monkeypatch):
    from core.retrieval.bm25_retriever import BM25Retriever

    sparse = BM25Retriever()
    monkeypatch.setattr(sparse, "_tokenize", lambda text: text.split())
    document = managed()
    sparse.ensure_hydrated(lambda: [document])
    sparse.add_documents([document, document])
    assert sparse.stats["document_count"] == 1


def test_optional_unversioned_hits_are_filtered_before_fusion(publication, monkeypatch):
    from core.retrieval.workflow import RetrievalWorkflow

    writer, _ = publication
    publish(writer)
    primary = managed()
    unknown = Document(page_content="old derived text", metadata={"source": "manual.txt"})
    monkeypatch.setattr(
        "core.retrieval.raptor_store.get_raptor_store",
        lambda: SimpleNamespace(
            retrieve=lambda *args, **kwargs: SimpleNamespace(documents=[unknown])
        ),
    )
    plan = SimpleNamespace(
        dense_weight=1,
        sparse_weight=1,
        graph_weight=0,
        use_raptor=True,
        summary_weight=1,
        use_visual=False,
        visual_weight=0,
        rerank_k=8,
        final_k=1,
    )
    workflow = RetrievalWorkflow(
        retriever=SimpleNamespace(retrieve=lambda *args, **kwargs: [primary])
    )
    batch = workflow._call_retriever("manual", None, plan, "initial")
    assert batch.documents == [primary]
    assert batch.executions[0].degraded is True
    assert dict(batch.executions[0].statuses)["raptor_publication"] == "publication_filtered"


@pytest.mark.parametrize("asynchronous", [False, True])
def test_graph_unversioned_hit_cannot_crowd_out_dense(publication, monkeypatch, asynchronous):
    import asyncio
    from unittest.mock import AsyncMock

    from core.retrieval.hybrid_retriever import (
        HybridRetriever,
        HybridRetrieverConfig,
        RetrievalResult,
        get_current_retrieval_execution_info,
    )

    writer, _ = publication
    publish(writer)
    primary = managed()
    stale = Document(page_content="stale graph", metadata={"source": "manual.txt"})
    retriever = HybridRetriever(
        config=HybridRetrieverConfig(
            enable_graph=True,
            graph_weight=100,
            enable_sparse=False,
            enable_reranker=False,
            enable_mmr=False,
            enable_time_decay=False,
        )
    )
    channels = (
        [RetrievalResult(document=primary, score=1, source="dense", rank=1)],
        [],
        [RetrievalResult(document=stale, score=1, source="graph", rank=1)],
    )
    monkeypatch.setattr(retriever, "_parallel_retrieve", lambda *args: channels)
    monkeypatch.setattr(retriever, "_aparallel_retrieve", AsyncMock(return_value=channels))
    monkeypatch.setattr(retriever, "_cache_get", lambda *args: None)
    monkeypatch.setattr(retriever, "_cache_put", lambda *args: None)

    async def run():
        docs = await retriever.aretrieve("manual", top_k=1)
        return docs, get_current_retrieval_execution_info()

    try:
        if asynchronous:
            docs, info = asyncio.run(run())
        else:
            docs = retriever.retrieve("manual", top_k=1)
            info = get_current_retrieval_execution_info()
        assert [doc.page_content for doc in docs] == [primary.page_content]
        assert info.degraded and info.channel_status["graph"] == "publication_filtered"
    finally:
        retriever.close()


def test_original_storage_rejects_identity_alias_and_corruption(tmp_path, monkeypatch):
    import hashlib

    from documents import originals

    monkeypatch.setattr(originals, "DOCUMENT_ASSET_DIR", str(tmp_path))
    content = b"original"
    row = {"id": "one", "file_hash": hashlib.sha256(content).hexdigest(), "filename": "manual.txt"}
    saved = originals.save_original(row, content)
    (tmp_path / "alias").symlink_to(saved.parent, target_is_directory=True)
    with pytest.raises(ValueError):
        originals.read_original({**row, "id": "alias"})
    saved.write_bytes(b"corrupted")
    with pytest.raises(ValueError):
        originals.read_original(row)


@pytest.mark.parametrize("entry", ["sync", "async", "stream", "thinking"])
def test_final_registry_failure_remains_unknown_at_answer_entry(publication, monkeypatch, entry):
    import asyncio
    from unittest.mock import AsyncMock

    from langchain_core.messages import HumanMessage

    from agent.skills.base import SkillContext
    from agent.skills.generate.skill import GenerateSkill
    from core import fast_mode
    from core.retrieval.corrective import EvidenceState
    from core.retrieval.evidence import documents_to_evidence
    from core.retrieval.workflow import RetrievalWorkflowResult

    writer, reader = publication
    publish(writer)
    doc = managed()
    outcome = RetrievalWorkflowResult(
        [doc],
        None,
        EvidenceState.ACCEPT,
        True,
        None,
        False,
        {"state": "accept", "should_generate": True},
    )
    monkeypatch.setattr(fast_mode, "_retrieve_sync", lambda *_args: ([doc], outcome))
    monkeypatch.setattr(fast_mode, "_retrieve_async", AsyncMock(return_value=([doc], outcome)))
    reader.close()
    if entry == "thinking":
        result = GenerateSkill().execute(
            SkillContext(
                messages=[HumanMessage(content="manual")],
                shared_state={
                    "retrieval_evidence": documents_to_evidence([doc]),
                    "retrieval_diagnostics": outcome.diagnostics,
                },
            )
        )
        assert result.metadata["confidence"] is None
        assert result.metadata["degraded"] is True
        diagnostics = result.state_updates["shared_state"]["generation_coverage"]
    elif entry == "stream":

        async def collect():
            return [event async for event in fast_mode.fast_generate_stream("manual")]

        events = asyncio.run(collect())
        diagnostics = events[-1].get("retrieval_diagnostics")
    else:
        result = (
            fast_mode.fast_generate("manual")
            if entry == "sync"
            else asyncio.run(fast_mode.fast_generate_async("manual"))
        )
        diagnostics = result.retrieval_diagnostics
    assert diagnostics is not None and diagnostics["degraded"] is True
    assert diagnostics["publication"]["available"] is False
    assert diagnostics["publication"]["reason"] == "publication_unavailable"


def test_candidates_share_one_publication_read_per_batch(publication):
    writer, reader = publication
    publish(writer)
    writer.put("pending", "pending.txt", "processing", 0, 1, 20, "pending-hash")
    cases = [
        (managed().metadata, True),
        (managed("stale").metadata, False),
        ({"source": "manual.txt"}, False),
        ({"source": "other.txt", "file_hash": "hash"}, False),
        ({"source": "other.txt", "file_hash": "pending-hash"}, False),
        ({"source": "pending.txt"}, False),
        ({"file_hash": "legacy-hash"}, True),
        ({"document_id": "missing"}, False),
    ] + [({"source": f"source-{i}"}, True) for i in range(250)]
    queries = []
    reader._conn.set_trace_callback(queries.append)
    try:
        assert reader.visible_metadata([m for m, _ in cases]) == [ok for _, ok in cases]
    finally:
        reader._conn.set_trace_callback(None)
    assert len([q for q in queries if q not in ("BEGIN", "COMMIT")]) == 2


@pytest.mark.parametrize(
    "variant",
    [
        "complete",
        "missing",
        "old",
        "ambiguous",
        "expanded",
        "other_source",
        "tool",
        "unknown",
        "history",
        "checkpoint_history",
        "substring",
        "storage_prefix",
        "legacy_id",
        "oversize",
    ],
)
def test_only_a_fully_read_named_record_can_skip_another_search(publication, monkeypatch, variant):
    from langchain_core.messages import HumanMessage

    from agent.skills.base import SkillContext
    from agent.skills.grade.skill import GradeSkill
    from core.retrieval.evidence import documents_to_evidence

    monkeypatch.setenv("PERSONAL_RAG_CONTROL_ENABLED", "true")
    writer, _ = publication
    import hashlib

    text = "The box contains a second cable labelled as spare."
    chunk_id = hashlib.sha256(f"doc:0:{text}".encode()).hexdigest()[:32]
    if variant == "legacy_id":
        chunk_id = "chunk"
    writer.begin_ingestion("doc", "one")
    writer.set_manifest("doc", "one", [chunk_id, "second"] if variant == "missing" else [chunk_id])
    writer.publish_ingestion("doc", "one")
    if variant == "ambiguous":
        writer.put("copy", "manual.txt", "indexed", 1, 1, 30, "other")
        writer.begin_ingestion("copy", "copy1")
        writer.set_manifest("copy", "copy1", ["other"])
        writer.publish_ingestion("copy", "copy1")
    doc = managed("old" if variant == "old" else "one")
    doc.metadata["chunk_id"] = chunk_id
    doc.page_content = text[:13] if variant == "storage_prefix" else text
    if variant == "expanded":
        doc.metadata["child_evidence"] = {"content": "subset"}
    if variant == "oversize":
        doc.page_content = "material " * 750
    state = {
        "retrieval_diagnostics": {
            "state": "accept",
            "should_generate": True,
            "degraded": variant == "unknown",
        },
        "retrieval_evidence": documents_to_evidence([doc]),
    }
    if variant == "history":
        state["conversation_history"] = [HumanMessage(content="previous request")]
    question = {
        "substring": "According to oldmanual.txt, what is the storage temperature?",
        "tool": "Read manual.txt, then use the calculator for the total.",
        "other_source": "According to manual.txt and other.txt, what is the threshold?",
    }.get(variant, "According to manual.txt, what is the storage temperature?")
    ctx = SkillContext(messages=[HumanMessage(content=question)], shared_state=state)
    if variant == "checkpoint_history":
        ctx.messages.insert(0, HumanMessage(content="previous request in this thread"))
    decision = GradeSkill()._prepare_grade(ctx)
    if variant == "complete":
        assert decision.next_action == "generate" and decision.metadata["complete_named_source"]
    else:
        assert isinstance(decision, tuple)
