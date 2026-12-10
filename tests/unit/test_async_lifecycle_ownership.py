"""Lifecycle workers remain owned until their state mutations have finished."""

import asyncio
import threading

import pytest

from agent.harness.lifecycle import LifecycleManager
from agent.skills.base import SkillContext
from core import request_budget as work
from core.request_scope import bind_budget, budget_lock


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_owned_worker_drains_repeated_cancel_and_preserves_first_error():
    from core.async_work import await_owned

    loop = asyncio.get_running_loop()
    started, release, finished = asyncio.Event(), threading.Event(), threading.Event()
    lock = asyncio.Lock()
    budget = work.RequestBudget()

    def worker():
        assert work.current_budget() is budget
        loop.call_soon_threadsafe(started.set)
        assert release.wait(5)
        finished.set()
        raise ValueError("worker failure must not replace cancellation")

    async def run():
        with bind_budget(budget):
            async with budget_lock(lock):
                await await_owned(worker)

    task = asyncio.create_task(run())
    try:
        await asyncio.wait_for(started.wait(), 5)
        task.cancel("first")
        tick = loop.create_future()
        loop.call_soon(tick.set_result, None)
        await tick
        task.cancel("second")
        assert lock.locked()
        assert not task.done()
        assert budget.snapshot()["stopped"] is True
        assert budget.snapshot()["closed"] is False
        with pytest.raises(work.BudgetExceeded):
            budget.start("judge")
    finally:
        release.set()
    with pytest.raises(asyncio.CancelledError, match="first"):
        await asyncio.wait_for(task, 5)
    assert finished.is_set()
    assert not lock.locked()


@pytest.mark.anyio
async def test_owned_deadline_drains_and_never_starts_next_hook():
    manager = LifecycleManager()
    now, calls = [0.0], []
    budget = work.RequestBudget(timeout=1, clock=lambda: now[0])

    def first(*_args):
        now[0] = 2
        calls.append("first")

    manager.on_before_skill(first)
    manager.on_before_skill(lambda *_args: calls.append("late"))
    with bind_budget(budget), pytest.raises(work.BudgetExceeded):
        await manager.afire_before_skill("agent", SkillContext())
    assert calls == ["first"]


@pytest.mark.anyio
async def test_elapsed_deadline_keeps_blocked_worker_and_lock_owned():
    from core.async_work import await_owned

    loop = asyncio.get_running_loop()
    started, stopped, release = asyncio.Event(), asyncio.Event(), threading.Event()
    lock = asyncio.Lock()

    class ObservedBudget(work.RequestBudget):
        def stop(self):
            super().stop()
            stopped.set()

    budget = ObservedBudget(timeout=0.1)

    def worker():
        loop.call_soon_threadsafe(started.set)
        assert release.wait(5)
        return "late value"

    async def invoke():
        with bind_budget(budget):
            async with budget_lock(lock):
                return await await_owned(worker)

    task = asyncio.create_task(invoke())
    try:
        await asyncio.wait_for(started.wait(), 5)
        await asyncio.wait_for(stopped.wait(), 5)
        assert lock.locked() and not task.done()
    finally:
        release.set()
    with pytest.raises(work.BudgetExceeded, match="deadline"):
        await asyncio.wait_for(task, 5)
    assert not lock.locked()


@pytest.mark.anyio
async def test_callback_timeout_is_not_a_request_deadline():
    from core.async_work import await_owned

    def callback():
        raise TimeoutError("provider timeout")

    budget = work.RequestBudget()
    with bind_budget(budget), pytest.raises(TimeoutError, match="provider timeout"):
        await await_owned(callback)
    assert not budget.snapshot()["stopped"]


@pytest.mark.anyio
async def test_async_hooks_are_ordered_nonblocking_and_merge_increments():
    manager = LifecycleManager()
    loop = asyncio.get_running_loop()
    started, release = asyncio.Event(), threading.Event()
    calls = []

    def first(*_args):
        calls.append("first")
        loop.call_soon_threadsafe(started.set)
        assert release.wait(5)
        return {"shared_state": {"a": 1, "winner": "first"}}

    async def second(*_args):
        calls.append("second")
        return {"shared_state": {"b": 2, "winner": "second"}}

    manager.on_before_skill(second, priority=20)
    manager.on_before_skill(first, priority=10)
    task = asyncio.create_task(manager.afire_before_skill("agent", SkillContext()))
    try:
        await asyncio.wait_for(started.wait(), 5)
        assert not task.done()
        assert calls == ["first"]
    finally:
        release.set()
    assert await asyncio.wait_for(task, 5) == {"shared_state": {"a": 1, "b": 2, "winner": "second"}}
    assert calls == ["first", "second"]


@pytest.mark.parametrize("asynchronous", [False, True])
def test_typed_budget_is_not_swallowed_by_hook(asynchronous):
    manager = LifecycleManager()
    called = []

    def refused(*_args):
        raise work.BudgetExceeded("kind_limit")

    manager.on_before_skill(refused)
    manager.on_before_skill(lambda *_args: called.append(True))
    with pytest.raises(work.BudgetExceeded):
        if asynchronous:
            asyncio.run(manager.afire_before_skill("agent", SkillContext()))
        else:
            manager.fire_before_skill("agent", SkillContext())
    assert not called


@pytest.mark.anyio
async def test_corrections_mutation_finishes_before_cancel_returns(monkeypatch):
    from agent.skills.base import SkillResult, SkillStatus
    from agent.skills.retrieve.skill import RetrieveSkill

    skill = RetrieveSkill()
    result = SkillResult(status=SkillStatus.SUCCESS, skill_name="retrieve")
    context = SkillContext()
    loop = asyncio.get_running_loop()
    started, release = asyncio.Event(), threading.Event()

    async def retrieve(_context):
        return result

    def correct(ctx, value):
        loop.call_soon_threadsafe(started.set)
        assert release.wait(5)
        ctx.shared_state["finished"] = True
        return value

    monkeypatch.setattr(skill, "_aexecute_single", retrieve)
    monkeypatch.setattr(skill, "_with_corrections", correct)
    task = asyncio.create_task(skill.aexecute(context))
    try:
        await asyncio.wait_for(started.wait(), 5)
        task.cancel()
        tick = loop.create_future()
        loop.call_soon(tick.set_result, None)
        await tick
        assert not task.done()
    finally:
        release.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 5)
    assert context.shared_state["finished"] is True
