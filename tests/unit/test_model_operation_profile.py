from core.request_budget import RequestBudget
from scripts.model_profile import summarize_spans


def test_overlapping_model_work_is_not_added_to_request_wall_time():
    now = [100.0]
    budget = RequestBudget(profile=True, clock=lambda: now[0])
    first = budget.start("judge")
    now[0] = 101
    second = budget.start("judge")
    now[0] = 103
    budget.finish("judge", first, "completed")
    now[0] = 104
    budget.finish("judge", second, "completed")
    budget.cache_hit("judge")
    profile = summarize_spans(budget.snapshot())
    assert profile["operation_wall_ms"] == 4000
    assert profile["cumulative_operation_ms"] == 6000
    assert profile["unattributed_request_ms"] == 0
    assert profile["by_kind"]["judge"]["cache_hits"] == 1


def test_profile_is_optional_and_request_local():
    assert "operation_spans" not in RequestBudget(profile=False).snapshot()
    one, two = RequestBudget(profile=True), RequestBudget(profile=True)
    one.cache_hit("judge")
    assert len(one.snapshot()["operation_spans"]) == 1
    assert two.snapshot()["operation_spans"] == []
    assert summarize_spans(RequestBudget(profile=False).snapshot()) is None
