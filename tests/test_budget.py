import pytest

from ragsearch.budget import Budget, OverBudget, cost


def test_cost_prices_each_kind_of_token():
    assert cost("gpt-6-luna", input=1_000_000, output=1_000_000) == pytest.approx(0.60)
    assert cost("gpt-6-luna", input=1_000_000, output=0, cached=1_000_000) == pytest.approx(0.01)
    assert cost("gpt-6-luna", input=1_000_000, output=0, cache_write=1_000_000) == pytest.approx(
        0.125
    )


def test_spending_is_remembered_between_runs(tmp_path):
    ledger = tmp_path / "spending.csv"
    Budget(ledger).record("gpt-6-luna", "test", {"input": 1_000_000, "output": 0})
    assert Budget(ledger).spent == pytest.approx(0.10)


def test_stops_before_the_limit_counting_calls_still_running(tmp_path):
    budget = Budget(tmp_path / "s.csv", limit=1.0)
    budget.hold(0.6)
    with pytest.raises(OverBudget):
        budget.hold(0.6)
    budget.release(0.6)
    budget.hold(0.6)


def test_runs_side_by_side_see_each_others_spending(tmp_path):
    first, second = (Budget(tmp_path / "s.csv", limit=0.15) for _ in range(2))
    first.record("gpt-6-luna", "test", {"input": 1_000_000, "output": 0})
    with pytest.raises(OverBudget):
        second.hold(0.10)
