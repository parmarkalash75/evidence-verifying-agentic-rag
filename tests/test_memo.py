import pytest

from ragsearch import memo as m
from ragsearch.reports import COMPANIES, questions_for


def result(unit="percent", formula="(f1 - f2) / f2 * 100", problem=""):
    figures = [
        {"name": "f1", "value": 110.0, "page": 1, "quote": "Revenues | 110 | 100", "meaning": ""},
        {"name": "f2", "value": 100.0, "page": 1, "quote": "Revenues | 110 | 100", "meaning": ""},
    ]
    form = {"figures": figures, "formula": formula, "unit": unit, "note": ""}
    return {"handed_over_because": problem, "pages": ["a"], "searches": 1, "answer": "",
            "tries": [{"step": "draft", "form": form}]}  # fmt: skip


def words(**change):
    base = dict.fromkeys(("summary", "growth", "profitability", "debt", "risk"), "Fine.")
    return m.Memo(**(base | {"conditions": ["Ask."]} | change))


def test_fact_and_trace():
    f = m.fact("growth_now", result(), "US dollars")
    assert f["shown"] == "10.0%"
    assert m.trace(f, {"a": "Revenues | 110 | 100"}.get) == ""
    assert "not printed" in m.trace(f, {"a": "Revenues | 111 | 100"}.get)
    assert "quote" in m.trace(f, {"a": "Sales | 110 | 100"}.get)


def test_trace_catches_a_changed_number():
    f = m.fact("growth_now", result(), "US dollars") | {"value": 11.0}
    assert "sum" in m.trace(f, {"a": "Revenues | 110 | 100"}.get)


def test_thousands_become_millions_and_rupees_are_named():
    f = m.fact("revenue", result("thousand dollars", "f1 * 1000"), "US dollars")
    assert f["shown"] == "USD 110 million"
    assert m.trace(f, {"a": "Revenues | 110 | 100"}.get) == ""
    assert m.fact("revenue", result("million", "f1"), "Indian rupees")["shown"].startswith("INR")


def test_wrong_unit_or_handed_over_goes_to_a_person():
    assert m.fact("growth_now", result("plain number"), "US dollars")["value"] is None
    assert m.fact("growth_now", result(problem="not found"), "US dollars")["why"] == "not found"


@pytest.mark.parametrize("text", ["Revenue rose 5%.", "Revenue rose ten percent.", "See {profit}."])
def test_typed_figures_are_refused(text):
    facts = {"growth_now": m.fact("growth_now", result(), "US dollars")}
    assert m.wording_problem(words(growth=text), facts)


def test_checked_figures_are_put_in():
    facts = {"growth_now": m.fact("growth_now", result(), "US dollars")}
    text = "A five-year contract. Revenue changed by {growth_now}."
    assert m.wording_problem(words(growth=text), facts) == ""
    assert m.fill_in(text, facts).endswith("changed by 10.0%.")
    facts["growth_now"]["value"] = None
    assert "could not be confirmed" in m.wording_problem(words(growth=text), facts)


def test_rating_rules():
    good = {"growth_now": 7, "op_margin_now": 16, "op_margin_before": 15, "debt_to_equity": 0.1,
            "interest_cover": 40, "current_ratio": 2, "america_share": 50}  # fmt: skip
    assert m.recommend(m.scorecard(good)) == "Go ahead"
    fell = m.scorecard(good | {"op_margin_before": 19})
    assert fell["profitability"][0] == "watch"
    weak = m.scorecard(good | {"growth_now": -1})
    assert m.recommend(weak) == "Go ahead with conditions"
    assert m.recommend(m.scorecard(good | {"growth_now": -1, "interest_cover": 2})).startswith("Do")
    assert m.recommend(m.scorecard({})) == "Not enough evidence"
    assert m.scorecard(good | {"debt_to_equity": None})["debt"][1].count("missing") == 1


def test_risk_quote_must_be_on_the_page():
    risk = m.Risk(title="Lawsuit", statement="It is being sued.", quote="We are sued.", page=1)
    assert m.risk_problem(risk, ["Today we are sued."]) == ""
    assert m.risk_problem(risk, ["All is well."])


def test_every_company_gets_the_same_questions():
    assert len({tuple(questions_for(c)) for c in COMPANIES.values()}) == 1


def test_two_revenue_totals_are_noticed_but_rounding_is_not():
    report = "| Revenues | 24 | 890,884 | 926,240 |\n| Cost of revenues | 1 | 927,000 |"
    assert "926,240 million" in m.other_revenue(928093.0, report)
    assert m.other_revenue(926240.4, report) == ""
    assert m.other_revenue(None, report) == ""
