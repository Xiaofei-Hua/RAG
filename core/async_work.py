"""Own state-mutating callbacks through cancellation and deadline cleanup."""

from __future__ import annotations

import asyncio
import inspect

from core import request_budget as work


async def await_owned(call, *args, check_budget=True, **kwargs):
    """Keep ownership until the callback exits, even after repeated cancellation."""
    budget = work.current_budget()
    timeout = budget.remaining() if budget and check_budget else None

    async def invoke():
        if inspect.iscoroutinefunction(call):
            return await call(*args, **kwargs)
        result = await asyncio.to_thread(call, *args, **kwargs)
        return await result if inspect.isawaitable(result) else result

    task = asyncio.create_task(invoke())
    try:
        result = await asyncio.wait_for(asyncio.shield(task), timeout)
    except (asyncio.CancelledError, TimeoutError) as exc:
        if (
            isinstance(exc, TimeoutError)
            and task.done()
            and not task.cancelled()
            and isinstance(task.exception(), TimeoutError)
        ):
            raise  # callback 自身的 TimeoutError 仍是普通失败。
        terminal = work.BudgetExceeded("deadline") if isinstance(exc, TimeoutError) else exc
        if budget:
            budget.stop()
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not task.cancelled():
            task.exception()
        raise terminal
    if check_budget:
        work.check_active()
    return result
