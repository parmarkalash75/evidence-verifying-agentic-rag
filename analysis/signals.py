"""Warning signs that can be seen on an answer BEFORE anyone knows whether it is right.

Nothing here may use the answer key. Each sign comes from the answers of the versions, the pages
they cited, or the question's own words.
"""

import re
import sqlite3

import pandas as pd

from build_database import DATABASE, ROOT, read_jsonl
from ragsearch.answers import Unreadable, parse

OTHERS = ["basic", "labels", "two_way"]


def same(a: str, b: str) -> bool:
    """Do two answers say the same number (within 1%), or the same yes or no?"""
    first, second = a.strip().lower(), b.strip().lower()
    for word in ("yes", "no"):
        if first.startswith(word) or second.startswith(word):
            return first.startswith(word) and second.startswith(word)
    try:
        p, q = parse(a), parse(b)
    except Unreadable:
        return False
    pairs = [(p.value, q.value)]
    pairs += [(p.value * (p.scale or 1), q.value * (q.scale or 1))]
    return any(abs(x - y) <= 0.01 * max(abs(x), abs(y)) for x, y in pairs)


def answer_type(text: str) -> str:
    if re.match(r"(yes|no)\b", text.strip(), re.IGNORECASE):
        return "yesno"
    try:
        p = parse(text)
    except Unreadable:
        return "number"
    return "percent" if p.unit == "percent" else "number"


def signals(set_name: str, version: str, database=DATABASE) -> pd.DataFrame:
    """One row per RELEASED answer of a version, with its signs and (for scoring only) `wrong`."""
    with sqlite3.connect(database) as db:
        t = pd.read_sql(
            "SELECT d.*, q.question, q.answer_page, p.report_year FROM decisions d "
            "JOIN questions q USING (set_name, id) LEFT JOIN pages p ON p.page = d.first_cited_page "
            "WHERE set_name = ? AND version = ? AND released = 1", db, params=(set_name, version),
        )  # fmt: skip
        other = pd.read_sql(
            "SELECT version, id, answer, released, first_cited_page FROM decisions "
            "WHERE set_name = ?", db, params=(set_name,),
        )  # fmt: skip
    replies = {r["id"]: r for r in read_jsonl(ROOT / f"results/answers/{set_name}_{version}.jsonl")}
    names = [o for o in OTHERS if o != version]
    t["differ"], t["silent"] = 0, 0
    for name in names:
        o = other[other.version == name].set_index("id")
        given = [bool(o.released[i]) for i in t.id]
        t["differ"] += [int(g and not same(a, o.answer[i])) for g, a, i in zip(given, t.answer, t.id)]
        t["silent"] += [int(not g) for g in given]
    kinds = [answer_type(a) for a in t.answer]
    t["not_percent"] = [int(k != "percent") for k in kinds]
    t["yesno"] = [int(k == "yesno") for k in kinds]
    years = [[int(y) for y in re.findall(r"\b(?:19|20)\d\d\b", q)] for q in t.question]
    t["year_missing"] = [int(bool(y) and r == r and r not in y) for y, r in zip(years, t.report_year)]
    t["years_named"] = [len(set(y)) for y in years]
    t["many_cited"] = (t.pages_cited > 1).astype(int)
    t["cites_first"] = [int(r.first_cited_page == replies[r.id]["pages"][0]) for r in t.itertuples()]
    t["searched_again"] = (t.searches > 1).astype(int)
    if version.startswith("agent"):
        forms = [[x for x in replies[i]["tries"] if x["step"] == "draft"][-1]["form"] for i in t.id]
        t["unusual_figures"] = [int(len(f["figures"]) != 2) for f in forms]
    return t


def table(set_name: str, version: str, database=DATABASE) -> pd.DataFrame:
    """Every question of one version, released or not."""
    with sqlite3.connect(database) as db:
        return pd.read_sql(
            "SELECT d.*, q.question, q.company, q.answerable, q.answer_page FROM decisions d "
            "JOIN questions q USING (set_name, id) WHERE set_name = ? AND version = ? ORDER BY id",
            db, params=(set_name, version),
        )  # fmt: skip
