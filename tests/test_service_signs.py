"""agent3.1's one difference from agent3. The figures are Illumina's, from a practice question."""

import pytest
from test_service import Fake, ask, review, service

from ragsearch.agent import Draft, Figure, SelfCheckingAgent
from ragsearch.service.signs import SignCheckedAgent, caution, put_sign_right

PAGE = "2007 net income ( loss ) $ 17388 ; 2006 net income ( loss ) $ -38957 ( 38957 )"
F = {"f1": 17388.0, "f2": -38957.0}


def illumina(kind, formula="(f1 - f2) / f2 * 100", old=-38957.0):
    figures = [Figure(name="f1", meaning="2007", value=17388, page=1, quote="$ 17388"),
               Figure(name="f2", meaning="2006", value=old, page=1, quote="$ -38957")]  # fmt: skip
    draft = Draft(found=True, figures=figures, formula=formula, unit="percent", note="", search="")
    first, second = Fake(review()), Fake(review())
    first.prompts = []
    fill = first.fill
    first.fill = lambda *a: first.prompts.append(a[2]) or fill(*a)
    return kind(lambda q: ["a"], lambda i: PAGE, Fake(draft), first, "test", second=second), first


def test_the_tested_version_has_the_bug_and_the_newer_one_does_not():
    assert illumina(SelfCheckingAgent)[0].run("Change?")["answer"] == "-144.6338%"
    assert illumina(SignCheckedAgent)[0].run("Change?")["answer"] == "144.6338%"


def test_the_checkers_see_the_number_that_is_released():
    agent, checker = illumina(SignCheckedAgent)
    agent.run("Change?")
    assert "Result: 144.6338%" in checker.prompts[0] and "abs(f2)" in checker.prompts[0]


def test_the_reply_says_it_in_words_and_names_the_version():
    with service(agent=illumina(SignCheckedAgent)[0]) as client:
        out = ask(client).json()
    assert out["answer"] == "144.6338%" and out["version"] == "agent3.1"
    assert "-38,957" in out["caution"] and "17,388" in out["caution"]
    with service() as client:
        assert ask(client).json()["caution"] is None


@pytest.mark.parametrize("formula", [
    "(f1 - f2) / f2 * 100", "((f1 - f2) / f2) * 100", "100 * (f1 - f2) / f2",
    "(f1 - f2) * 100 / f2", "(f1 / f2 - 1) * 100", "(f1 - f2) / abs(f2) * 100",
])  # fmt: skip
def test_every_way_of_writing_the_change(formula):
    from ragsearch.calculator import calculate

    assert calculate(put_sign_right(formula, "percent", F), F) == pytest.approx(144.6338, abs=1e-3)
    assert caution(formula, "percent", F)


@pytest.mark.parametrize("formula, unit, figures", [
    ("(f1 - f2) / f2 * 100", "percent", {"f1": 150, "f2": 120}),  # profit to profit
    ("(f1 - f2) / f2 * 100", "percent", {"f1": -20, "f2": 120}),  # profit to loss
    ("(f1 - f2) / f2 * 100", "percent", {"f1": -60, "f2": -100}),  # loss to smaller loss
    ("f1 / f2 * 100", "percent", F),  # a share, not a change
    ("f1 - f2", "thousand dollars", F),
    ("(f1 - f3) / f3", "percent", F),
    ("(f1 - ", "percent", F),
])  # fmt: skip
def test_everything_else_is_left_exactly_as_agent3_had_it(formula, unit, figures):
    assert put_sign_right(formula, unit, figures) == formula
    assert caution(formula, unit, figures) is None
