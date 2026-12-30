"""Draw extra development questions from the train split. Rules: questions/SELF_CHECK_RULES.md.

Writes questions/development.csv (400 tuning and 600 check questions) and
questions/development_hidden_pages.csv.
"""

import numpy as np
import pandas as pd

from ragsearch.data import load_for_review, load_pages
from ragsearch.evidence import derive, figures, pages_holding
from ragsearch.references import propose

SEED = 20261231
SIZES = {"tuning": 400, "check": 600}
SHARE_HIDDEN = 0.2


def main():
    rows = load_for_review("train").sort_values("id").reset_index(drop=True)
    others = set(load_for_review("dev").context_id)
    rng = np.random.default_rng(SEED)
    rows = rows.iloc[rng.permutation(len(rows))]
    kept, used = [], set(others)
    for r in rows.itertuples():
        if r.context_id in used:
            continue
        ref, flags = propose(
            r.question, r.program_answer, r.original_answer, f"{r.evidence} {r.context}", r.table
        )
        if flags:
            continue
        used.add(r.context_id)
        kept.append({"id": r.id, "question": r.question, "kind": ref.kind, "value": ref.value,
                     "scale": ref.scale, "either_sign": ref.either_sign,
                     "answer_page": r.context_id, "company": r.company_name,
                     "evidence": r.evidence})  # fmt: skip
        if len(kept) == sum(SIZES.values()):
            break
    q = pd.DataFrame(kept)
    q["set"] = [name for name, n in SIZES.items() for _ in range(n)]
    pages, hidden, answer_pages = load_pages(), {}, set(q.answer_page)
    lost, no_figures = set(), 0
    for name, n in SIZES.items():
        group = q[q.set == name]
        for i in rng.permutation(group.index):
            if len(lost & set(group.index)) == n * SHARE_HIDDEN:
                break
            r = q.loc[i]
            found = None if r.kind == "yesno" else derive(r.value, figures(r.evidence))
            if not found:  # cannot look for copies of the answer, so the page stays in
                no_figures += 1
                continue
            copies = set(pages_holding(found[1], pages, r.company, r.answer_page))
            if copies & answer_pages or r.answer_page in hidden:
                continue
            hidden[r.answer_page] = "answer page"
            hidden |= {c: f"copy of {r.answer_page}" for c in sorted(copies)}
            lost.add(i)
    q["answerable"] = ~q.index.isin(lost)
    q.drop(columns="evidence").to_csv("questions/development.csv", index=False)
    pd.DataFrame(hidden.items(), columns=["page", "why"]).to_csv(
        "questions/development_hidden_pages.csv", index=False
    )
    assert not set(q[q.answerable].answer_page) & set(hidden)
    print(q.groupby("set").answerable.agg(["size", "sum"]), len(hidden), "pages hidden")
    print("kinds:", q.kind.value_counts().to_dict(), "| skipped, figures not found:", no_figures)


if __name__ == "__main__":
    main()
