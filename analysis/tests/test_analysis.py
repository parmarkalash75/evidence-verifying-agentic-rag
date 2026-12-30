import numpy as np
import pandas as pd
import pytest

from cost_model import Assumptions, break_even, costs
from risk_score import caught, score
from signals import answer_type, same


@pytest.mark.parametrize("a, b, expected", [
    ("$36.9 million", "36.9000 million dollars", True),
    ("$36.9 million", "$36,900 thousand", True),
    ("12.34%", "-12.34%", False),
    ("12.34%", "12.40%", True),
    ("12.34%", "13%", False),
    ("Yes", "yes, it did", True),
    ("Yes", "No", False),
    ("yes", "12%", False),
    ("no numbers here", "12", False),
])  # fmt: skip
def test_same(a, b, expected):
    assert same(a, b) is expected


def test_answer_type():
    assert [answer_type(x) for x in ("5.2%", "$3 million", "No")] == ["percent", "number", "yesno"]


def test_score_is_a_probability_that_rises_with_a_warning_sign():
    t = pd.DataFrame({"differ": [0, 1, 3]})
    p = score(t, {"start": -3.0, "weights": {"differ": 1.0}})
    assert p[0] == pytest.approx(1 / (1 + np.exp(3))) and (np.diff(p) > 0).all()


def test_caught_counts_the_riskiest_first():
    wrong, risk = np.array([1, 0, 0, 1, 0]), np.array([0.9, 0.1, 0.2, 0.3, 0.8])
    assert caught(wrong, risk, 0.2) == 0.5 and caught(wrong, risk, 0.6) == 1.0


A = Assumptions(error_cost=100, hourly_cost=60, check_minutes=3, find_minutes=10,
                check_catches=0.9, person_wrong=0.02)  # fmt: skip
T = pd.DataFrame({"released": [1, 1, 0], "wrong": [0, 1, 0], "usd": [0.0, 0.0, 0.0]})


def test_costs_by_hand():
    # A check is $3. Finding by hand is $10, plus 2% of $100 = $12.
    nothing = costs(T, np.zeros(3, bool), A).sum(axis=1)
    assert nothing.tolist() == [0, 100, 12]
    every = costs(T, np.ones(3, bool), A).sum(axis=1)
    # The caught wrong answer: check 3, then 0.9 x 12 to redo it, then 0.1 x 100 missed.
    assert every.tolist() == pytest.approx([3, 23.8, 12])


def test_break_even_is_where_checking_stops_paying():
    p = break_even(A)
    assert p == pytest.approx(3 / (0.9 * 88))
    # With that share of wrong answers, checking all and checking none cost the same.
    n = 100_000
    t = pd.DataFrame({"released": 1, "wrong": np.arange(n) < round(p * n), "usd": 0.0})
    none, every = (costs(t, np.full(n, x), A).to_numpy().sum() / n for x in (False, True))
    assert none == pytest.approx(every, abs=1e-3)


def test_checking_never_pays_when_errors_cost_less_than_redoing():
    assert break_even(Assumptions(error_cost=5)) == np.inf
