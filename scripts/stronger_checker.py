"""Trial: would a stronger model catch the wrong answers the agent released? This costs money.

Usage: python scripts/stronger_checker.py [HOW_MANY]     Rules: questions/SELF_CHECK_RULES.md.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from score_agent import load, rate

from ragsearch.agent import Draft, Model, SelfCheckingAgent
from ragsearch.budget import Budget
from ragsearch.data import load_pages, load_set
from ragsearch.passages import label_for

STRONGER = "gpt-6.2-sol"
OUT = Path("results/answers/check_stronger_checker.jsonl")


def main(how_many: int | None) -> None:
    pages, budget = load_pages(), Budget()
    before = budget.spent
    texts = {p.context_id: f"{label_for(p.company_name, p.report_year)}\n{p.context}"
             for p in pages.itertuples()}  # fmt: skip
    checker = Model(budget, STRONGER)
    agent = SelfCheckingAgent(None, texts.__getitem__, None, checker, "check stronger")
    answers = load("check", "agent2", load_set("check"))
    released = answers[answers.result != "refused"]
    done = {json.loads(x)["id"] for x in OUT.read_text().splitlines()} if OUT.exists() else set()
    todo = [r for r in released.itertuples() if r.id not in done][:how_many]

    def review(r):
        last = [t for t in r.tries if t["step"] == "draft"][-1]
        state = {"question": r.question, "pages": last["pages"], "answer": r.answer,
                 "draft": Draft(**last["form"])}  # fmt: skip
        s = agent.check_evidence(state)
        return {"id": r.id, "objects": bool(s["problem"]), "problem": s["problem"],
                "review": s["tries"][-1]["form"], "usd": s["usd"]}  # fmt: skip

    with ThreadPoolExecutor(12) as pool, OUT.open("a") as f:
        for row in pool.map(review, todo):
            f.write(json.dumps(row) + "\n")
            f.flush()
    print(f"${budget.spent - before:.4f} this run, ${budget.spent:.4f} so far")
    looked = pd.DataFrame(map(json.loads, OUT.read_text().splitlines()))
    t = answers.merge(looked[["id", "objects"]], on="id", how="left")
    t["objects"] = t.objects.eq(True)
    print("wrong answers caught:", rate(t[t.wrong].objects))
    print("right answers lost:", rate(t[t.result == "right"].objects))
    print("wrong answers left:", rate(t.wrong & ~t.objects))
    can = t[t.answerable]
    print("coverage left:", rate((can.result != "refused") & ~can.objects))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
