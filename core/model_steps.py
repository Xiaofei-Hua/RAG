"""Run budgeted RAG model calls with identical retry decisions on both transports."""

import asyncio
import time

from core import request_budget as work
from models.local_model_queue import ModelBusyError
from utils.log_utils import log


def model_attempts(kind, chain, inputs, config, *, decode=None):
    for attempt in range(config.max_retries + 1):
        try:
            result = yield kind, chain(), inputs
            return decode(result) if decode else result
        except (work.BudgetExceeded, ModelBusyError):
            raise
        except Exception as exc:
            log.warning("{} attempt {} failed: {}", kind, attempt + 1, type(exc).__name__)
            if attempt == config.max_retries:
                raise
            yield config.retry_delay * (attempt + 1)


def model_step(step):
    if isinstance(step, tuple):
        kind, chain, inputs = step
        return work.run(kind, chain.invoke, inputs)
    return time.sleep(step)


async def amodel_step(step):
    if isinstance(step, tuple):
        kind, chain, inputs = step
        return await work.await_run(kind, chain.ainvoke, inputs)
    return await asyncio.sleep(step)
