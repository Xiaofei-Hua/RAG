"""Verify grade dispatch at the last useful rewrite, with real per-request accounting."""

import asyncio
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.messages import HumanMessage

from agent.skills.base import SkillContext
from agent.skills.grade.skill import GradeSkill
from core import request_budget as work
from core.request_scope import bind_budget


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "scenario",
    [
        "default",
        "one_round",
        "remaining",
        "unbound",
        "zero",
        "early_blank",
        "last_blank",
        "grade_retry",
        "rewrite_retry",
        "grade_denied",
    ],
)
def test_last_useful_grade(scenario, asynchronous):
    cap = {"one_round": 1, "remaining": 3, "zero": 0}.get(scenario, 2)
    rounds = min(cap, 2)
    budget = work.RequestBudget(
        limits={"rewrite": cap, "grade": 3 if scenario == "grade_retry" else 2}
    )
    messages = [HumanMessage(content="设备的防护等级是什么？")]
    grade = GradeSkill()
    verdict = {"binary_score": "no"}
    grade._chain = SimpleNamespace(
        invoke=Mock(return_value=verdict), ainvoke=AsyncMock(return_value=verdict)
    )
    with bind_budget(budget):
        for kind in ("grade", "rewrite"):
            if scenario == kind + "_retry":
                with pytest.raises(RuntimeError):
                    work.run(kind, Mock(side_effect=RuntimeError))
        for i in range(rounds):
            work.run("grade", lambda: verdict)
            if scenario != "rewrite_retry" or i:
                work.run("rewrite", lambda: "改写")
            blank = (scenario == "early_blank" and not i) or (scenario == "last_blank" and i)
            messages.append(HumanMessage(content=" " if blank else "改写"))
        if scenario == "grade_denied":
            with pytest.raises(work.BudgetExceeded):
                work.run("grade", lambda: verdict)
        ctx = SkillContext(messages=messages, rewrite_count=rounds)
        with bind_budget(None) if scenario == "unbound" else nullcontext():
            result = asyncio.run(grade.aexecute(ctx)) if asynchronous else grade.execute(ctx)

    counts = budget.snapshot()["operations"]["grade"]
    assert not result.state_updates
    if scenario in ("default", "one_round"):
        assert result.next_action == "generate" and result.metadata.get("forced")
        assert "is_relevant" not in result.metadata
        assert counts["started"] == counts["completed"] == rounds
        assert counts["denied"] == 0
        grade._chain.invoke.assert_not_called()
        grade._chain.ainvoke.assert_not_called()
    elif scenario in ("unbound", "zero"):
        assert result.next_action == "rewrite" and result.metadata["is_relevant"] is False
    else:
        assert result.metadata.get("budget_exhausted")
        assert counts["denied"] == (2 if scenario == "grade_denied" else 1)


@pytest.mark.parametrize("reason", ["deadline", "closed", "stopped", "model_limit"])
def test_terminal_budget_does_not_look_like_an_ordinary_round(reason):
    now = 0
    budget = work.RequestBudget(
        clock=lambda: now, timeout=10, model_limit=4 if reason == "model_limit" else 8
    )
    with bind_budget(budget):
        for _ in range(2):
            work.run("grade", lambda: False)
            work.run("rewrite", lambda: "改写")
    if reason == "deadline":
        now = 10
    elif reason == "closed":
        budget.close()
    elif reason == "stopped":
        budget.stop()

    before = budget.snapshot()
    assert not budget.rewrite_rounds_complete(2)
    assert budget.snapshot() == before
