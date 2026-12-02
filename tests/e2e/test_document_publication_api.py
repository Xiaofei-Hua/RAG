"""Upload, recovery and original downloads share one publication boundary."""

import hashlib
from types import SimpleNamespace

import pytest


@pytest.fixture
def ingestion(client, monkeypatch):
    from api.routers import documents as route
    from core.retrieval.bm25_retriever import BM25Retriever
    from core.retrieval.hybrid_retriever import HybridRetriever, HybridRetrieverConfig
    from documents.milvus_db import SearchResult

    class Dense:
        config = SimpleNamespace(uri="memory", collection_name="publication-e2e")

        def _embedding_model_name(self):
            return "fake-publication-model"

        def __init__(self):
            self.documents = []
            self.partial = False
            self.bad_readback = False
            self.cleanup_fails = False
            self.next_id = 1

        def query(self, **kwargs):
            return [{**d.metadata, "text": d.page_content} for d in self.documents][
                : kwargs.get("limit", 100)
            ]

        def iter_raw_documents(self, filter_expr="id > 0"):
            yield from self.query(limit=len(self.documents))

        from documents.milvus_db import MilvusManager

        delete_document_rows = MilvusManager.delete_document_rows

        def add_documents(self, docs):
            kept = docs[:1] if self.partial else docs
            for doc in kept:
                doc.metadata["id"] = self.next_id
                self.next_id += 1
            self.documents.extend(kept)
            return {
                "inserted": len(kept),
                "failed": len(docs) - len(kept),
                "total": len(docs),
                "write_outcome_unknown": False,
            }

        def verify_documents(self, docs):
            if self.bad_readback:
                raise ValueError("incomplete readback")
            expected_id = docs[0].metadata["document_id"]
            assert {d.metadata["chunk_id"] for d in docs} == {
                d.metadata["chunk_id"]
                for d in self.documents
                if d.metadata["document_id"] == expected_id
            }
            return True

        def delete_by_filter(self, filter_expr="", **kwargs):
            if self.cleanup_fails:
                raise OSError("offline")
            import json

            expression = filter_expr
            if expression.startswith("id in "):
                ids = json.loads(expression.removeprefix("id in "))
                self.documents[:] = [d for d in self.documents if d.metadata["id"] not in ids]
            else:
                self.documents.clear()

        def search(self, query, top_k=5, **kwargs):
            return [
                SearchResult(id=i, text=d.page_content, score=0.9, metadata=d.metadata)
                for i, d in enumerate(self.documents)
            ][:top_k]

    dense, sparse = Dense(), BM25Retriever()
    monkeypatch.setattr(sparse, "_tokenize", lambda text: text.split())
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
    monkeypatch.setattr("documents.milvus_db.get_milvus_manager", lambda: dense)
    monkeypatch.setattr("core.retrieval.bm25_retriever.get_bm25_retriever", lambda: sparse)
    monkeypatch.setattr("core.retrieval.hybrid_retriever.get_hybrid_retriever", lambda: retriever)
    real_split = route._split_documents
    monkeypatch.setattr(route, "_split_documents", lambda documents: documents)
    for name in [
        "_extract_graph_if_enabled",
        "_build_raptor_if_enabled",
        "_build_visual_if_enabled",
    ]:
        monkeypatch.setattr(route, name, lambda *args: None)
    for name in [
        "_remove_graph_if_enabled",
        "_remove_raptor_if_present",
        "_remove_visual_if_present",
    ]:
        monkeypatch.setattr(route, name, lambda *args: True)
    yield SimpleNamespace(
        client=client,
        dense=dense,
        sparse=sparse,
        retriever=retriever,
        real_split=real_split,
        route=route,
        registry=route.get_document_registry(),
    )
    retriever.close()


CONTENT = b"quartz first paragraph " * 200 + b"\n\nquartz second paragraph"


def test_delete_interruption_keeps_retry_locator_until_original_removed(ingestion, monkeypatch):
    env = ingestion
    doc_id = env.client.post(
        "/api/documents/upload", files={"file": ("manual.txt", CONTENT)}
    ).json()["id"]
    remove = env.route.remove_original
    reached = []

    def interrupt_original(document):
        reached.append(env.registry.get(doc_id))
        raise KeyboardInterrupt("simulated process interruption")

    monkeypatch.setattr(env.route, "remove_original", interrupt_original)
    import asyncio

    with pytest.raises(KeyboardInterrupt):
        asyncio.run(env.route.delete_document(doc_id))
    assert reached[0] is not None
    assert env.registry.get(doc_id)["status"] == "failed"
    monkeypatch.setattr(env.route, "remove_original", remove)
    assert env.client.delete(f"/api/documents/{doc_id}").status_code == 200


def test_deleted_legacy_file_is_not_reimported(ingestion, tmp_path, monkeypatch):
    env = ingestion
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "manual.md").write_bytes(CONTENT)
    monkeypatch.setattr(env.route, "LEGACY_MD_DIR", str(legacy))
    upload = env.client.post("/api/documents/upload", files={"file": ("manual.md", CONTENT)})
    assert env.client.delete(f"/api/documents/{upload.json()['id']}").status_code == 200
    env.route._reindex_all()
    assert env.registry.count() == 0
    assert env.dense.documents == []


def test_explicit_reupload_same_name_can_rebuild_after_old_tombstone(ingestion):
    env = ingestion
    old_id = env.client.post(
        "/api/documents/upload", files={"file": ("manual.txt", CONTENT)}
    ).json()["id"]
    assert env.client.delete(f"/api/documents/{old_id}").status_code == 200
    env.dense.bad_readback = True
    new_id = env.client.post(
        "/api/documents/upload", files={"file": ("manual.txt", CONTENT + b" updated")}
    ).json()["id"]
    assert new_id != old_id and env.registry.get(new_id)["status"] == "failed"
    env.dense.bad_readback = False
    env.route._reindex_all()
    assert env.registry.get(new_id)["status"] == "indexed"
    assert env.registry.get(old_id) is None


def test_overlong_upload_name_is_rejected_before_claim(ingestion):
    result = ingestion.client.post(
        "/api/documents/upload", files={"file": ("x" * 501 + ".txt", CONTENT)}
    )
    assert result.status_code == 400
    assert ingestion.registry.count() == 0


def test_same_hash_legacy_documents_do_not_delete_each_other(ingestion, tmp_path, monkeypatch):
    env = ingestion
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    for name in ("one.md", "two.md"):
        (legacy / name).write_bytes(CONTENT)
    monkeypatch.setattr(env.route, "LEGACY_MD_DIR", str(legacy))
    env.route._reindex_all()
    rows = env.registry.list_all()
    assert len(rows) == 2 and all(row["status"] == "indexed" for row in rows)
    assert {d.metadata["source"] for d in env.dense.documents} == {"one.md", "two.md"}
    row = next(row for row in rows if row["filename"] == "two.md")
    assert env.client.delete(f"/api/documents/{row['id']}").status_code == 200
    assert {d.metadata["source"] for d in env.dense.documents} == {"one.md"}
    assert {r.document.metadata["source"] for r in env.sparse.retrieve("quartz")} == {"one.md"}


def test_original_delete_requires_admin_without_revoking_on_rejection(ingestion, monkeypatch):
    env = ingestion
    doc_id = env.client.post(
        "/api/documents/upload", files={"file": ("manual.txt", CONTENT)}
    ).json()["id"]
    monkeypatch.setenv("ADMIN_API_KEY", "test-original-key")
    assert env.client.delete(f"/api/documents/{doc_id}").status_code in (401, 403)
    assert env.registry.get(doc_id)["status"] == "indexed"
    assert (
        env.client.delete(
            f"/api/documents/{doc_id}", headers={"X-Admin-Key": "test-original-key"}
        ).status_code
        == 200
    )


@pytest.mark.parametrize("extension", ["md", "txt", "pdf", "docx", "pptx", "html", "htm"])
def test_supported_formats_rebuild_from_preserved_original(ingestion, monkeypatch, extension):
    from pathlib import Path

    from langchain_core.documents import Document

    from documents.originals import original_path

    env = ingestion
    parsed_paths = []

    def parse(path, *args, **kwargs):
        assert Path(path).read_bytes() == CONTENT
        parsed_paths.append(Path(path))
        return [Document(page_content="quartz preserved content")]

    monkeypatch.setattr(
        "documents.markdown_parser.MarkdownParser",
        lambda: SimpleNamespace(parse_markdown_to_documents=parse),
    )
    monkeypatch.setattr("documents.pdf_parser.parse_pdf_to_documents", parse)
    monkeypatch.setattr("documents.format_parsers.parse_by_extension", parse)
    response = env.client.post(
        "/api/documents/upload", files={"file": (f"manual.{extension}", CONTENT)}
    )
    doc_id = response.json()["id"]
    before = env.registry.get(doc_id)
    assert before["status"] == "indexed"
    env.route._reindex_all()
    assert env.registry.count() == 1 and env.registry.get(doc_id)["status"] == "indexed"
    assert env.client.get(f"/api/documents/{doc_id}/original").content == CONTENT
    if extension != "txt":
        assert parsed_paths == [original_path(before), original_path(before)]


@pytest.mark.parametrize("failure", ["partial", "readback", "sparse"])
def test_failed_ingestion_stays_hidden_and_original_can_rebuild(ingestion, monkeypatch, failure):
    env = ingestion
    add_sparse = env.sparse.add_documents
    if failure == "partial":
        env.dense.partial = True
    elif failure == "readback":
        env.dense.bad_readback = True
    else:
        monkeypatch.setattr(
            env.sparse, "add_documents", lambda _docs: (_ for _ in ()).throw(OSError("offline"))
        )
    upload = env.client.post("/api/documents/upload", files={"file": ("manual.txt", CONTENT)})
    assert upload.status_code == 200
    doc_id = upload.json()["id"]
    row = env.registry.get(doc_id)
    assert row["status"] == "failed"
    assert env.client.post("/api/retrieval", json={"query": "quartz"}).json()["results"] == []
    original = env.client.get(
        f"/api/documents/{doc_id}/original", params={"file_hash": row["file_hash"]}
    )
    assert original.status_code == 200 and original.content == CONTENT
    env.dense.partial = env.dense.bad_readback = False
    monkeypatch.setattr(env.sparse, "add_documents", add_sparse)
    env.route._reindex_all()
    assert env.registry.count() == 1
    assert env.registry.get(doc_id)["status"] == "indexed"
    assert len(env.dense.documents) == 2
    assert env.client.post("/api/retrieval", json={"query": "quartz"}).json()["results"]
    env.route._reindex_all()
    assert env.registry.count() == 1 and len(env.dense.documents) == 2


def test_original_download_requires_auth_version_and_attachment(ingestion, monkeypatch):
    env = ingestion
    upload = env.client.post("/api/documents/upload", files={"file": ("manual.txt", CONTENT)})
    doc_id = upload.json()["id"]
    expected_hash = hashlib.sha256(CONTENT).hexdigest()
    monkeypatch.setenv("ADMIN_API_KEY", "test-original-key")
    url = f"/api/documents/{doc_id}/original"
    assert env.client.get(url).status_code in (401, 403)
    headers = {"X-Admin-Key": "test-original-key"}
    assert env.client.get(url, params={"file_hash": "0" * 64}, headers=headers).status_code == 409
    result = env.client.get(url, params={"file_hash": expected_hash}, headers=headers)
    assert result.status_code == 200 and result.content == CONTENT
    assert result.headers["content-disposition"].startswith("attachment;")
    assert result.headers["x-content-type-options"] == "nosniff"
    assert result.headers["content-type"] == "application/octet-stream"


def test_failed_delete_revokes_cached_hits_but_keeps_retry_original(ingestion):
    env = ingestion
    doc_id = env.client.post(
        "/api/documents/upload", files={"file": ("manual.txt", CONTENT)}
    ).json()["id"]
    assert env.client.post("/api/retrieval", json={"query": "quartz"}).json()["results"]
    env.dense.cleanup_fails = True
    assert env.client.delete(f"/api/documents/{doc_id}").status_code == 503
    assert env.client.post("/api/retrieval", json={"query": "quartz"}).json()["results"] == []
    assert env.client.get(f"/api/documents/{doc_id}/original").content == CONTENT
    env.dense.cleanup_fails = False
    assert env.client.delete(f"/api/documents/{doc_id}").status_code == 200
    assert env.client.get(f"/api/documents/{doc_id}/original").status_code == 404


def test_plaintext_title_retrieves_its_fact_and_parent(ingestion, monkeypatch):
    env = ingestion
    monkeypatch.setattr(env.route, "_split_documents", env.real_split)
    text = "Elena Vale\n\nElena Vale was born in 1883."
    response = env.client.post(
        "/api/documents/upload", files={"file": ("person.txt", text.encode())}
    )
    assert response.status_code == 200
    assert env.registry.get(response.json()["id"])["status"] == "indexed"
    docs = env.retriever.retrieve("Elena Vale", top_k=1)
    assert len(docs) == 1
    assert "Elena Vale was born in 1883." in docs[0].page_content
    from documents.parent_store import get_parent_store

    parent = get_parent_store().get(docs[0].metadata["parent_id"])
    assert parent["content"] == text


def test_fresh_upload_reads_each_duplicate_identity_once(client, monkeypatch):
    from unittest.mock import Mock

    from api.routers import documents as route
    from documents.document_registry import get_document_registry

    registry = get_document_registry()
    by_name = Mock(wraps=registry.find_by_filename)
    by_hash = Mock(wraps=registry.find_by_file_hash)
    monkeypatch.setattr(registry, "find_by_filename", by_name)
    monkeypatch.setattr(registry, "find_by_file_hash", by_hash)
    monkeypatch.setattr(
        "documents.milvus_db.get_milvus_manager", lambda: Mock(query=Mock(return_value=[]))
    )
    monkeypatch.setattr(route, "_process_document", lambda *args: None)
    response = client.post("/api/documents/upload", files={"file": ("fresh.txt", b"new content")})
    assert response.status_code == 200
    by_name.assert_called_once_with("fresh.txt")
    by_hash.assert_called_once_with(hashlib.sha256(b"new content").hexdigest())
