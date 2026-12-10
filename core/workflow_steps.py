"""Run one decision sequence against synchronous or asynchronous I/O."""

from collections.abc import Awaitable, Callable, Generator
from contextlib import closing
from typing import TypeVar

Step = TypeVar("Step")
Value = TypeVar("Value")
Result = TypeVar("Result")


def drive(steps: Generator[Step, Value, Result], perform: Callable[[Step], Value]) -> Result:
    """Resolve each requested step in the caller's thread and context."""
    with closing(steps):
        try:
            step = next(steps)
            while True:
                try:
                    value = perform(step)
                except Exception as error:
                    step = steps.throw(error)
                else:
                    step = steps.send(value)
        except StopIteration as done:
            return done.value


async def adrive(
    steps: Generator[Step, Value, Result], perform: Callable[[Step], Awaitable[Value]]
) -> Result:
    """Await native operations in the caller's task and close the sequence on cancellation."""
    with closing(steps):
        try:
            step = next(steps)
            while True:
                try:
                    value = await perform(step)
                except Exception as error:
                    step = steps.throw(error)
                else:
                    step = steps.send(value)
        except StopIteration as done:
            return done.value
