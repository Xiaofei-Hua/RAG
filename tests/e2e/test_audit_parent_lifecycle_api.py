"""Upload and delete include parent content in the persistent lifecycle."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


def _indexes(monkeypatch):
    from api.routers import documents as route

    inserted = []
    manager = SimpleNamespace(
        query=lambda **kwargs: [],
        add_documents=lambda documents: (
            inserted.extend(documents)
            or {
                "inserted": len(documents),
                "failed": 0,
                "total": len(documents),
                "write_outcome_unknown": False,
            }
        ),
        delete_document_rows=Mock(),
        verify_documents=lambda docs: True,
    )
    monkeypatch.setattr("documents.milvus_db.get_milvus_manager", lambda: manager)
    monkeypatch.setattr(
        "core.retrieval.bm25_retriever.get_bm25_retriever",
        lambda: SimpleNamespace(
            add_documents=lambda documents: None,
            remove_by_source=lambda source: None,
        ),
    )
    monkeypatch.setenv("CONTEXTUAL_INDEX_ENABLED", "false")
    for name in ("_extract_graph_if_enabled", "_build_raptor_if_enabled"):
        monkeypatch.setattr(route, name, lambda *args: None)
    for name in (
        "_remove_graph_if_enabled",
        "_remove_raptor_if_present",
        "_remove_visual_if_present",
    ):
        monkeypatch.setattr(route, name, lambda *args: True)
    return inserted


def test_uploaded_markdown_parent_source_matches_registry_and_deletes(client, monkeypatch):
    from documents.markdown_parser import MarkdownParser, MarkdownParserConfig
    from documents.parent_store import get_parent_store

    parser = MarkdownParser(config=MarkdownParserConfig(use_tiktoken=False))
    monkeypatch.setattr("documents.markdown_parser.MarkdownParser", lambda: parser)
    inserted = _indexes(monkeypatch)
    response = client.post(
        "/api/documents/upload",
        files={
            "file": ("manual.md", b"# Limits\n\nActive parent content.", "text/markdown"),
        },
    )
    assert response.status_code == 200
    doc_id = response.json()["id"]
    parents = get_parent_store()
    assert inserted and parents.list_all()
    assert {row["source"] for row in parents.list_all()} == {"manual.md"}
    assert all(parents.get(doc.metadata["parent_id"]) for doc in inserted)
    assert client.delete(f"/api/documents/{doc_id}").status_code == 200
    assert parents.list_all() == []


@pytest.mark.parametrize("legacy", [False, True])
def test_delete_removes_only_owned_parents_and_migration_cannot_restore_them(
    client,
    monkeypatch,
    legacy,
):
    from api.routers import documents as route
    from documents.parent_store import get_parent_store
    from scripts.migrate_embedding_collection import rebuild_collection

    _indexes(monkeypatch)
    registry, parents = route.get_document_registry(), get_parent_store()
    registry.put("remove", "manual.md", "indexed", 1, 1, 10, "hash")
    source = "/previous/upload-directory/remove_manual.md" if legacy else "manual.md"
    parents.store("owned", "deleted content", source=source)
    parents.store("unrelated", "unrelated content", source="/unrelated/manual.md")
    assert client.delete("/api/documents/remove").status_code == 200
    assert parents.get("owned") is None
    assert parents.get("unrelated") is not None
    monkeypatch.setattr(
        "documents.milvus_db.MilvusManager", Mock(side_effect=AssertionError("no target"))
    )
    with pytest.raises(ValueError, match="active registered"):
        rebuild_collection("parent-lifecycle-target", ["deleted"])


def test_parent_cleanup_failure_rolls_back_and_preserves_retry_identity(client, monkeypatch):
    from api.routers import documents as route
    from core.retrieval.cache import get_retrieval_cache_version
    from documents.parent_store import get_parent_store

    _indexes(monkeypatch)
    registry, parents = route.get_document_registry(), get_parent_store()
    registry.put("remove", "manual.md", "indexed", 2, 1, 10, "hash")
    for parent_id in ("first", "second"):
        parents.store(parent_id, "content", source="manual.md")
    parents._conn.execute("""CREATE TRIGGER block_parent_delete BEFORE DELETE ON parents
        WHEN OLD.parent_id = 'second' BEGIN SELECT RAISE(ABORT, 'fixture unavailable'); END""")
    parents._conn.commit()
    cache_version = get_retrieval_cache_version()
    assert client.delete("/api/documents/remove").status_code == 503
    assert get_retrieval_cache_version() > cache_version
    assert registry.get("remove") is not None
    assert len(parents.list_all()) == 2
    parents._conn.execute("DROP TRIGGER block_parent_delete")
    parents._conn.commit()
    assert client.delete("/api/documents/remove").status_code == 200
    assert registry.get("remove") is None and parents.list_all() == []


@pytest.mark.parametrize("file_hash", ["hash", ""])
def test_delete_clears_legacy_repository_markdown_from_sparse_index(client, monkeypatch, file_hash):
    from langchain_core.documents import Document

    from api.routers import documents as route
    from core.retrieval.bm25_retriever import BM25Retriever
    from documents.parent_store import get_parent_store

    _indexes(monkeypatch)
    registry, parents = route.get_document_registry(), get_parent_store()
    registry.put("remove", "manual.md", "indexed", 1, 1, 10, file_hash)
    monkeypatch.setattr(
        route, "LEGACY_MD_DIR", str(Path(route.__file__).resolve().parents[2] / "md")
    )
    source = str(Path(route.LEGACY_MD_DIR) / "manual.md")
    dense_sources = [source]

    def delete_dense(identity, sources):
        if identity == "remove" and source in sources:
            dense_sources.clear()
        return {"delete_count": 1}

    monkeypatch.setattr(
        "documents.milvus_db.get_milvus_manager",
        lambda: SimpleNamespace(
            delete_document_rows=delete_dense,
        ),
    )
    parents.store("owned", "sparse lifecycle evidence", source=source)
    sparse = BM25Retriever()
    sparse.add_documents(
        [Document(page_content="sparse lifecycle evidence", metadata={"source": source})]
    )
    monkeypatch.setattr("core.retrieval.bm25_retriever.get_bm25_retriever", lambda: sparse)
    assert sparse.retrieve("lifecycle")

    assert client.delete("/api/documents/remove").status_code == 200

    assert dense_sources == []
    assert sparse.retrieve("lifecycle") == []
    assert parents.get("owned") is None and registry.get("remove") is None
