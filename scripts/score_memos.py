"""Score the memo answers against the key, and trace every figure in the finished memos again.

Usage: python scripts/score_memos.py     Writes results/memos/scores.csv and summary.csv.
"""

import json
import re
from pathlib import Path

import pandas as pd

from ragsearch import memo as m
from ragsearch.passages import label_for
from ragsearch.reports import COMPANIES, KIND, load_report


def mark(value, kind: str, key: str, note: str) -> str:
    if value is None:
        if key == "not in report" or "handing over is also right" in note:
            return "right to hand over"
        return "handed over, answer was there"
    if key == "not in report":
        return "wrong"
    close = (lambda k: abs(value - k) <= 0.1) if kind == "percent" else (
        lambda k: abs(value - k) <= 0.005 * abs(k))  # fmt: skip
    return "right" if any(close(float(k)) for k in key.split(";")) else "wrong"


def figures_in_memo(run: dict) -> list[str]:
    """Every place a figure stands: once per row of the table, and each use in the text."""
    table = [k for k, f in run["facts"].items() if f["value"] is not None]
    words = m.Memo(**run["writing"][-1]["words"])
    return table + [k for text in m.parts(words) for k in re.findall(r"\{(\w+)\}", text)]


def main():
    key = pd.read_csv("questions/memo_key.csv", dtype=str).fillna("")
    rows, totals = [], []
    for name in COMPANIES:
        run = json.loads(Path(f"results/memos/{name}.json").read_text())
        texts = {p.context_id: f"{label_for(p.company_name, p.report_year)}\n{p.context}"
                 for p in load_report(name).itertuples()}  # fmt: skip
        failed = {}
        for k in key[key.company == name].itertuples():
            f = run["facts"][k.question]
            failed[k.question] = m.trace(f, texts.get) if f["value"] is not None else "no figure"
            rows.append({"company": name, "question": k.question, "shown": f["shown"],
                         "value": f["value"], "key": k.answers,
                         "mark": mark(f["value"], KIND[k.question], k.answers, k.note),
                         "trace_problem": failed[k.question], "why_handed_over": f["why"],
                         "searches": run["answers"][k.question]["searches"]})  # fmt: skip
        used = figures_in_memo(run)
        totals.append({"company": name, "advice": run["advice"],
                       "figures_in_memo": len(used), "traced": sum(not failed[k] for k in used),
                       "distinct_figures": len(set(used)),
                       "distinct_traced": sum(not failed[k] for k in set(used)),
                       "risks_kept": len(run["risks"]), "risks_dropped": len(run["risks_dropped"]),
                       "writing_tries": len(run["writing"]),
                       "writing_accepted": not run["writing"][-1]["problem"],
                       **{f"seconds_{k}": round(v, 1) for k, v in run["seconds"].items()},
                       "usd": round(sum(run["usd"].values()), 4)})  # fmt: skip
    scores, summary = pd.DataFrame(rows), pd.DataFrame(totals)
    scores.to_csv("results/memos/scores.csv", index=False)
    summary.to_csv("results/memos/summary.csv", index=False)
    print(pd.crosstab(scores.company, scores.mark, margins=True).to_string())
    print(summary.T.to_string())


if __name__ == "__main__":
    main()
