"""What each checker did on the confirmation set. Free: no AI is called. Counts only saved answers."""

import pandas as pd
from score_agent import is_wrong, load

from ragsearch.answers import Reference, check
from ragsearch.data import load_set

t = load("confirm", "agent3", load_set("confirm"))


def judge(r, answer):
    return check(answer, Reference(r.kind, r.value, r.scale, r.either_sign)).result


rows = []
for r in t.itertuples():
    passed = [x for x in r.tries if x["step"] == "evidence" and not x["problem"]]
    luna = judge(r, passed[0]["answer"]) if passed else "refused"  # what Luna alone would release
    objected = any(x["step"] == "again" and x["problem"] for x in r.tries)
    rows.append((r.id, r.answerable, luna, objected, r.result))
d = pd.DataFrame(rows, columns=["id", "answerable", "luna_alone", "sol_objected", "final"])
print(pd.crosstab([d.luna_alone, d.sol_objected], d.final))
can = d[d.answerable]
print("Luna alone: wrong", d.luna_alone.map(is_wrong).sum(),
      f"coverage {(can.luna_alone != 'refused').mean():.1%}")  # fmt: skip
d.to_csv("results/confirm_details.csv", index=False)
