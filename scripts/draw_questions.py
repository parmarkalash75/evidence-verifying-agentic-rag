"""Shuffle a split with its written seed and save the order questions are reviewed in."""

import sys
from pathlib import Path

import numpy as np

from ragsearch import data
from ragsearch.references import propose

SEEDS = {"practice": 20261228, "final": 20261229}


def candidates(name: str, purpose: str = "draw"):
    if name == "final":
        rows = data.open_final_questions(purpose, f"seed {SEEDS[name]}")
    else:
        rows = data.load_for_review("dev")
    rows = rows.sort_values("id").reset_index(drop=True)
    order = np.random.default_rng(SEEDS[name]).permutation(len(rows))
    rows = rows.iloc[order].reset_index(drop=True)
    proposed = [
        propose(
            r.question, r.program_answer, r.original_answer, f"{r.evidence} {r.context}", r.table
        )
        for r in rows.itertuples()
    ]
    return rows.assign(
        reference=[p[0] for p in proposed], flags=["; ".join(p[1]) for p in proposed]
    )


if __name__ == "__main__":
    name = sys.argv[1]
    Path("questions").mkdir(exist_ok=True)
    candidates(name)[["id", "context_id"]].to_csv(
        f"questions/{name}_order.csv", index_label="order"
    )
