import asyncio

import pytest

from core.workflow_steps import adrive, drive


@pytest.mark.anyio
@pytest.mark.parametrize("inline", [True, False])
async def test_branches_receive_operation_results_and_can_recover(inline):
    seen = []

    def plan():
        try:
            assert (yield "query") == 11
            yield "rejected"
        except ValueError as exc:
            return (yield str(exc))
        finally:
            seen.append("closed")

    def perform(operation):
        seen.append(operation)
        if operation == "rejected":
            raise ValueError("weaker")
        return 11 if operation == "query" else 3

    async def aperform(operation):
        return perform(operation)

    result = drive(plan(), perform) if inline else await adrive(plan(), aperform)
    assert result == 3
    assert seen == ["query", "rejected", "weaker", "closed"]


@pytest.mark.anyio
async def test_cancellation_releases_plan_and_keeps_caller_cancelled():
    entered, closed = asyncio.Event(), asyncio.Event()

    def plan():
        try:
            yield "pending"
        finally:
            closed.set()

    async def perform(operation):
        entered.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(adrive(plan(), perform))
    await asyncio.wait_for(entered.wait(), timeout=5)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, timeout=5)
    assert closed.is_set()
