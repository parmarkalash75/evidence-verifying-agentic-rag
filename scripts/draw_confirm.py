"""Draw 600 new questions to test the stronger checker. Rules: questions/CONFIRM_RULES.md.

Writes questions/confirm_drawn.csv (before the review) and questions/confirm_hidden_pages.csv.
"""

import numpy as np
import pandas as pd

from ragsearch.data import load_for_review, load_pages
from ragsearch.evidence import derive, figures, pages_holding
from ragsearch.references import propose

SEED, SIZE, HIDDEN = 20261232, 600, 120


def main():
    rows = load_for_review("train").sort_values("id").reset_index(drop=True)
    first = pd.read_csv("questions/development.csv")
    left = first[first.set == "check"].iloc[400:]
    used = set(first.answer_page) | set(load_for_review("dev").context_id)
    rng = np.random.default_rng(SEED)
    chosen = list(left.id)
    for r in rows.iloc[rng.permutation(len(rows))].itertuples():
        if len(chosen) == SIZE:
            break
        if r.context_id in used:
            continue
        _, flags = propose(
            r.question, r.program_answer, r.original_answer, f"{r.evidence} {r.context}", r.table
        )
        if not flags:
            used.add(r.context_id)
            chosen.append(r.id)
    assert len(chosen) == SIZE
    table = rows.set_index("id").loc[chosen].reset_index()
    out = []
    for r in table.itertuples():
        ref, _ = propose(
            r.question, r.program_answer, r.original_answer, f"{r.evidence} {r.context}", r.table
        )
        out.append({"id": r.id, "question": r.question, "kind": ref.kind, "value": ref.value,
                    "scale": ref.scale, "either_sign": ref.either_sign,
                    "answer_page": r.context_id, "company": r.company_name})  # fmt: skip
    q = pd.DataFrame(out)
    assert q.answer_page.is_unique
    pages, answer_pages, hidden, lost = load_pages(), set(q.answer_page), {}, set()
    for i in rng.permutation(q.index):
        if len(lost) == HIDDEN:
            break
        r = q.loc[i]
        found = None if r.kind == "yesno" else derive(r.value, figures(table.evidence[i]))
        if not found or r.answer_page in hidden:
            continue
        copies = set(pages_holding(found[1], pages, r.company, r.answer_page))
        if copies & answer_pages:
            continue
        hidden[r.answer_page] = "answer page"
        hidden |= {c: f"copy of {r.answer_page}" for c in sorted(copies)}
        lost.add(i)
    q["answerable"] = ~q.index.isin(lost)
    assert not set(q[q.answerable].answer_page) & set(hidden)
    q.to_csv("questions/confirm_drawn.csv", index=False)
    pd.DataFrame(hidden.items(), columns=["page", "why"]).to_csv(
        "questions/confirm_hidden_pages.csv", index=False
    )
    print(len(q), "drawn,", q.answerable.sum(), "answerable,", len(hidden), "pages hidden")


if __name__ == "__main__":
    main()
