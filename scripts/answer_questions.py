"""Ask the AI model the questions of one set, using pages already found. This costs money.

Usage: python scripts/answer_questions.py VERSION [SET] [HOW_MANY]
SET: practice (the default), tuning, check or confirm.
VERSION: basic, labels, two_way, rerank or right_page. Answers are saved one by one, so a run
that stops can be started again without paying twice.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from ragsearch.answerer import EFFORT, MODEL, Answerer
from ragsearch.budget import Budget
from ragsearch.data import load_pages, load_set
from ragsearch.passages import label_for

VERSIONS = ("basic", "labels", "two_way", "rerank", "right_page")


def main(version: str, which: str, how_many: int | None) -> None:
    if version not in VERSIONS:
        raise SystemExit(f"Choose one of {VERSIONS}")
    questions = load_set(which)
    file = which if which in ("practice", "confirm", "final") else "development"
    found = pd.read_csv(f"results/{file}_pages.csv", keep_default_na=False).set_index("id")
    pages = load_pages().set_index("context_id")
    out = Path(f"results/answers/{which}_{version}.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(x)["id"] for x in out.read_text().splitlines()} if out.exists() else set()
    budget = Budget()
    before = budget.spent
    answerer = Answerer(budget)

    def ask(q):
        ids = [p for p in found.loc[q.id, version].split(";") if p]
        texts = []
        for i in ids:
            page = pages.loc[i]
            # Only labelled versions get to see the company and year.
            label = "" if version == "basic" else label_for(page.company_name, page.report_year)
            texts.append(f"{label}\n{page.context}".strip())
        reply = answerer.ask(q.question, texts, f"{which} {version}")
        cited = [ids[n - 1] for n in reply.source_pages if 1 <= n <= len(ids)]
        return {"id": q.id, "pages": ids, "cited": cited, "model": MODEL, "effort": EFFORT,
                **asdict(reply)}  # fmt: skip

    todo = [q for q in questions.itertuples() if q.id not in done and found.loc[q.id, version]]
    todo = todo[:how_many]
    failed = 0
    with ThreadPoolExecutor(10) as pool, out.open("a") as f:
        for job in as_completed([pool.submit(ask, q) for q in todo]):
            try:
                f.write(json.dumps(job.result()) + "\n")
                f.flush()
            except Exception as problem:  # noqa: BLE001  (shown, and the question stays to do)
                failed += 1
                print("failed:", type(problem).__name__, str(problem)[:200], flush=True)
    print(f"{version}: {len(todo) - failed} answered, {failed} failed, "
          f"${budget.spent - before:.4f} this run, ${budget.spent:.4f} so far")  # fmt: skip


if __name__ == "__main__":
    main(
        sys.argv[1],
        sys.argv[2] if len(sys.argv) > 2 else "practice",
        int(sys.argv[3]) if len(sys.argv) > 3 else None,
    )
