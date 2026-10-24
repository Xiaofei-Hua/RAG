"""Lifecycle failures remain observable and retryable across stores."""

from __future__ import annotations

import asyncio
import json
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest


class RedisShard:
    def __init__(self):
        self.registry = {"redis-only": 30.0, "shared": 20.0}
        self.titles = {"redis-only": "Redis", "shared": "Newest"}
        self.rows = {}
        self.fail = set()

    def check(self, operation):
        if operation in self.fail:
            raise ConnectionError(operation)

    async def zrange(self, key, start, end, withscores=False):
        self.check("list")
        return list(self.registry.items())

    async def hmget(self, key, fields):
        return [self.titles.get(field) for field in fields]

    async def lrange(self, key, start, end):
        self.check("read")
        return self.rows.get(key, [])[start : end + 1]

    async def delete(self, *keys):
        self.check("delete")
        for key in keys:
            self.rows.pop(key, None)

    async def zrem(self, key, sid):
        self.check("unregister")
        self.registry.pop(sid, None)

    async def hdel(self, key, sid):
        self.titles.pop(sid, None)


def _row(content, identity):
    return json.dumps(
        {
            "type": "HumanMessage",
            "content": content,
            "additional_kwargs": {"_timestamp": 10.0, "_message_id": identity},
        }
    )


@pytest.mark.parametrize("failure", ["delete", "unregister", "sqlite-delete"])
def test_session_delete_keeps_retry_locator_and_retries(tmp_path, failure):
    from core.memory.redis_memory import RedisSessionMemory, _SQLiteStore

    async def run():
        sqlite = _SQLiteStore(str(tmp_path / "sessions.db"))
        redis = RedisShard()
        redis.rows["rag:session:redis-only"] = [_row("saved", "id")]
        memory = RedisSessionMemory(redis_client=redis, sqlite_store=sqlite)
        original = sqlite.delete
        try:
            if failure == "sqlite-delete":
                sqlite.delete = AsyncMock(side_effect=OSError("offline"))
            else:
                redis.fail.add(failure)
            assert await memory.clear_session("redis-only") is False
            rows, _ = await sqlite.list_sessions()
            assert any(row["session_id"] == "redis-only" for row in rows)
            redis.fail.clear()
            sqlite.delete = original
            assert await memory.clear_session("redis-only") is True
            assert (await memory.read_messages("redis-only")).messages == []
            assert "redis-only" not in redis.registry
            assert (await sqlite.list_sessions())[1] == 0
        finally:
            await memory.close()

    asyncio.run(run())


def test_session_listing_merges_before_paging_and_counts_message_ids(tmp_path):
    from core.memory.redis_memory import RedisSessionMemory, _SQLiteStore

    async def run():
        sqlite = _SQLiteStore(str(tmp_path / "sessions.db"))
        redis = RedisShard()
        memory = RedisSessionMemory(redis_client=redis, sqlite_store=sqlite)
        try:
            for sid, created, updated, title in [
                ("shared", 1, 10, "Older"),
                ("sqlite", 2, 25, "Local"),
            ]:
                sqlite._conn.execute(
                    "INSERT INTO session_meta VALUES (?, ?, ?, ?)", (sid, created, updated, title)
                )
            sqlite._conn.commit()
            duplicate = _row("shared", "same-id")
            await sqlite.lpush("rag:session:shared", duplicate)
            redis.rows["rag:session:shared"] = [duplicate, _row("new", "new-id")]
            result = await memory.read_session_list(skip=1, limit=2)
            assert result.available and result.complete and not result.degraded
            assert result.total == 3
            assert [row["session_id"] for row in result.sessions] == ["sqlite", "shared"]
            shared = result.sessions[1]
            assert shared["created_at"] == 1
            assert shared["last_active"] == 20
            assert shared["title"] == "Newest"
            assert shared["message_count"] == 2
            rows, total = await memory.list_sessions(0, 1)
            assert total == 3 and rows[0]["session_id"] == "redis-only"
        finally:
            await memory.close()

    asyncio.run(run())


def test_session_listing_reports_partial_and_total_unavailability(tmp_path):
    from core.memory.redis_memory import RedisSessionMemory, _SQLiteStore

    async def run():
        sqlite = _SQLiteStore(str(tmp_path / "sessions.db"))
        redis = RedisShard()
        redis.fail.add("list")
        memory = RedisSessionMemory(redis_client=redis, sqlite_store=sqlite)
        try:
            await sqlite.register_session("local")
            result = await memory.read_session_list()
            assert result.available and not result.complete and result.degraded
            assert result.total == 1
            sqlite.read_registry = AsyncMock(side_effect=OSError("offline"))
            result = await memory.read_session_list()
            assert not result.available and result.degraded
        finally:
            await memory.close()

    asyncio.run(run())


def test_session_count_is_unknown_when_page_history_is_unavailable(tmp_path):
    from core.memory.redis_memory import RedisSessionMemory, _SQLiteStore

    async def run():
        sqlite = _SQLiteStore(str(tmp_path / "sessions.db"))
        redis = RedisShard()
        redis.fail.add("read")
        sqlite.lrange = AsyncMock(side_effect=OSError("offline"))
        memory = RedisSessionMemory(redis_client=redis, sqlite_store=sqlite)
        try:
            result = await memory.read_session_list(limit=1)
            assert result.sessions[0]["message_count"] is None
            assert result.degraded and not result.complete
        finally:
            await memory.close()

    asyncio.run(run())


@pytest.mark.parametrize("client_failure", [False, True])
@pytest.mark.parametrize("has_message", [False, True])
def test_session_client_initialization_preserves_history_coverage(
    tmp_path, monkeypatch, client_failure, has_message
):
    from core.memory.redis_memory import RedisSessionMemory, _SQLiteStore

    if client_failure:
        redis_module = ModuleType("redis")
        redis_module.asyncio = SimpleNamespace(from_url=Mock(side_effect=ValueError("fixture")))
        monkeypatch.setitem(sys.modules, "redis", redis_module)
        monkeypatch.setitem(sys.modules, "redis.asyncio", redis_module.asyncio)
    else:
        monkeypatch.setitem(sys.modules, "redis", None)
        monkeypatch.setitem(sys.modules, "redis.asyncio", None)

    async def run():
        sqlite = _SQLiteStore(str(tmp_path / "sessions.db"))
        memory = RedisSessionMemory(sqlite_store=sqlite)
        try:
            await sqlite.register_session("known")
            if has_message:
                await sqlite.lpush("rag:session:known", _row("retained", "one"))
            sqlite.lrange = AsyncMock(wraps=sqlite.lrange)
            history = await memory.read_messages("known")
            assert history.available and history.backend == "fallback"
            assert history.complete is not client_failure
            assert history.degraded is client_failure
            assert len(history.messages) == int(has_message)
            assert memory._redis_configured is client_failure
            sqlite.lrange.assert_awaited_once()

            sqlite.lrange.reset_mock()
            listing = await memory.read_session_list()
            assert listing.complete is not client_failure
            assert listing.degraded is client_failure
            expected = None if client_failure else int(has_message)
            assert listing.sessions[0]["message_count"] == expected
            sqlite.lrange.assert_awaited_once()
        finally:
            await memory.close()

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["graph", "raptor", "visual"])
def test_derived_document_cleanup_propagates_failure(kind, monkeypatch, tmp_data_dir):
    from api.routers import documents as route

    store = SimpleNamespace(remove_by_source=Mock(side_effect=OSError("unavailable")))
    if kind == "graph":
        monkeypatch.setattr(route, "GRAPH_RAG_ENABLED", True)
        monkeypatch.setattr("documents.graph_store.get_graph_store", lambda: store)
        cleanup = route._remove_graph_if_enabled
    elif kind == "raptor":
        monkeypatch.setattr("core.retrieval.raptor_store.raptor_enabled", lambda: True)
        monkeypatch.setattr("core.retrieval.raptor_store.get_raptor_store", lambda: store)
        cleanup = route._remove_raptor_if_present
    else:
        monkeypatch.setattr("core.retrieval.visual_retriever.visual_enabled", lambda: True)
        monkeypatch.setattr("core.retrieval.visual_retriever.get_visual_retriever", lambda: store)
        cleanup = route._remove_visual_if_present
    assert cleanup("manual.md") is False


def test_upload_claim_is_shared_across_registry_instances(tmp_path):
    from documents.document_registry import DocumentRegistry

    first = DocumentRegistry(str(tmp_path / "documents.db"))
    second = DocumentRegistry(str(tmp_path / "documents.db"))
    try:
        lease = first.acquire_upload("manual.md", "hash")
        try:
            with pytest.raises(BlockingIOError):
                second.acquire_upload("renamed.md", "hash")
            with pytest.raises(BlockingIOError):
                second.acquire_upload("manual.md", "different-hash")
        finally:
            lease.close()
        retry = second.acquire_upload("manual.md", "hash")
        retry.close()
    finally:
        first.close()
        second.close()


def test_stale_live_upload_is_not_reclaimed(monkeypatch, tmp_data_dir):
    import io

    from fastapi import BackgroundTasks, HTTPException, UploadFile

    from api.routers import documents as route

    registry = route.get_document_registry()
    monkeypatch.setattr(
        "documents.milvus_db.get_milvus_manager", lambda: SimpleNamespace(query=lambda **kw: [])
    )
    monkeypatch.setattr(
        route,
        "_process_document",
        lambda doc_id, *args: registry.update_status(doc_id, "indexed", 1),
    )

    async def run():
        tasks = BackgroundTasks()
        upload = UploadFile(filename="active.txt", file=io.BytesIO(b"live document"))
        retry = UploadFile(filename="active.txt", file=io.BytesIO(b"live document"))
        try:
            first = await route.upload_document(tasks, upload)
            row = registry.get(first.id)
            registry._conn.execute("UPDATE documents SET created_at=1 WHERE id=?", (first.id,))
            registry._conn.commit()
            route._recover_stale_processing(registry, "active.txt", row["file_hash"])
            assert registry.get(first.id)["status"] == "processing"
            with pytest.raises(HTTPException) as caught:
                await route.upload_document(BackgroundTasks(), retry)
            assert caught.value.status_code == 409
            assert registry.count() == 1
        finally:
            await tasks()
            await upload.close()
            await retry.close()
        lease = registry.acquire_upload("active.txt", row["file_hash"])
        lease.close()

    asyncio.run(run())


def test_upload_lease_excludes_another_process_and_releases(tmp_path):
    import subprocess
    import sys

    from documents.document_registry import DocumentRegistry

    database = str(tmp_path / "documents.db")
    registry = DocumentRegistry(database)
    code = (
        "import sys; from documents.document_registry import DocumentRegistry\n"
        "registry=DocumentRegistry(sys.argv[1])\n"
        "try:\n"
        " lease=registry.acquire_upload('manual.md','hash')\n"
        "except BlockingIOError: sys.exit(17)\n"
        "else: lease.close()\n"
        "finally: registry.close()\n"
    )
    lease = registry.acquire_upload("manual.md", "hash")
    try:
        assert (
            subprocess.run(
                [sys.executable, "-c", code, database], timeout=5, capture_output=True
            ).returncode
            == 17
        )
        lease.close()
        assert (
            subprocess.run(
                [sys.executable, "-c", code, database], timeout=5, capture_output=True
            ).returncode
            == 0
        )
    finally:
        lease.close()
        registry.close()
