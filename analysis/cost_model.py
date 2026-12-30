"""What does each way of using the AI cost, once errors and people's time are counted? Free.

Usage: python cost_model.py          (after risk_score.py test; rules: RISK_RULES.md)

MEASURED: right, wrong and refused answers, AI cost per question, risk scores.
ASSUMED: everything in Assumptions. Nobody measured what an error or a person's time costs.
"""

import json
import sys
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from build_database import SETS
from risk_score import MODEL_FILE, RESULTS, TEST_VERSION, ranges, score
from signals import OTHERS, signals, table


@dataclass(frozen=True)
class Assumptions:
    error_cost: float = 100.0  # dollars lost when a wrong answer is used
    hourly_cost: float = 50.0  # dollars per hour of an analyst's time
    check_minutes: float = 3.0  # to check one AI answer against the page it cites
    find_minutes: float = 12.0  # to find an answer from scratch
    check_catches: float = 0.90  # share of wrong answers a person notices when checking
    person_wrong: float = 0.02  # share of a person's own answers that are wrong

    @property
    def check(self) -> float:
        return self.hourly_cost * self.check_minutes / 60

    @property
    def find(self) -> float:
        """A person answering from scratch, with the cost of their own mistakes."""
        return self.hourly_cost * self.find_minutes / 60 + self.person_wrong * self.error_cost


def break_even(a: Assumptions) -> float:
    """Check an answer when its risk is above this. Above 1 means checking never pays."""
    saved = a.check_catches * (a.error_cost - a.find)  # what a catch saves: the error, less redoing
    return a.check / saved if saved > 0 else np.inf


def costs(t: pd.DataFrame, checked: np.ndarray, a: Assumptions) -> pd.DataFrame:
    """Dollars per question, split by reason. `t` has released, wrong and usd for each question."""
    released, wrong = t.released.to_numpy(bool), t.wrong.to_numpy(bool)
    checked = np.asarray(checked, bool) & released
    seen = checked & wrong
    return pd.DataFrame({
        "AI": t.usd.to_numpy(),
        "checking": checked * a.check,
        "finding by hand": (~released + 0.0) * a.find + seen * a.check_catches * a.find,
        "errors released": (wrong & ~checked) * a.error_cost
                           + seen * (1 - a.check_catches) * a.error_cost,
    })  # fmt: skip


def with_risk(set_name: str, name: str, version: str) -> pd.DataFrame:
    """Every question of a version, with its risk and the cost of the extra answers it needs."""
    t = table(set_name, version)
    s = signals(set_name, version)
    s["risk"] = score(s, json.loads(MODEL_FILE.read_text())[name])
    t = t.merge(s[["id", "risk"]], on="id", how="left")
    extra = sum(table(set_name, o).set_index("id").usd for o in OTHERS if o != version)
    t["usd_with_risk"] = t.usd + t.id.map(extra)
    return t


def policies(set_name: str) -> dict:
    """name -> (questions, how to decide what is checked)"""
    out = {}
    for v in SETS[set_name]:
        t = table(set_name, v)
        out[f"{v}: check nothing"] = (t, lambda t, a: np.zeros(len(t), bool))
        out[f"{v}: check every answer"] = (t, lambda t, a: np.ones(len(t), bool))
    for name, version in TEST_VERSION.items():
        t = with_risk(set_name, name, version)
        out[f"{version}: check risky answers"] = (
            t.assign(usd=t.usd_with_risk), lambda t, a: (t.risk >= break_even(a)).to_numpy())
    return out


def compare(plans: dict, a: Assumptions) -> pd.DataFrame:
    rows = [{"policy": "no AI: a person answers all", "total": a.find, "AI": 0.0, "checking": 0.0,
             "finding by hand": a.find, "errors released": 0.0, "answers checked": 0.0}]
    for name, (t, rule) in plans.items():
        checked = rule(t, a) & t.released.to_numpy(bool)
        c = costs(t, checked, a).mean()
        rows.append({"policy": name, "total": c.sum(), **c,
                     "answers checked": checked.sum() / t.released.sum()})
    return pd.DataFrame(rows).sort_values("total", ignore_index=True)


ERROR_COSTS = (25, 50, 100, 250, 500, 1000)
CHECK_MINUTES = (1.5, 3, 6)


def main(set_name: str) -> None:
    plans, base = policies(set_name), Assumptions()
    compare(plans, base).round(4).to_csv(RESULTS / f"cost_{set_name}_base.csv", index=False)
    print(compare(plans, base).round(3).to_string())
    rows = []
    others = [("a person catches 70%", replace(base, check_catches=0.7)),
              ("a person catches all", replace(base, check_catches=1.0)),
              ("a person is wrong 5% of the time", replace(base, person_wrong=0.05)),
              ("finding by hand takes 6 minutes", replace(base, find_minutes=6)),
              ("finding by hand takes 30 minutes", replace(base, find_minutes=30))]  # fmt: skip
    grid = [("main grid", replace(base, error_cost=e, check_minutes=m))
            for m in CHECK_MINUTES for e in ERROR_COSTS]  # fmt: skip
    for label, a in grid + others:
        r = compare(plans, a).set_index("policy")
        row = {"scenario": label, "error cost": a.error_cost, "check minutes": a.check_minutes,
               "break-even risk": break_even(a), "cheapest": r.index[0], "its cost": r.total.iloc[0]}
        for v in TEST_VERSION.values():
            row[f"{v}: share checked"] = r["answers checked"][f"{v}: check risky answers"]
            for k in ("nothing", "risky answers", "every answer"):
                row[f"{v}: check {k}"] = r.total[f"{v}: check {k}"]
            row[f"{v}: risk score against checking every answer"] = (
                row[f"{v}: check risky answers"] / row[f"{v}: check every answer"] - 1)
        row["no AI"] = r.total["no AI: a person answers all"]
        rows.append(row)
    scenarios = pd.DataFrame(rows).round(4)
    scenarios.to_csv(RESULTS / f"cost_{set_name}_scenarios.csv", index=False)
    print(scenarios.T.to_string())
    lines = []
    for v in TEST_VERSION.values():
        risky, rule = plans[f"{v}: check risky answers"]
        new = costs(risky, rule(risky, base), base).sum(axis=1)
        for other in ("nothing", "every answer"):
            t, rule2 = plans[f"{v}: check {other}"]
            old = costs(t, rule2(t, base), base).sum(axis=1)
            m = {"x": lambda x: (x.new / x.old - 1) * 100}
            low, high = ranges(risky, {"new": new, "old": old}, m)["x"]
            lines.append({"version": v, "risk score against": f"check {other}",
                          "change in cost": f"{(new.sum() / old.sum() - 1) * 100:+.1f}% "
                                            f"({low:+.1f} to {high:+.1f})"})
    pd.DataFrame(lines).to_csv(RESULTS / f"cost_{set_name}_savings.csv", index=False)
    print(pd.DataFrame(lines).to_string())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "final")
