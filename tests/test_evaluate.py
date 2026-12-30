"""Margins of error that redraw whole pages."""

import numpy as np
import pytest

from ragsearch.evaluate import interval, page_interval, page_relative_change

RNG = np.random.default_rng(0)


def test_one_question_per_page_matches_the_plain_range():
    values = RNG.random(300) < 0.3
    assert page_interval(values, range(300)) == pytest.approx(interval(values * 1.0), abs=1.0)


def test_questions_that_agree_within_a_page_widen_the_range():
    values = np.repeat(RNG.random(100) < 0.3, 4) * 1.0
    low, high = page_interval(values, np.repeat(np.arange(100), 4))
    plain_low, plain_high = interval(values)
    assert 1.7 < (high - low) / (plain_high - plain_low) < 2.3  # theory: twice as wide


def test_relative_change():
    old = np.tile([1.0, 0, 1, 0], 50)
    new = np.tile([1.0, 0, 0, 0], 50)
    change, low, high = page_relative_change(new, old, np.arange(200))
    assert change == -50 and low < -50 < high < 0
    assert page_relative_change(old, old, np.arange(200)) == (0, 0, 0)


def test_relative_change_needs_wrong_answers():
    with pytest.raises(ValueError):
        page_relative_change([0, 0], [0, 0], [1, 2])
