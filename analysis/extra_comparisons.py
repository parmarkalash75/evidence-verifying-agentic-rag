"""Comparisons added AFTER the final results were seen, so they are descriptions, not tests. Free.

Base assumptions only. Writes results/extra_comparisons.csv.
"""

import numpy as np
import pandas as pd

from cost_model import Assumptions, costs, policies
from risk_score import RESULTS, ranges

PAIRS = [
    ("agent3: check every answer", "two_way: check every answer"),
    ("agent3: check nothing", "two_way: check nothing"),
    ("agent3: check every answer", "agent3: check nothing"),
    ("agent3: check every answer", "no AI"),
]

if __name__ == "__main__":
    a, plans, rows = Assumptions(), policies("final"), []

    def total(name: str) -> np.ndarray:
        t, rule = plans[name]
        return costs(t, rule(t, a), a).sum(axis=1).to_numpy()

    for new, old in PAIRS:
        t = plans[new][0]
        x, y = total(new), np.full(len(t), a.find) if old == "no AI" else total(old)
        m = {"x": lambda d: (d.new / d.old - 1) * 100}
        low, high = ranges(t, {"new": x, "old": y}, m)["x"]
        rows.append({"way": new, "against": old, "dollars a question": round(x.mean(), 2),
                     "other": round(y.mean(), 2),
                     "change": f"{(x.sum() / y.sum() - 1) * 100:+.1f}% ({low:+.1f} to {high:+.1f})"})
    pd.DataFrame(rows).to_csv(RESULTS / "extra_comparisons.csv", index=False)
    print(pd.DataFrame(rows).to_string())
