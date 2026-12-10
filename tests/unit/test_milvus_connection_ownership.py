from __future__ import annotations

import gc
import threading
import weakref
from concurrent.futures import ThreadPoolExecutor

from documents import milvus_db


class ObservedLock:
    def __init__(self):
        self.lock = threading.RLock()
        self.owner = None
        self.depth = 0
        self.contender = threading.Event()

    def __enter__(self):
        ident = threading.get_ident()
        if self.owner is not None and self.owner != ident:
            self.contender.set()
        self.lock.acquire()
        self.owner = ident
        self.depth += 1
        return self

    def __exit__(self, *args):
        self.depth -= 1
        if not self.depth:
            self.owner = None
        self.lock.release()


def test_closing_one_manager_preserves_another_connection(monkeypatch):
    registry = set()

    class SDK:
        def __init__(self, uri, timeout, alias=None):
            self.alias = alias or uri
            registry.add(self.alias)

        def close(self):
            registry.discard(self.alias)

    monkeypatch.setattr(milvus_db, "MilvusClient", SDK)
    first, second = milvus_db.MilvusManager(), milvus_db.MilvusManager()
    try:
        first_client, second_client = first.client, second.client
        second.close()
        assert first_client.alias in registry
        assert first_client.alias != second_client.alias
        previous = first_client.alias
        first.close()
        assert not registry
        assert first.client.alias != previous
    finally:
        first.close()
        second.close()


def test_concurrent_first_access_keeps_exactly_one_owned_client(monkeypatch):
    entered, release = threading.Event(), threading.Event()
    created = []

    class SDK:
        def __init__(self, uri, timeout, alias=None):
            created.append(self)
            entered.set()
            assert release.wait(5)

        def close(self):
            created.remove(self)

    monkeypatch.setattr(milvus_db, "MilvusClient", SDK)
    manager = milvus_db.MilvusManager()
    lock = manager._connection_lock = ObservedLock()
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(lambda: manager.client)
        assert entered.wait(5)
        second = pool.submit(lambda: manager.client)
        try:
            assert lock.contender.wait(3)
        finally:
            release.set()
        assert first.result(5) is second.result(5)
    assert len(created) == 1
    manager.close()
    assert not created


def test_concurrent_resets_do_not_orphan_a_replacement_client(monkeypatch):
    entered, release = threading.Event(), threading.Event()
    registry = set()
    first_close = True

    class SDK:
        def __init__(self, uri, timeout, alias=None):
            self.alias = alias or uri
            registry.add(self.alias)

        def close(self):
            nonlocal first_close
            if first_close:
                first_close = False
                entered.set()
                assert release.wait(5)
            registry.discard(self.alias)

    monkeypatch.setattr(milvus_db, "MilvusClient", SDK)
    manager = milvus_db.MilvusManager()
    original = manager.client
    lock = manager._connection_lock = ObservedLock()
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(manager._reset_connection)
        assert entered.wait(5)
        second = pool.submit(manager._reset_connection)
        try:
            assert lock.contender.wait(3)
        finally:
            release.set()
        first.result(5)
        second.result(5)
    assert registry == {manager.client.alias}
    assert manager.client.alias != original.alias
    manager.close()
    assert not registry


def test_finalizer_closes_only_its_alias_without_retaining_owner_or_releasing_collection(
    monkeypatch,
):
    closed, released = [], []

    class SDK:
        def __init__(self, uri, timeout, alias=None):
            self.alias = alias or uri

        def close(self):
            closed.append(self.alias)

        def release_collection(self, name):
            released.append(name)

    monkeypatch.setattr(milvus_db, "MilvusClient", SDK)
    manager = milvus_db.MilvusManager()
    alias = manager.client.alias
    manager._collection_loaded = True
    reference = weakref.ref(manager)
    del manager
    gc.collect()
    assert reference() is None
    assert closed == [alias]
    assert not released

    explicit = milvus_db.MilvusManager()
    explicit_alias = explicit.client.alias
    explicit.close()
    del explicit
    gc.collect()
    assert closed == [alias, explicit_alias]
