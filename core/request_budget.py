"""Thread-safe application work accounting for a single request."""

from __future__ import annotations

import asyncio
import contextvars
import math
import os
import threading
import time
from contextlib import contextmanager

SAFE_BUDGET_MESSAGE = "本次请求未能在服务限额内完成，请缩小问题范围后重试。"
DEFAULT_LIMITS = {
    "retrieval": 8,
    "agent": 4,
    "rewrite": 2,
    "transform": 2,
    "grade": 2,
    "per_doc_grade": 16,
    "generate": 2,
    "judge": 16,
    "intent": 2,
    "history": 1,
}
_current = contextvars.ContextVar("request_work_budget", default=None)


class BudgetExceeded(Exception):
    """An application limit, distinct from a provider failure."""

    def __init__(self, reason="limit", *, completion_unknown=False):
        super().__init__(reason)
        self.reason = reason
        self.completion_unknown = completion_unknown


def current_budget():
    return _current.get()


def _timeout():
    try:
        value = float(os.getenv("REQUEST_WORK_TIMEOUT_SECONDS", "180"))
        return value if math.isfinite(value) and value > 0 else 180.0
    except ValueError:
        return 180.0


class RequestBudget:
    def __init__(self, *, limits=None, model_limit=32, timeout=None, clock=time.monotonic):
        self.limits = {**DEFAULT_LIMITS, **(limits or {})}
        self.model_limit = model_limit
        self.clock = clock
        self.started_at = clock()
        self.deadline = self.started_at + (_timeout() if timeout is None else timeout)
        self._lock = threading.RLock()
        self._closed = False
        self._stopped = False
        self._models = 0
        self._operations = {}
        self._first_body_ms = None

    def remaining(self):
        with self._lock:
            if self._closed:
                raise BudgetExceeded("closed")
            if self._stopped:
                raise BudgetExceeded("stopped")
            remaining = self.deadline - self.clock()
            if remaining <= 0:
                raise BudgetExceeded("deadline")
            return remaining

    def _counts(self, kind):
        if kind not in DEFAULT_LIMITS:
            raise ValueError("Unknown work kind")
        return self._operations.setdefault(
            kind,
            dict.fromkeys(
                (
                    "started",
                    "completed",
                    "failed",
                    "timed_out",
                    "cancelled",
                    "denied",
                    "in_flight",
                    "completion_unknown",
                    "cache_hits",
                    "elapsed_ms",
                ),
                0,
            ),
        )

    def start(self, kind):
        with self._lock:
            counts = self._counts(kind)
            try:
                self.remaining()
                if counts["started"] >= self.limits[kind]:
                    raise BudgetExceeded("kind_limit")
                if kind != "retrieval" and self._models >= self.model_limit:
                    raise BudgetExceeded("model_limit")
            except BudgetExceeded:
                counts["denied"] += 1
                raise
            counts["started"] += 1
            counts["in_flight"] += 1
            self._models += kind != "retrieval"
            return self.clock()

    def finish(self, kind, started, outcome, *, unknown=False):
        with self._lock:
            counts = self._counts(kind)
            counts[outcome] += 1
            counts["in_flight"] -= 1
            counts["completion_unknown"] += unknown
            counts["elapsed_ms"] += max(0.0, (self.clock() - started) * 1000)

    def cache_hit(self, kind):
        with self._lock:
            self.remaining()
            self._counts(kind)["cache_hits"] += 1

    def close(self):
        with self._lock:
            self._closed = True

    def stop(self):
        """Prevent new work while the owning scope drains existing callbacks."""
        with self._lock:
            self._stopped = True

    def mark_checked_body(self):
        with self._lock:
            if self._first_body_ms is None:
                self._first_body_ms = max(0.0, (self.clock() - self.started_at) * 1000)

    def snapshot(self, phase="at_snapshot"):
        with self._lock:
            return {
                "phase": phase,
                "closed": self._closed,
                "stopped": self._stopped,
                "elapsed_ms": max(0.0, (self.clock() - self.started_at) * 1000),
                "model_operations": self._models,
                "first_checked_body_ms": self._first_body_ms,
                "body_measurement": "server_ready",
                "operations": {k: dict(v) for k, v in self._operations.items()},
            }


def snapshot(phase="at_snapshot"):
    budget = current_budget()
    return budget.snapshot(phase) if budget else None


def check_active():
    if budget := current_budget():
        budget.remaining()


def mark_checked_body():
    if budget := current_budget():
        budget.mark_checked_body()


def cache_hit(kind):
    if budget := current_budget():
        budget.cache_hit(kind)


@contextmanager
def _operation(kind, asynchronous=False):
    budget = current_budget()
    if budget is None:
        yield
        return
    started = budget.start(kind)
    outcome, unknown = "completed", False
    try:
        yield
        budget.remaining()
    except BudgetExceeded as exc:
        outcome = "timed_out" if exc.reason == "deadline" else "cancelled"
        unknown = exc.completion_unknown
        raise
    except (asyncio.CancelledError, GeneratorExit):
        outcome, unknown = "cancelled", asynchronous
        raise
    except BaseException:
        outcome = "failed"
        raise
    finally:
        budget.finish(kind, started, outcome, unknown=unknown)


def run(kind, call, *args, **kwargs):
    with _operation(kind):
        return call(*args, **kwargs)


async def _wait(call, *args, **kwargs):
    budget = current_budget()
    timeout = budget.remaining() if budget else None
    task = asyncio.ensure_future(call(*args, **kwargs))
    try:
        return await asyncio.wait_for(task, timeout=timeout)
    except TimeoutError:
        if task.cancelled():
            raise BudgetExceeded("deadline", completion_unknown=True) from None
        raise


async def await_run(kind, call, *args, **kwargs):
    with _operation(kind, asynchronous=True):
        return await _wait(call, *args, **kwargs)


async def await_remaining(call, *args, **kwargs):
    """Bound waiting without charging work already accounted inside a worker."""
    return await _wait(call, *args, **kwargs)


async def stream_run(kind, factory):
    with _operation(kind, asynchronous=True):
        iterator = factory().__aiter__()
        try:
            while True:
                try:
                    value = await _wait(iterator.__anext__)
                except StopAsyncIteration:
                    break
                yield value
        finally:
            close = getattr(iterator, "aclose", None)
            if close:
                await close()
