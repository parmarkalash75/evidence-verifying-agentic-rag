import numpy as np
import pandas as pd
import pytest

from ragsearch import data, embed
from ragsearch.evaluate import MISSING, gain, mrr, rank_of, top
from ragsearch.keywords import KeywordEncoder, words
from ragsearch.passages import make_passages, split_keeping_tables, split_table, split_words

TABLE = "| | 2008 | 2009 |\n|---:|:---|:---|\n| 0 | cash | 5 |\n| 1 | debt | 7 |"


def test_windows_overlap_and_lose_nothing():
    text = " ".join(str(i) for i in range(500))
    parts = [p.split() for p in split_words(text)]
    assert [len(p) for p in parts] == [200, 200, 180]
    assert parts[0][-40:] == parts[1][:40]
    assert {w for p in parts for w in p} == set(text.split())


def test_short_page_is_one_passage():
    assert split_words("only a few words") == ["only a few words"]


def test_table_stays_whole_with_its_lead_in():
    parts = split_keeping_tables(f"cash and debt were :\n{TABLE}\nsee note 5 .", TABLE)
    assert len(parts) == 3
    assert parts[1].startswith("cash and debt were :") and "| 1 | debt | 7 |" in parts[1]


def test_long_table_repeats_its_headings():
    rows = "\n".join(f"| {i} | item | {i} |" for i in range(100))
    parts = split_table("| | name | value |\n|---|---|---|\n" + rows, "lead in", size=100)
    assert len(parts) > 1
    assert all("| | name | value |" in p for p in parts)
    assert sum(p.count("item") for p in parts) == 100


def test_label_only_when_asked():
    pages = pd.DataFrame(
        [
            {
                "context_id": "a",
                "context": "hi",
                "table": TABLE,
                "company_name": "Intel",
                "report_year": 2013,
            }
        ]
    )
    assert make_passages(pages, labelled=False)[0].text == "hi"
    assert make_passages(pages, labelled=True)[0].text == "Intel annual report 2013. hi"


def test_words_keep_decimals():
    assert words("Libor plus 2.05% , $ 3.8 Million") == ["libor", "plus", "2.05", "3.8", "million"]


def test_bm25_by_hand():
    encoder = KeywordEncoder(["cash cash debt", "cash"])  # average length 2
    first = encoder.passages()[0]
    weights = dict(zip(first.indices, first.values))
    penalty = 1.5 * (0.25 + 0.75 * 3 / 2)
    assert weights[encoder.vocabulary["cash"]] == pytest.approx(2 * 2.5 / (2 + penalty))
    assert encoder.question("cash unknown cash").values == [2.0]


def test_scores():
    ranks = np.array([1, 3, 4, MISSING])
    assert rank_of("b", ["a", "b"]) == 2 and rank_of("z", ["a"]) == MISSING
    assert top(ranks, 3) == 50
    assert mrr(ranks) == pytest.approx((1 + 1 / 3 + 1 / 4) / 4)
    assert gain(ranks, ranks) == (0, 0, 0)


def test_test_questions_are_locked(monkeypatch):
    with pytest.raises(PermissionError):
        data.load_questions("test")
    raw = pd.DataFrame({c: ["x"] for c in data.PAGE_COLUMNS + data.SECRET_COLUMNS})
    monkeypatch.setattr(data, "hf_hub_download", lambda *a, **k: "unused")
    monkeypatch.setattr(data.pd, "read_json", lambda *a, **k: raw.copy())
    assert not set(data._read("test").columns) & set(data.SECRET_COLUMNS)


def test_cache_notices_changed_text():
    assert embed.cache_path(["a", "b"]) != embed.cache_path(["a", "c"])
    assert embed.cache_path(["ab"]) != embed.cache_path(["a", "b"])
