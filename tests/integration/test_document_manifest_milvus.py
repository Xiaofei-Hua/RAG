"""Exercise publication manifests and deletion against an isolated Milvus Lite DB."""

from types import SimpleNamespace

from langchain_core.documents import Document


def test_vector_search_preserves_revision_applicability(tmp_path, tmp_data_dir, monkeypatch):
    from core.retrieval.authority import structured_version_conflict
    from documents.milvus_db import MilvusConfig, MilvusManager

    manager = MilvusManager(
        MilvusConfig(
            uri=str(tmp_path / "scope.db"),
            collection_name="revisions",
            dense_dim=4,
            enable_sparse=False,
        )
    )
    vector = [1.0, 0.0, 0.0, 0.0]
    manager._embedding_fn = SimpleNamespace(embed_documents=lambda texts: [vector] * len(texts))
    monkeypatch.setattr(manager, "_embedding_model_name", lambda: "scope-test")
    monkeypatch.setattr(manager, "_assert_collection_compatible", lambda: None)
    docs = [
        Document(
            page_content=f"{family} {revision}",
            metadata={
                "source": family,
                "document_family": family,
                "revision": revision,
                "status": "active",
                "authority": "official",
                **({"applicability": area} if area else {}),
            },
        )
        for family, revision, area in [
            ("different", "1", "北区"),
            ("different", "2", "南区"),
            ("same", "1", "北区"),
            ("same", "2", "北区"),
            ("legacy", "1", None),
        ]
    ]
    try:
        assert manager.add_documents(docs, show_progress=False)["failed"] == 0
        for family, areas, conflict in [
            ("different", {"北区", "南区"}, False),
            ("same", {"北区"}, True),
            ("legacy", {None}, False),
        ]:
            hits = manager.search_by_vector(vector, filter_expr=f'source == "{family}"')
            assert {hit.metadata.get("applicability") for hit in hits} == areas
            assert (
                structured_version_conflict(
                    [Document(page_content=h.text, metadata=h.metadata) for h in hits]
                )
                is conflict
            )
    finally:
        manager.close()


def test_real_milvus_manifest_and_canonical_cleanup(tmp_path, tmp_data_dir, monkeypatch):
    from documents.milvus_db import MilvusConfig, MilvusManager

    manager = MilvusManager(
        MilvusConfig(
            uri=str(tmp_path / "real.db"),
            collection_name="manifest",
            dense_dim=2,
            enable_sparse=False,
        )
    )
    manager._embedding_fn = SimpleNamespace(
        embed_documents=lambda texts: [[1.0, 0.0] for _ in texts]
    )
    monkeypatch.setattr(manager, "_embedding_model_name", lambda: "manifest-test")
    monkeypatch.setattr(manager, "_assert_collection_compatible", lambda: None)
    first = [
        Document(
            page_content=f"chunk {i}",
            metadata={
                "source": "one.txt",
                "document_id": "one",
                "ingestion_generation": "gen",
                "file_hash": "same-content-hash",
                "chunk_id": str(i),
                "section": "Operating limits",
            },
        )
        for i in range(270)
    ]
    second = Document(
        page_content="other",
        metadata={
            "source": "two.txt",
            "document_id": "two",
            "ingestion_generation": "gen",
            "file_hash": "same-content-hash",
            "chunk_id": "other",
        },
    )
    same_source = Document(
        page_content="other identity",
        metadata={**second.metadata, "source": "one.txt", "chunk_id": "alias"},
    )
    legacy = Document(page_content="legacy", metadata={"source": "one.txt", "chunk_id": "legacy"})
    try:
        assert (
            manager.add_documents(first + [second, same_source, legacy], show_progress=False)[
                "failed"
            ]
            == 0
        )
        assert manager.verify_documents(first)
        from core.retrieval.citations import citation_snapshot

        stored = next(
            row for row in manager.iter_raw_documents() if row.get("document_id") == "one"
        )
        citation = citation_snapshot(stored["text"], stored)
        assert citation["section"] == "Operating limits"
        manager.delete_document_rows("one", ("one.txt",))
        remaining = list(manager.iter_raw_documents())
        assert len(remaining) == 2
        assert {row["document_id"] for row in remaining} == {"two"}
        manager.delete_document_rows("one", ("one.txt",))
        assert len(list(manager.iter_raw_documents())) == 2
    finally:
        manager.close()
