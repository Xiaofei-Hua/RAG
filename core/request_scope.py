"""Request budget boundaries without leaking bindings across iterator yields."""

import asyncio
import inspect
from contextlib import asynccontextmanager, contextmanager
from functools import wraps

from core.request_budget import BudgetExceeded, RequestBudget, _current, current_budget
from utils.log_utils import log


@contextmanager
def bind_budget(budget):
    token = _current.set(budget)
    try:
        yield budget
    finally:
        _current.reset(token)


class _Scope:
    def __init__(self):
        inherited = current_budget()
        self.budget = inherited if inherited is not None else RequestBudget()
        self.owner = inherited is None
        self.finished = False

    def close(self):
        if self.owner and not self.finished:
            self.budget.close()
            log.debug("Request work closed: {}", self.budget.snapshot("closed"))
        self.finished = True


class _Iterator(_Scope):
    def __init__(self, iterator):
        super().__init__()
        self.iterator = iterator

    def __iter__(self):
        return self

    def __next__(self):
        try:
            with bind_budget(self.budget):
                return next(self.iterator)
        except BaseException:
            self.close()
            raise

    def close(self):
        try:
            with bind_budget(self.budget):
                self.iterator.close()
        finally:
            super().close()


class _AsyncIterator(_Scope):
    def __init__(self, iterator):
        super().__init__()
        self.iterator = iterator

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            with bind_budget(self.budget):
                return await self.iterator.__anext__()
        except BaseException:
            await self.aclose()
            raise

    async def aclose(self):
        try:
            with bind_budget(self.budget):
                await self.iterator.aclose()
        finally:
            self.close()


def request_scope(fn):
    if inspect.isasyncgenfunction(fn):

        @wraps(fn)
        def async_iterator(*args, **kwargs):
            return _AsyncIterator(fn(*args, **kwargs))

        return async_iterator
    if inspect.isgeneratorfunction(fn):

        @wraps(fn)
        def iterator(*args, **kwargs):
            return _Iterator(fn(*args, **kwargs))

        return iterator
    if inspect.iscoroutinefunction(fn):

        @wraps(fn)
        async def async_call(*args, **kwargs):
            scope = _Scope()
            try:
                with bind_budget(scope.budget):
                    return await fn(*args, **kwargs)
            finally:
                scope.close()

        return async_call

    @wraps(fn)
    def call(*args, **kwargs):
        scope = _Scope()
        try:
            with bind_budget(scope.budget):
                return fn(*args, **kwargs)
        finally:
            scope.close()

    return call


@contextmanager
def sync_budget_lock(lock):
    budget = current_budget()
    acquired = lock.acquire(timeout=budget.remaining()) if budget else lock.acquire()
    if not acquired:
        raise BudgetExceeded("deadline")
    try:
        if budget:
            budget.remaining()
        yield
    finally:
        lock.release()


@asynccontextmanager
async def budget_lock(lock):
    budget = current_budget()
    timeout = budget.remaining() if budget else None
    acquisition = asyncio.create_task(lock.acquire())
    try:
        await asyncio.wait_for(acquisition, timeout=timeout)
    except BaseException as exc:
        if acquisition.done() and not acquisition.cancelled() and acquisition.exception() is None:
            if acquisition.result():
                lock.release()
        if isinstance(exc, TimeoutError):
            raise BudgetExceeded("deadline") from None
        raise
    try:
        if budget:
            budget.remaining()
        yield
    finally:
        lock.release()
