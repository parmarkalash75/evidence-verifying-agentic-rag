import pandas as pd
import pytest

from ragsearch import data
from ragsearch.answers import Reference, check, paper_match
from ragsearch.references import propose

GROWTH = Reference("percent", 21.156)
CASH = Reference("number", 637, 1e6)
RATIO = Reference("ratio", 1.5226)


@pytest.mark.parametrize(
    "answer, ref, result",
    [
        ("21.2%", GROWTH, "right"),
        ("21.16 percent", GROWTH, "right"),
        ("21%", GROWTH, "right"),  # honest rounding, two digits
        ("0.2116", GROWTH, "right"),  # the same amount written as a fraction
        ("21.2", GROWTH, "right"),
        ("2116 bps", GROWTH, "right"),
        ("an increase of 21.2%", GROWTH, "right"),
        ("20%", GROWTH, "wrong"),
        ("0.212%", GROWTH, "wrong"),
        ("-21.2%", GROWTH, "wrong"),
        ("decreased by 21.2%", GROWTH, "wrong"),
        ("$21.2", GROWTH, "wrong"),
        ("21.2 million", GROWTH, "wrong"),
        ("$637 million", CASH, "right"),
        ("$ 637", CASH, "right"),
        ("637,000,000", CASH, "right"),
        ("$0.637 billion", CASH, "right"),
        ("637 billion", CASH, "wrong"),
        ("637%", CASH, "wrong"),
        ("$(637) million", CASH, "wrong"),
        ("645", CASH, "wrong"),
        ("643", CASH, "right"),  # within 1%
        ("1.52x", RATIO, "right"),
        ("1.5 to 1", RATIO, "right"),
        ("152%", RATIO, "right"),
        ("152", RATIO, "wrong"),
        ("(5.4)%", Reference("percent", -5.4), "right"),
        ("−5.4 %", Reference("percent", -5.4), "right"),
        ("3%", Reference("percent", 3.4), "wrong"),  # one digit is too rough
        ("5%", Reference("percent", -5.0, either_sign=True), "right"),
        ("2015", Reference("exact", 2016), "wrong"),
        ("2016", Reference("exact", 2016), "right"),
        ("0", Reference("number", 0), "right"),
        ("1", Reference("number", 0), "wrong"),
        ("360", Reference("bps", 360), "right"),
        ("360 bps", Reference("bps", 360), "right"),
        ("3.6 percentage points", Reference("bps", 360), "right"),
        ("3.6", Reference("bps", 360), "wrong"),
        ("Yes", Reference("yesno", 1), "right"),
        ("no", Reference("yesno", 1), "wrong"),
        ("maybe", Reference("yesno", 1), "unreadable"),
        ("I don't know", GROWTH, "refused"),
        ("", GROWTH, "refused"),
        (None, GROWTH, "refused"),
        ("21.2% or 35%", GROWTH, "unreadable"),
        ("it grew a lot", GROWTH, "unreadable"),
    ],
)
def test_verdicts(answer, ref, result):
    assert check(answer, ref).result == result


def test_reasons_name_the_kind_of_mistake():
    assert "direction" in check("-21.2%", GROWTH).reason
    assert "scale" in check("637 billion", CASH).reason
    assert check("99%", GROWTH).reason == "different number"


def test_paper_rule_is_looser():
    assert paper_match(-2.12, 21.2) and paper_match(637, 637e6)
    assert not paper_match(640, 625)


def test_proposed_references():
    ref, flags = propose("What was the percentage growth?", 0.21156, "21.2%", "", "")
    assert (ref.kind, round(ref.value, 3), flags) == ("percent", 21.156, [])
    ref, _ = propose("What percentage came from Canada?", 24.691, "24.69%", "", "")
    assert ref.value == 24.691
    ref, flags = propose("What was the net change?", 19.2, "18.6", "", "( in millions )")
    assert ref.scale == 1e6 and flags
    assert propose("Did it rise?", 1.0, "yes", "", "")[0] == Reference("yesno", 1.0)


def test_final_questions_only_open_for_a_logged_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "ACCESS_LOG", tmp_path / "log.csv")
    monkeypatch.setattr(data, "_with_evidence", lambda split: pd.DataFrame())
    with pytest.raises(PermissionError):
        data.open_final_questions("run a system", "")
    with pytest.raises(PermissionError):
        data.load_for_review("test")
    assert not data.ACCESS_LOG.exists()
    data.open_final_questions("draw", "first draw, seed written")
    assert "draw,first draw; seed written" in data.ACCESS_LOG.read_text()
