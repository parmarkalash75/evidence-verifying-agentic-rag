"""Draw the practice questions a person checks by hand: 12 left as they were, 8 with a fixed answer.

The pick is random with a written seed, so nobody chose easy ones. Writes questions/hand_check.csv.
"""

import numpy as np
import pandas as pd

SEED = 20261230
kept = pd.read_csv("questions/practice.csv")
changes = pd.read_csv("questions/practice_changes.csv").set_index("id")
fixed = changes[(changes.action == "correct") & ~(changes.stored_ok & changes.typed_ok)].index
rng = np.random.default_rng(SEED)
kept["fixed"] = kept.id.isin(fixed)
picks = [
    rng.choice(kept[kept.fixed == flag].index, size, replace=False)
    for flag, size in ((False, 12), (True, 8))
]
order = rng.permutation(np.concatenate(picks))
kept.loc[order, ["id", "question", "kind", "value", "scale", "either_sign", "answer_page",
                 "answerable", "fixed"]].to_csv("questions/hand_check.csv", index=False)  # fmt: skip
