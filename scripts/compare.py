"""Head-to-head comparisons on the same 883 questions: is one version really better?"""

import pandas as pd

from ragsearch.evaluate import gain

ranks = pd.read_csv("results/practice_883_ranks.csv")
L, T = "labelled", "labelled, tables whole"
for new, old in (
    (f"{L} | keyword", f"{L} | two_way"),
    (f"{L} | keyword (stock words)", f"{L} | two_way (stock words)"),
    (f"{L} | keyword (stock words)", f"{L} | keyword"),
    (f"{T} | meaning", f"{L} | meaning"),
    (f"{T} | keyword", f"{L} | keyword"),
    (f"{T} | two_way", f"{L} | two_way"),
    (f"{T} | keyword (stock words)", f"{L} | keyword (stock words)"),
    (f"{T} | two_way (stock words)", f"{L} | two_way (stock words)"),
):
    for k in (1, 3):
        change, low, high = gain(ranks[new].to_numpy(), ranks[old].to_numpy(), k)
        print(f"top-{k}: {new} minus {old}: {change:+.1f} ({low:+.1f} to {high:+.1f})")
