"""Parent ownership and migration cannot resurrect deleted source content."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest


def _migration_fakes(monkeypatch):
    calls = {"created": 0, "documents": []}

    class Manager:
        def __init__(self, config):
            self.client = SimpleNamespace(
                list_collections=lambda: [], drop_collection=lambda _: None
            )

        def create_collection(self, **kwargs):
            calls["created"] += 1

        def add_documents(self, documents, **kwargs):
            calls["documents"] = documents
            return {"inserted": len(documents), "failed": 0}

        def collection_compatibility(self):
            return {"compatible": True}

        def search(self, *args, **kwargs):
            return [object()]

        def close(self):
            pass

    monkeypatch.setattr("documents.milvus_db.MilvusManager", Manager)
    monkeypatch.setattr("api.routers.documents._split_documents", lambda documents: documents)
    monkeypatch.setattr("utils.env_utils.COLLECTION_NAME", "active")
    monkeypatch.setattr(
        "utils.env_utils.resolve_embedding_settings",
        lambda: SimpleNamespace(
            provider="api",
            model="fixture",
            model_source="fixture",
            dimension=2,
            sparse_enabled=False,
        ),
    )
    return calls


def _register(registry, doc_id, filename, status="indexed"):
    registry.put(doc_id, filename, status, 1, 1, 10, "hash-" + doc_id)


@pytest.mark.parametrize("legacy", [False, True])
def test_migration_rebuilds_only_active_owned_parents(monkeypatch, tmp_data_dir, legacy):
    from documents.document_registry import get_document_registry
    from documents.parent_store import get_parent_store
    from scripts.migrate_embedding_collection import rebuild_collection

    registry, parents = get_document_registry(), get_parent_store()
    _register(registry, "live", "manual.md")
    _register(registry, "failed", "failed.txt", status="failed")
    source = "/retired/upload-directory/live_manual.md" if legacy else "manual.md"
    parents.store("live-parent", "active content", source=source)
    parents.store("deleted-parent", "deleted content", source="deleted.txt")
    parents.store("failed-parent", "failed content", source="failed.txt")
    calls = _migration_fakes(monkeypatch)

    result = rebuild_collection("new-target", ["active"])

    assert result["source_parents"] == result["inserted"] == 1
    assert result["excluded_parent_count"] == 2
    assert [doc.page_content for doc in calls["documents"]] == ["active content"]
    assert calls["documents"][0].metadata["source"] == "manual.md"
    assert calls["created"] == 1


def test_migration_rejects_historical_orphans_before_creating_target(monkeypatch, tmp_data_dir):
    from documents.parent_store import get_parent_store
    from scripts.migrate_embedding_collection import rebuild_collection

    get_parent_store().store("deleted", "deleted content", source="removed.txt")
    calls = _migration_fakes(monkeypatch)
    with pytest.raises(ValueError, match="active registered"):
        rebuild_collection("new-target", ["deleted"])
    assert calls["created"] == 0 and calls["documents"] == []


def test_migration_preserves_registered_repository_markdown(monkeypatch, tmp_data_dir):
    from documents.document_registry import get_document_registry
    from documents.parent_store import get_parent_store
    from scripts.migrate_embedding_collection import rebuild_collection

    _register(get_document_registry(), "live", "manual.md")
    source = str(Path(__file__).resolve().parents[2] / "md" / "manual.md")
    get_parent_store().store("parent", "active content", source=source)
    calls = _migration_fakes(monkeypatch)
    assert rebuild_collection("new-target", ["active"])["inserted"] == 1
    assert calls["documents"][0].metadata["source"] == "manual.md"


def test_migration_rejects_ambiguous_legacy_identity(monkeypatch, tmp_data_dir):
    from documents.document_registry import get_document_registry
    from documents.parent_store import get_parent_store
    from scripts.migrate_embedding_collection import rebuild_collection

    registry = get_document_registry()
    _register(registry, "live", "manual.md")
    _register(registry, "other", "live_manual.md")
    get_parent_store().store("parent", "ambiguous content", source="/old/live_manual.md")
    calls = _migration_fakes(monkeypatch)
    with pytest.raises(ValueError, match="[Aa]mbiguous"):
        rebuild_collection("new-target", ["active"])
    assert calls["created"] == 0


def test_reindex_normalizes_children_and_exact_parent_references(
    monkeypatch, tmp_data_dir, tmp_path
):
    from api.routers import documents as route
    from documents.markdown_parser import MarkdownParser, MarkdownParserConfig
    from documents.parent_store import get_parent_store

    path = tmp_path / "manual.md"
    path.write_text("# Limits\n\nActive parent content.")
    parser = MarkdownParser(config=MarkdownParserConfig(use_tiktoken=False))
    monkeypatch.setattr("documents.markdown_parser.MarkdownParser", lambda: parser)
    monkeypatch.setattr(route, "LEGACY_MD_DIR", str(tmp_path))
    inserted = []
    monkeypatch.setattr(
        "documents.milvus_db.get_milvus_manager",
        lambda: SimpleNamespace(
            add_documents=lambda documents: (
                inserted.extend(documents)
                or {
                    "inserted": len(documents),
                    "failed": 0,
                    "total": len(documents),
                    "write_outcome_unknown": False,
                }
            ),
            query=lambda **kwargs: [],
            delete_document_rows=lambda *args: None,
            verify_documents=lambda docs: True,
        ),
    )
    monkeypatch.setattr(
        "core.retrieval.bm25_retriever.get_bm25_retriever",
        lambda: SimpleNamespace(
            clear=lambda: None,
            remove_by_source=lambda source: None,
            add_documents=lambda docs: None,
        ),
    )
    monkeypatch.setattr(route, "_build_raptor_if_enabled", lambda *args: None)
    monkeypatch.setenv("CONTEXTUAL_INDEX_ENABLED", "false")

    route._reindex_all()

    assert inserted and {doc.metadata["source"] for doc in inserted} == {"manual.md"}
    parents = get_parent_store()
    assert {row["source"] for row in parents.list_all()} == {"manual.md"}
    assert all(parents.get(doc.metadata["parent_id"]) for doc in inserted)


def test_tag_generation_publishes_each_parent_once_in_one_transaction(tmp_data_dir):
    from langchain_core.documents import Document

    from api.routers.documents import _tag_generation
    from documents.parent_store import get_parent_store

    store = get_parent_store()
    for raw_id in ("first", "second", "unrelated"):
        store.store(raw_id, f"text for {raw_id}", "temporary", title=raw_id)
    children = [
        Document(page_content=f"child {i}", metadata={"parent_id": raw})
        for i, raw in enumerate(["first"] * 20 + ["second", "missing"])
    ]
    statements = []
    store._conn.set_trace_callback(statements.append)
    try:
        _tag_generation(children, {"id": "doc", "filename": "new.txt", "file_hash": "h"}, "gen")
    finally:
        store._conn.set_trace_callback(None)

    assert statements.count("COMMIT") == 1
    ids = [c.metadata.get("parent_id") for c in children]
    assert len(set(ids[:20])) == 1 and ids[-2] != ids[0] and ids[-1] is None
    assert len({c.metadata["chunk_id"] for c in children}) == len(children)
    assert store.get(ids[0])["content"] == "text for first"
    assert store.get(ids[-2])["source"] == "new.txt"
    assert store.get("first") is None and store.get("second") is None
    assert store.get("unrelated")["source"] == "temporary"
