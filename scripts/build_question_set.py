"""Turn the drawn order plus the reviewer's decisions into the finished question set.

Usage: build_question_set.py practice|final
Writes <name>.csv (the set), <name>_changes.csv (every removal and correction, with reasons)
and <name>_hidden_pages.csv (pages taken out of the search so some questions have no answer).
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from draw_questions import SEEDS, candidates

from ragsearch.answers import Reference, check
from ragsearch.data import load_pages
from ragsearch.evidence import derive, figures, pages_holding

SIZES = {"practice": (200, 40), "final": (981, 196)}  # (questions, how many lose their page)
Q = Path("questions")


def apply_decisions(rows: pd.DataFrame, decisions: pd.DataFrame) -> pd.DataFrame:
    out = []
    for order, row in rows.iterrows():
        ref, action, code, note = row.reference, "keep", "", ""
        if order in decisions.index:
            d = decisions.loc[order]
            action, code, note = d.action, d.code, d.note
            if action == "correct":
                ref = Reference(d.kind, float(d.value), float(d.scale or 1), d.either_sign == "1")
        typed = [str(row.program_answer), str(row.program_answer * 100), str(row.original_answer)]
        loose = Reference(ref.kind, ref.value, ref.scale, True)
        fits = [ref.kind == "yesno" or check(t, loose).result == "right" for t in typed]
        out.append(
            {
                "order": order, "id": row.id, "question": row.question, "kind": ref.kind,
                "value": ref.value, "scale": ref.scale, "either_sign": ref.either_sign,
                "answer_page": row.context_id, "company": row.company_name, "action": action,
                "code": code, "note": note, "dataset_stored": row.program_answer,
                "dataset_typed": row.original_answer,
                "stored_ok": fits[0] or fits[1], "typed_ok": fits[2],
            }
        )  # fmt: skip
    return pd.DataFrame(out)


def pick_hidden(kept, evidence, pages, target: int, rng, needed: dict[int, list[float]], by_hand):
    """Choose whole answer pages at random until exactly `target` questions have lost theirs."""
    unknown = []
    for q in kept.itertuples():
        if q.order not in needed:
            found = None if q.kind == "yesno" else derive(q.value, figures(evidence[q.order]))
            if found:
                needed[q.order] = found[1]
            else:
                unknown.append(q.order)
    if unknown:
        raise SystemExit(f"List the figures these questions need: {unknown}")
    counts = kept.answer_page.value_counts()
    hidden, extra, total, used = [], {}, 0, set(kept.answer_page)
    for page in rng.permutation(sorted(counts.index)):
        if total == target:
            break
        if total + counts[page] > target or page in extra:
            continue
        copies: set[str] = set()
        for q in kept[kept.answer_page == page].itertuples():
            copies |= set(pages_holding(needed[q.order], pages, q.company, page))
            copies |= by_hand.get(q.order, set())
        if copies & (used | set(hidden)):
            print(f"skipped {page}: another question depends on {sorted(copies & used)}")
            continue
        hidden.append(page)
        extra |= dict.fromkeys(sorted(copies), page)
        total += counts[page]
    if total != target:
        raise SystemExit(f"Only {total} of {target} questions could lose their page.")
    return hidden, extra


def main(name: str) -> None:
    size, target = SIZES[name]
    decisions = pd.read_csv(Q / f"{name}_decisions.csv", dtype=str, keep_default_na=False)
    decisions = decisions.astype({"order": int}).set_index("order")
    rows = candidates(name, "review")
    reviewed = apply_decisions(rows, decisions)
    kept = reviewed[reviewed.action != "remove"].head(size)
    reviewed = reviewed[reviewed.order <= kept.order.max()]
    if stray := set(decisions.index) - set(reviewed.order):
        raise SystemExit(f"Decisions for questions outside the set: {sorted(stray)}")
    for page, group in kept.groupby("answer_page"):
        for a, b in ((a, b) for a in group.itertuples() for b in group.itertuples()):
            if a.order < b.order and a.kind == b.kind != "yesno" and np.isclose(a.value, b.value):
                raise SystemExit(f"{a.order} and {b.order} have the same page and answer.")

    file = Q / f"{name}_needed_figures.csv"
    needed = {}
    if file.exists():
        for r in pd.read_csv(file, dtype={"figures": str}).itertuples():
            needed[r.order] = [float(x) for x in r.figures.split(";")]
    by_hand: dict[int, set[str]] = {}  # pages giving the answer in other words, found by reading
    for r in pd.read_csv(Q / f"{name}_other_answer_pages.csv").itertuples():
        by_hand.setdefault(r.order, set()).add(r.page)
    rng = np.random.default_rng([SEEDS[name], 2])
    hidden, extra = pick_hidden(kept, rows.evidence, load_pages(), target, rng, needed, by_hand)

    done = kept.assign(answerable=~kept.answer_page.isin(hidden))
    done[["id", "question", "kind", "value", "scale", "either_sign", "answer_page", "company",
          "answerable"]].to_csv(Q / f"{name}.csv", index=False)  # fmt: skip
    changes = reviewed[reviewed.action != "keep"]
    changes.drop(columns=["company", "answer_page"]).to_csv(Q / f"{name}_changes.csv", index=False)
    pd.DataFrame(
        [(p, "answer page") for p in hidden] + [(p, f"copy of {o}") for p, o in extra.items()],
        columns=["page", "why"],
    ).to_csv(Q / f"{name}_hidden_pages.csv", index=False)

    removed = changes[changes.action == "remove"]
    print(f"{name}: reviewed {len(reviewed)}, kept {len(done)}, removed {len(removed)}")
    print("removed by reason:", removed.code.value_counts().to_dict())
    print("kept, stored answer wrong:", int((~kept.stored_ok).sum()))
    print("kept, typed answer wrong or missing:", int((~kept.typed_ok).sum()))
    print("kept, both wrong:", int((~kept.stored_ok & ~kept.typed_ok).sum()))
    print("answerable:", int(done.answerable.sum()), "no answer:", int((~done.answerable).sum()))
    print("hidden pages:", len(hidden), "plus copies:", len(extra))
    print("kinds:", done.kind.value_counts().to_dict(), "pages:", done.answer_page.nunique())


if __name__ == "__main__":
    main(sys.argv[1])
