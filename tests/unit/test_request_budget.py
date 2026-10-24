"""Request work ownership, cancellation and deadline contracts."""

import asyncio
import threading

import pytest


@pytest.fixture
def anyio_backend():
    return "asyncio"


def api():
    from core import request_budget as b
    from core import request_scope as s

    return b, s


def test_limits_shared_total_and_no_late_success():
    b, s = api()
    clock = [10.0]
    budget = b.RequestBudget(limits={"judge": 1}, model_limit=2, timeout=3, clock=lambda: clock[0])
    called = []
    with s.bind_budget(budget):
        assert b.run("judge", lambda: 7) == 7
        with pytest.raises(b.BudgetExceeded):
            b.run("judge", lambda: called.append(1))
        b.run("agent", lambda: None)
        with pytest.raises(b.BudgetExceeded):
            b.run("generate", lambda: called.append(2))

        def late():
            clock[0] = 14
            return "late"

        with pytest.raises(b.BudgetExceeded):
            b.run("retrieval", late)
    assert called == []
    snap = budget.snapshot()
    assert snap["operations"]["retrieval"]["timed_out"] == 1
    assert snap["model_operations"] == 2
    assert snap["operations"]["judge"]["denied"] == 1


def test_nested_scope_and_interleaved_sync_iterators():
    b, s = api()

    @s.request_scope
    def stream():
        yield b.current_budget()
        yield b.current_budget()

    @s.request_scope
    def invoke():
        return b.current_budget()

    first, second = stream(), stream()
    a, z = next(first), next(second)
    assert a is not z
    assert b.current_budget() is None
    assert invoke() not in (a, z)
    with s.bind_budget(z):
        assert next(first) is a
        assert b.current_budget() is z
    first.close()
    assert a.snapshot()["closed"] is True
    assert z.snapshot()["closed"] is False
    second.close()
    unused = stream()
    unused.close()
    assert unused.budget.snapshot()["closed"] is True


@pytest.mark.anyio
async def test_async_iterator_interleave_and_cross_task_close():
    b, s = api()

    @s.request_scope
    async def stream():
        try:
            yield b.current_budget()
            yield b.current_budget()
        finally:
            assert b.current_budget() is not None

    first, second = stream(), stream()
    a, z = await anext(first), await anext(second)
    assert a is not z and b.current_budget() is None
    await asyncio.create_task(first.aclose())
    assert a.snapshot()["closed"] is True
    assert await anext(second) is z
    await second.aclose()
    assert b.current_budget() is None


@pytest.mark.anyio
async def test_stream_operation_counts_entire_consumption_and_cancellation():
    b, s = api()
    entered = asyncio.Event()
    closed = asyncio.Event()

    async def source():
        try:
            yield "private draft"
            entered.set()
            await asyncio.Event().wait()
        finally:
            closed.set()

    budget = b.RequestBudget()

    async def consume():
        with s.bind_budget(budget):
            return [v async for v in b.stream_run("generate", source)]

    task = asyncio.create_task(consume())
    await asyncio.wait_for(entered.wait(), 2)
    snap = budget.snapshot()["operations"]["generate"]
    assert snap["started"] == 1 and snap["completed"] == 0
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert closed.is_set()
    snap = budget.snapshot()["operations"]["generate"]
    assert snap["cancelled"] == 1 and snap["completed"] == 0
    assert snap["completion_unknown"] == 1


@pytest.mark.anyio
async def test_async_deadline_and_lock_timeout_do_not_start_or_release_other_owner():
    b, s = api()
    clock = [0.0]
    budget = b.RequestBudget(timeout=1, clock=lambda: clock[0])
    lock = asyncio.Lock()
    await lock.acquire()
    clock[0] = 2.0
    with s.bind_budget(budget):
        with pytest.raises(b.BudgetExceeded):
            async with s.budget_lock(lock):
                pytest.fail("expired lock acquired")
        with pytest.raises(b.BudgetExceeded):
            await b.await_run("generate", lambda: pytest.fail("called"))
    assert lock.locked()
    lock.release()


@pytest.mark.anyio
async def test_actual_async_timeout_closes_provider():
    b, s = api()
    closed = asyncio.Event()

    async def provider():
        try:
            await asyncio.Event().wait()
        finally:
            closed.set()

    budget = b.RequestBudget(timeout=0.02)
    with s.bind_budget(budget), pytest.raises(b.BudgetExceeded):
        await b.await_run("judge", provider)
    assert closed.is_set()
    assert budget.snapshot()["operations"]["judge"]["timed_out"] == 1


@pytest.mark.anyio
async def test_cancelled_thread_remains_in_flight_until_worker_finishes():
    b, s = api()
    entered, release, done = threading.Event(), threading.Event(), threading.Event()
    budget = b.RequestBudget()

    def provider():
        entered.set()
        assert release.wait(2)
        return "late"

    def worker():
        try:
            b.run("retrieval", provider)
        except b.BudgetExceeded:
            pass
        finally:
            done.set()

    with s.bind_budget(budget):
        task = asyncio.create_task(asyncio.to_thread(worker))
        assert await asyncio.to_thread(entered.wait, 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        budget.close()
        assert budget.snapshot()["operations"]["retrieval"]["in_flight"] == 1
        release.set()
        assert await asyncio.to_thread(done.wait, 2)
    assert budget.snapshot()["operations"]["retrieval"]["completed"] == 0


def test_terminal_retrieval_skips_grade_model():
    from unittest.mock import MagicMock

    from langchain_core.messages import HumanMessage

    from agent.skills.base import SkillContext
    from agent.skills.grade.skill import GradeSkill

    skill = GradeSkill()
    skill._chain = MagicMock()
    for state in ("weak", "conflict", "empty"):
        ctx = SkillContext(
            messages=[HumanMessage(content="question")],
            shared_state={"retrieval_diagnostics": {"state": state, "should_generate": False}},
        )
        assert skill.execute(ctx).next_action == "generate"
        assert asyncio.run(skill.aexecute(ctx)).next_action == "generate"
    skill._chain.invoke.assert_not_called()
    skill._chain.ainvoke.assert_not_called()


def test_new_request_clears_producer_owned_cost_and_coverage():
    from agent.harness.orchestrator import _build_request_shared_state

    state = _build_request_shared_state(
        {"request_cost": {"completed": 99}, "generation_coverage": {"should_generate": True}}
    )
    assert state["request_cost"] is None
    assert state["generation_coverage"] is None


def test_judge_cache_obeys_deadline_without_poisoning_breaker(tmp_path):
    from unittest.mock import MagicMock

    from agent.eval.judge import LLMJudge

    b, s = api()
    judge = LLMJudge()
    judge._cache.close()
    judge._cache = MagicMock()
    judge._cache.get.return_value = "true"
    judge._failures = MagicMock(tripped=False)
    budget = b.RequestBudget()
    budget.close()
    with s.bind_budget(budget):
        assert judge._ask("private") is None
        assert asyncio.run(judge._aask("private")) is None
    judge._failures.record_failure.assert_not_called()


def test_model_rejection_does_not_retry_or_call_provider():
    from unittest.mock import AsyncMock, MagicMock

    from langchain_core.messages import HumanMessage

    from agent.skills.base import SkillContext
    from agent.skills.rewrite.skill import RewriteSkill
    from core.intent.classifier import IntentClassifier, IntentType

    b, s = api()
    budget = b.RequestBudget(limits={"rewrite": 0, "intent": 0})
    rewrite, intent = RewriteSkill(), IntentClassifier(llm=MagicMock())
    rewrite._chain = MagicMock(ainvoke=AsyncMock())
    intent._chain = MagicMock(ainvoke=AsyncMock())
    with s.bind_budget(budget):
        for result in (
            rewrite.execute(SkillContext(messages=[HumanMessage(content="question")])),
            asyncio.run(
                rewrite.aexecute(SkillContext(messages=[HumanMessage(content="question")]))
            ),
        ):
            assert result.next_action == "generate"
            assert result.error == "work_budget_exhausted"
        for decision in (intent.classify("unmatched"), asyncio.run(intent.aclassify("unmatched"))):
            assert decision.intent == IntentType.RAG_QUERY
            assert decision.confidence is None
            assert decision.force_rag is True
    for chain in (rewrite._chain, intent._chain):
        chain.invoke.assert_not_called()
        chain.ainvoke.assert_not_called()


def test_fast_legacy_retrieval_denial_is_safe_on_all_entries(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    import core.fast_mode as fast
    from agent.harness.orchestrator import AgentHarness, HarnessConfig

    b, s = api()
    retriever = SimpleNamespace(retrieve=MagicMock(), aretrieve=AsyncMock())
    monkeypatch.setattr("core.retrieval.workflow.retrieval_workflow_enabled", lambda: False)
    monkeypatch.setattr("core.retrieval.hybrid_retriever.get_hybrid_retriever", lambda: retriever)
    monkeypatch.setattr(s, "RequestBudget", lambda: b.RequestBudget(limits={"retrieval": 0}))
    result = fast.fast_generate("question")
    assert result.answer and result.request_cost["operations"]["retrieval"]["denied"] == 1
    result = asyncio.run(fast.fast_generate_async("question"))
    assert result.answer and result.request_cost["operations"]["retrieval"]["denied"] == 1

    async def stream():
        return [event async for event in fast.fast_generate_stream("question")]

    done = next(event for event in asyncio.run(stream()) if event["type"] == "done")
    assert done["request_cost"]["operations"]["retrieval"]["denied"] == 1
    harness = AgentHarness(llm=MagicMock(), config=HarnessConfig(use_memory=False))
    try:
        result = harness.invoke_fast("question")
        assert result["shared_state"]["request_cost"]["operations"]["retrieval"]["denied"] == 1
        result = asyncio.run(harness.ainvoke("question", mode="fast"))
        assert result["shared_state"]["request_cost"]["operations"]["retrieval"]["denied"] == 1
    finally:
        harness.close()
    retriever.retrieve.assert_not_called()
    retriever.aretrieve.assert_not_called()


def test_check_deadline_discards_draft_confidence(monkeypatch):
    from unittest.mock import MagicMock

    from langchain_core.messages import AIMessage

    from agent.harness.orchestrator import AgentHarness, HarnessConfig
    from agent.skills.base import SkillContext, SkillResult

    b, s = api()
    clock = [0.0]
    budget = b.RequestBudget(clock=lambda: clock[0], timeout=1)
    harness = AgentHarness(llm=MagicMock(), config=HarnessConfig(use_memory=False))
    result = SkillResult(
        messages=[AIMessage(content="unchecked", additional_kwargs={"confidence": 0.9})],
        metadata={"confidence": 0.9},
    )

    def check(*_args):
        clock[0] = 2

    monkeypatch.setattr(harness._guardrails, "create_after_hook", lambda: check)
    try:
        with s.bind_budget(budget):
            harness._validate_generated_result("generate", SkillContext(messages=[]), result)
        assert result.messages[-1].content == b.SAFE_BUDGET_MESSAGE
        assert result.messages[-1].additional_kwargs["confidence"] is None
        assert result.metadata["confidence"] is None
        assert result.state_updates["shared_state"]["answer_validation"]["degraded"] is True
    finally:
        harness.close()


@pytest.mark.anyio
async def test_async_legacy_worker_deadline_stops_waiting_but_keeps_inflight():
    from types import SimpleNamespace

    from core.retrieval.planner import RetrievalPlanner
    from core.retrieval.workflow import RetrievalWorkflow

    b, s = api()
    entered, release, done = threading.Event(), threading.Event(), threading.Event()

    def retrieve(*_args, **_kwargs):
        entered.set()
        try:
            assert release.wait(2)
            return []
        finally:
            done.set()

    workflow = RetrievalWorkflow(retriever=SimpleNamespace(retrieve=retrieve))
    budget = b.RequestBudget(timeout=0.05)
    plan = RetrievalPlanner().plan("question", final_k=2)
    with s.bind_budget(budget):
        task = asyncio.create_task(workflow._call_aretriever("question", None, plan, "test"))
        try:
            assert await asyncio.to_thread(entered.wait, 1)
            batch = await asyncio.wait_for(task, 0.5)
            assert batch.documents == []
            assert budget.snapshot()["operations"]["retrieval"]["in_flight"] == 1
        finally:
            release.set()
            assert await asyncio.to_thread(done.wait, 2)


def test_first_checked_body_clock_is_idempotent():
    b, s = api()
    clock = [0.0]
    budget = b.RequestBudget(clock=lambda: clock[0])
    with s.bind_budget(budget):
        assert b.snapshot()["first_checked_body_ms"] is None
        clock[0] = 1
        b.mark_checked_body()
        clock[0] = 2
        b.mark_checked_body()
        assert b.snapshot()["first_checked_body_ms"] == 1000


@pytest.mark.anyio
async def test_middleware_does_not_close_inherited_budget():
    from api.middleware.request_budget import RequestBudgetMiddleware

    b, s = api()

    async def app(*_args):
        b.run("agent", lambda: None)

    budget = b.RequestBudget()
    with s.bind_budget(budget):
        await RequestBudgetMiddleware(app)({"type": "http"}, None, None)
        b.run("agent", lambda: None)
    assert budget.snapshot()["closed"] is False


@pytest.mark.anyio
async def test_mcp_retrieval_worker_does_not_block_loop_on_deadline():
    from agent.mcp.retrieval_server import MCPRetrievalServer

    b, s = api()
    entered, release, done = threading.Event(), threading.Event(), threading.Event()

    def provider():
        entered.set()
        try:
            assert release.wait(2)
            return []
        finally:
            done.set()

    server = MCPRetrievalServer()
    server.register_tool("rag_search_dense", "test", {}, lambda: b.run("retrieval", provider))
    budget = b.RequestBudget(timeout=0.05)
    with s.bind_budget(budget):
        task = asyncio.create_task(server.call_tool("rag_search_dense", {}))
        try:
            assert await asyncio.to_thread(entered.wait, 1)
            result = await asyncio.wait_for(task, 0.5)
            assert not result.success
            assert not done.is_set()
            assert budget.snapshot()["operations"]["retrieval"]["in_flight"] == 1
        finally:
            release.set()
            assert await asyncio.to_thread(done.wait, 2)


@pytest.mark.anyio
async def test_lock_cancellation_after_acquire_releases_only_owned_lock():
    b, s = api()
    owner = asyncio.current_task()

    class RacingLock(asyncio.Lock):
        async def acquire(self):
            result = await super().acquire()
            asyncio.get_running_loop().call_soon(owner.cancel)
            return result

    lock = RacingLock()
    with s.bind_budget(b.RequestBudget()), pytest.raises(asyncio.CancelledError):
        async with s.budget_lock(lock):
            pytest.fail("cancelled acquisition entered")
    assert not lock.locked()
