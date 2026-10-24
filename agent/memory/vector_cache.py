"""Bounded, instance-scoped document vectors for semantic memory lookup."""

from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict

import numpy as np

from core import request_budget as work


class MemoryVectorCache:
    def __init__(self, max_entries=1024):
        self.max_entries = max(0, max_entries)
        self._lock = threading.RLock()
        self._closed = threading.Event()
        self._embedding = None
        self._identity = None
        self._vectors = OrderedDict()

    def __len__(self):
        with self._lock:
            return len(self._vectors)

    def _clear(self):
        self._vectors.clear()
        self._embedding = self._identity = None

    def close(self):
        self._closed.set()
        # 不等待正在运行的模型；持有锁的调用在退出前清空缓存。
        if self._lock.acquire(blocking=False):
            try:
                self._clear()
            finally:
                self._lock.release()

    @staticmethod
    def _model_identity(embedding):
        fields = ("model_path", "model_name", "_model", "_dimension")
        values = [getattr(embedding, field, None) for field in fields]
        return tuple(v if isinstance(v, str | int | float | bool) else None for v in values)

    @staticmethod
    def _validate(value, count=None):
        vectors = np.array(value, dtype=np.float32, copy=True)
        expected_ndim = 1 if count is None else 2
        if vectors.ndim != expected_ndim or not vectors.shape[-1]:
            raise ValueError("Invalid vector shape")
        if count is not None and vectors.shape[0] != count:
            raise ValueError("Incomplete embedding batch")
        norms = np.linalg.norm(vectors, axis=-1)
        if not np.all(np.isfinite(vectors)) or not np.all(np.isfinite(norms) & (norms > 0)):
            raise ValueError("Unavailable embedding vector")
        vectors.setflags(write=False)
        return vectors

    def similarities(self, embedding, texts, query):
        """Encode each missing text once; query vectors are never cached."""
        with self._lock:
            try:
                work.check_active()
                if self._closed.is_set():
                    raise ValueError("Memory cache closed")
                identity = self._model_identity(embedding)
                if embedding is not self._embedding or identity != self._identity:
                    self._clear()
                    self._embedding, self._identity = embedding, identity
                keys = [hashlib.sha256(text.encode("utf-8")).digest() for text in texts]
                missing = {}
                local = {}
                for key, text in zip(keys, texts, strict=True):
                    if key in self._vectors:
                        local[key] = self._vectors[key]
                        self._vectors.move_to_end(key)
                    else:
                        missing[key] = text
                work.check_active()
                query_vector = self._validate(embedding.embed_query(query))
                if missing:
                    work.check_active()
                    batch = self._validate(
                        embedding.embed_documents(list(missing.values())), len(missing)
                    )
                    for key, vector in zip(missing, batch, strict=True):
                        local[key] = vector.copy()
                        local[key].setflags(write=False)
                matrix = np.stack([local[key] for key in keys])
                if matrix.shape[1] != query_vector.shape[0]:
                    raise ValueError("Embedding dimensions changed")
                work.check_active()
                if self._closed.is_set():
                    raise ValueError("Memory cache closed")
                for key in missing:
                    self._vectors[key] = local[key]
                    while len(self._vectors) > self.max_entries:
                        self._vectors.popitem(last=False)
                return (matrix @ query_vector) / (
                    np.linalg.norm(matrix, axis=1) * np.linalg.norm(query_vector)
                )
            except Exception:
                self._clear()
                raise
            finally:
                if self._closed.is_set():
                    self._clear()
