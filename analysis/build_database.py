"""Put every saved AI decision into one SQLite database, so it can be questioned with SQL. Free.

Usage: python build_database.py            practice, check and confirm sets only
       python build_database.py --final    the final set as well (after RISK_RULES.md is frozen)

Verdicts come from the frozen checker (src/ragsearch/answers.py). No AI is called.
"""

import json
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
from ragsearch.answers import Reference, check  # noqa: E402

DATABASE = HERE / "decisions.db"
SETS = {
    "practice": ["basic", "labels", "two_way", "rerank", "agent2"],
    "check": ["basic", "labels", "two_way", "agent2"],
    "confirm": ["basic", "labels", "two_way", "agent3"],
    "final": ["basic", "labels", "two_way", "rerank", "agent3"],
}

SCHEMA = """
CREATE TABLE pages (page TEXT PRIMARY KEY, company TEXT, report_year INTEGER);
CREATE TABLE questions (
    set_name TEXT, id TEXT, question TEXT, company TEXT, kind TEXT,
    answerable INTEGER,          -- 1 if the page with the answer was left in the search
    answer_page TEXT, PRIMARY KEY (set_name, id));
CREATE TABLE decisions (
    set_name TEXT, version TEXT, id TEXT, answer TEXT,
    result TEXT,                 -- right, wrong, refused or unreadable
    released INTEGER,            -- 1 if an answer was given, 0 if it went to a person
    wrong INTEGER,               -- 1 if the released answer was wrong
    cites_right_page INTEGER, first_cited_page TEXT, pages_cited INTEGER, searches INTEGER,
    handed_over_because TEXT, usd REAL, seconds REAL,
    PRIMARY KEY (set_name, version, id));
CREATE TABLE agent_steps (
    set_name TEXT, version TEXT, id TEXT, step_no INTEGER, try_no INTEGER,
    step TEXT,                   -- draft, figures, evidence (first checker) or again (second)
    answer TEXT, result TEXT, objection TEXT, usd REAL,
    PRIMARY KEY (set_name, version, id, step_no));
"""


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def reference(q) -> Reference:
    return Reference(q.kind, q.value, q.scale, q.either_sign)


def load(db: sqlite3.Connection, which: str) -> None:
    q = pd.read_csv(ROOT / f"questions/{which}.csv")
    keep = ["id", "question", "company", "kind", "answerable", "answer_page"]
    q[keep].assign(set_name=which).to_sql("questions", db, if_exists="append", index=False)
    refs = {r.id: (reference(r), r.answer_page) for r in q.itertuples()}
    for version in SETS[which]:
        replies = read_jsonl(ROOT / f"results/answers/{which}_{version}.jsonl")
        if {r["id"] for r in replies} != set(refs) or len(replies) != len(refs):
            raise SystemExit(f"{which} {version} is not complete")
        rows, steps = [], []
        for r in replies:
            ref, right_page = refs[r["id"]]
            result = check(r["answer"], ref).result
            cited = r["cited"]
            rows.append((
                which, version, r["id"], r["answer"], result, result != "refused",
                result in ("wrong", "unreadable"), right_page in cited,
                cited[0] if cited else None, len(cited), r.get("searches", 1),
                r.get("handed_over_because", ""), r["usd"], r["seconds"],
            ))  # fmt: skip
            tries = 0
            for n, t in enumerate(r.get("tries", []), 1):
                tries += t["step"] == "draft"
                got = check(t["answer"], ref).result if t["answer"] else "refused"
                steps.append((which, version, r["id"], n, tries, t["step"], t["answer"], got,
                              t["problem"], t["usd"]))  # fmt: skip
        db.executemany(f"INSERT INTO decisions VALUES ({','.join('?' * 14)})", rows)
        db.executemany(f"INSERT INTO agent_steps VALUES ({','.join('?' * 10)})", steps)


def build(with_final: bool, path: Path = DATABASE) -> None:
    path.unlink(missing_ok=True)
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)
        pages = pd.read_csv(HERE / "pages.csv")
        pages.columns = ["page", "company", "report_year"]
        pages.to_sql("pages", db, if_exists="append", index=False)
        for which in SETS:
            if which != "final" or with_final:
                load(db, which)
        if with_final:
            with (ROOT / "questions/final_access_log.csv").open("a") as log:
                log.write(f"{datetime.now(UTC):%Y-%m-%d %H:%M:%S},analysis,"
                          "saved final answers read for the SQL analysis and risk score; "
                          "no system run\n")  # fmt: skip
        print(db.execute("SELECT set_name, version, COUNT(*), SUM(released), SUM(wrong) "
                         "FROM decisions GROUP BY 1, 2").fetchall())  # fmt: skip


if __name__ == "__main__":
    build("--final" in sys.argv)
