"""Run the self-checking agent on one question set. This costs money.

Usage: python scripts/run_agent.py VERSION SET [HOW_MANY]      (needs Qdrant and find_pages.py)
VERSION is one of VERSIONS below. SET: practice, tuning, check or confirm. Answers are saved one by one.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from ragsearch.agent import Model, SelfCheckingAgent
from ragsearch.budget import Budget
from ragsearch.data import load_pages, load_set
from ragsearch.passages import label_for
from ragsearch.searcher import Searcher

VERSIONS = {
    # agent1 was the first try. Its code is kept in results/agent_versions/.
    "agent2": {},  # clearer instructions, the writer sees what was wrong, page numbers settled
    # agent3 also has a stronger model check what Luna has passed.
    "agent3": {"second": {"model": "gpt-6.2-sol"}},
}


def main(version: str, which: str, how_many: int | None) -> None:
    settings = dict(VERSIONS[version])
    questions, pages = load_set(which), load_pages()
    file = which if which in ("practice", "confirm", "final") else "development"
    hidden = set(pd.read_csv(f"questions/{file}_hidden_pages.csv").page)
    search = Searcher(f"{file}_labelled", pages, hidden)
    texts = {p.context_id: f"{label_for(p.company_name, p.report_year)}\n{p.context}"
             for p in pages.itertuples()}  # fmt: skip
    budget = Budget()
    before = budget.spent
    writer = Model(budget)
    checker = Model(budget, **settings.pop("checker", {}))
    second = settings.pop("second", None)
    second = Model(budget, **second) if second else None
    agent = SelfCheckingAgent(
        search, texts.__getitem__, writer, checker, f"{which} {version}", second=second, **settings
    )
    out = Path(f"results/answers/{which}_{version}.jsonl")
    done = {json.loads(x)["id"] for x in out.read_text().splitlines()} if out.exists() else set()
    todo = [q for q in questions.itertuples() if q.id not in done][:how_many]
    failed = 0
    with ThreadPoolExecutor(15) as pool, out.open("a") as f:
        jobs = {pool.submit(agent.run, q.question): q.id for q in todo}
        for job in as_completed(jobs):
            try:
                f.write(json.dumps({"id": jobs[job], **job.result()}) + "\n")
                f.flush()
            except Exception as problem:  # noqa: BLE001  (shown, and the question stays to do)
                failed += 1
                print("failed:", type(problem).__name__, str(problem)[:200], flush=True)
    print(f"{version} on {which}: {len(todo) - failed} done, {failed} failed, "
          f"${budget.spent - before:.4f} this run, ${budget.spent:.4f} so far")  # fmt: skip


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else None)
