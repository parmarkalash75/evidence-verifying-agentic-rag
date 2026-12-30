import pytest

from ragsearch.agent import Draft, Figure, Review, SelfCheckingAgent
from ragsearch.calculator import BadFormula, calculate, write_out

PAGES = {"a": "Acme 2015 sales were $ 1,200 million", "b": "Acme 2016 sales were $ 1,500 million"}


def draft(value=1200.0, page=1, quote="sales were $ 1,200 million", found=True, formula="f1"):
    figures = [Figure(name="f1", meaning="sales", value=value, page=page, quote=quote)]
    return Draft(found=found, figures=figures if found else [], formula=formula,
                 unit="million dollars", note="n", search="" if found else "Acme 2016 sales")  # fmt: skip


def review(ok=True):
    return Review(own_working="", company=True, period=ok, item=True, formula=True, on_page=True,
                  problem="" if ok else "wrong year", search="" if ok else "Acme 2016")  # fmt: skip


class Fake:
    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def fill(self, form, instructions, prompt, purpose):
        self.prompts.append(prompt)
        return self.replies.pop(0), 0.001


def agent(writer, checker, searches, second=None):
    def search(query):
        searches.append(query)
        return ["a"] if len(searches) == 1 else ["a", "b"]

    return SelfCheckingAgent(search, PAGES.get, writer, checker, "test", second=second)


def test_a_supported_answer_is_released_with_its_source():
    out = agent(Fake(draft()), Fake(review()), []).run("Sales in 2015?")
    assert (out["answer"], out["cited"], out["searches"]) == ("$1,200 million", ["a"], 1)
    assert out["usd"] == pytest.approx(0.002)


def test_a_failed_check_searches_again_with_the_checkers_words():
    searches = []
    second = draft(1500.0, 2, "sales were $ 1,500 million")
    out = agent(Fake(draft(), second), Fake(review(False), review()), searches).run("Sales 2016?")
    assert searches == ["Sales 2016?", "Acme 2016"]
    assert (out["answer"], out["cited"]) == ("$1,500 million", ["b"])


def test_it_gives_up_after_two_more_searches_and_says_why():
    searches = []
    out = agent(Fake(draft(), draft(), draft()), Fake(*[review(False)] * 3), searches).run("Q?")
    assert out["answer"] == "I don't know" and len(searches) == 3
    assert "period: wrong year" in out["handed_over_because"]


def test_an_invented_figure_never_reaches_the_checker():
    checker = Fake()
    out = agent(Fake(*[draft(999.0)] * 3), checker, []).run("Q?")
    assert out["answer"] == "I don't know" and checker.prompts == []


def test_a_refusal_searches_again():
    searches = []
    agent(Fake(draft(found=False), draft()), Fake(review()), searches).run("Q?")
    assert searches == ["Q?", "Acme 2016 sales"]


def test_the_second_checker_sees_only_what_the_first_one_passed():
    first, second, searches = Fake(review(False), review(), review()), Fake(review()), []
    writer = Fake(draft(), draft(1500.0, 2, "sales were $ 1,500 million"))
    out = agent(writer, first, searches, second).run("Sales 2016?")
    assert out["answer"] == "$1,500 million" and len(second.prompts) == 1
    assert [t["step"] for t in out["tries"]][-2:] == ["evidence", "again"]


def test_an_objection_from_the_second_checker_searches_again_then_gives_up():
    searches = []
    writer, second = Fake(*[draft()] * 3), Fake(*[review(False)] * 3)
    out = agent(writer, Fake(*[review()] * 3), searches, second).run("Q?")
    assert out["answer"] == "I don't know" and len(searches) == 3 and second.replies == []
    assert "wrong year" in writer.prompts[1]


def test_calculator():
    assert calculate("(f1 - f2) / f2 * 100", {"f1": 150, "f2": 120}) == 25
    assert calculate("f1 > f2", {"f1": 1, "f2": 2}) is False
    assert calculate("((f1 / f2)^(1/2) - 1) * 100", {"f1": 121, "f2": 100}) == pytest.approx(10)
    for bad in ("f3", "f1 / 0", "__import__('os')", "f1 ** 99", "[f1, f1]", "", "f1.real"):
        with pytest.raises(BadFormula):
            calculate(bad, {"f1": 1.0})


def test_written_answers_can_be_read_by_the_number_checker():
    from ragsearch.answers import Reference, check

    for value, unit, ref in (
        (-14.52341, "percent", Reference("percent", -14.52341)),
        (1234.5, "million dollars", Reference("number", 1234.5, 1e6)),
        (0.00437, "times", Reference("ratio", 0.00437)),
        (2012, "plain number", Reference("exact", 2012)),
        (True, "plain number", Reference("yesno", 1)),
        (360, "basis points", Reference("bps", 360)),
    ):
        assert check(write_out(value, unit), ref).result == "right"


def test_a_printed_page_number_is_corrected_from_the_quote():
    out = agent(Fake(draft(page=72)), Fake(review()), []).run("Sales in 2015?")
    assert out["cited"] == ["a"]


def test_the_writer_is_told_what_was_wrong():
    writer = Fake(draft(), draft())
    agent(writer, Fake(review(False), review()), []).run("Q?")
    assert "wrong year" not in writer.prompts[0] and "wrong year" in writer.prompts[1]


def test_no_system_can_be_pointed_at_the_final_questions(monkeypatch, tmp_path):
    from ragsearch import data
    from ragsearch.data import load_set

    monkeypatch.setattr(data, "APPROVAL", tmp_path / "missing.md")
    with pytest.raises(PermissionError):
        load_set("final")
