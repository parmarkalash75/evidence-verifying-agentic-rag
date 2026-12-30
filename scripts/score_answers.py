"""Score the saved answers with the frozen checker. Free: no AI model is called.

Usage: python scripts/score_answers.py
Writes results/practice_answers.csv (every version) and results/practice_verdicts.csv.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ragsearch.answers import Reference, check
from ragsearch.evaluate import interval

NAMES = {
    "basic": "Basic RAG",
    "labels": "Plus labels",
    "two_way": "Plus two-way search",
    "rerank": "Plus reranking",
    "right_page": "Right page given",
}


def rate(hits: pd.Series) -> str:
    low, high = interval(hits.to_numpy(dtype=float))
    return f"{hits.mean() * 100:.1f}% ({low:.1f} to {high:.1f}), {int(hits.sum())}/{len(hits)}"


def verdicts(version: str, questions: pd.DataFrame) -> pd.DataFrame | None:
    file = Path(f"results/answers/practice_{version}.jsonl")
    if not file.exists():
        return None
    replies = pd.DataFrame(map(json.loads, file.read_text().splitlines()))
    assert replies.id.is_unique
    expected = questions if version != "right_page" else questions[questions.answerable]
    if missing := len(expected) - len(replies):
        raise SystemExit(f"{version}: {missing} questions have no saved answer yet.")
    t = expected.merge(replies, on="id", validate="one_to_one")
    checks = [
        check(r.answer, Reference(r.kind, r.value, r.scale, r.either_sign)) for r in t.itertuples()
    ]
    t["version"] = version
    t["result"], t["reason"] = [c.result for c in checks], [c.reason for c in checks]
    t["right_page_found"] = [a in p for a, p in zip(t.answer_page, t.pages)]
    t["right_page_cited"] = [a in c for a, c in zip(t.answer_page, t.cited)]
    t["wrong"] = t.result.isin(["wrong", "unreadable"])
    return t


def main():
    questions = pd.read_csv("questions/practice.csv")
    tables = {v: t for v in NAMES if (t := verdicts(v, questions)) is not None}
    rows = []
    for v, t in tables.items():
        can, cannot = t[t.answerable], t[~t.answerable]
        given = can[can.result != "refused"]
        row = {"version": NAMES[v], "questions": len(t), "wrong answers": rate(t.wrong)}
        row["coverage"] = rate(can.result != "refused")
        row["right answers"] = rate(can.result == "right")
        row["wrong, of answers given"] = rate(t[t.result != "refused"].wrong)
        row["wrong, answerable"] = rate(can.wrong)
        if len(cannot):
            row["correct refusals"] = rate(cannot.result == "refused")
            row["right number without its page"] = int((cannot.result == "right").sum())
        row["unreadable"] = int((t.result == "unreadable").sum())
        row["right page found"] = rate(can.right_page_found)
        row["source accuracy"] = rate(given.right_page_cited)
        row["usd per question"] = round(t.usd.mean(), 6)
        row["seconds per question (median)"] = round(t.seconds.median(), 1)
        for other in ("basic", "labels"):
            if v not in (other, "right_page") and other in tables:
                a = t.set_index("id").wrong.astype(float)
                b = tables[other].set_index("id").wrong.astype(float).loc[a.index]
                low, high = interval((a - b).to_numpy())
                row[f"wrong answers against {other}"] = (
                    f"{(a - b).mean() * 100:+.1f} points ({low:+.1f} to {high:+.1f}), "
                    f"{(a.sum() / b.sum() - 1) * 100:+.0f}% relative"
                )
        rows.append(row)
    result = pd.DataFrame(rows)
    Path("results").mkdir(exist_ok=True)
    result.to_csv("results/practice_answers.csv", index=False)
    everything = pd.concat(tables.values())
    keep = ["version", "id", "answerable", "result", "reason", "answer", "kind", "value", "scale",
            "right_page_found", "right_page_cited", "working"]  # fmt: skip
    everything[keep].to_csv("results/practice_verdicts.csv", index=False)
    print(result.set_index("version").T.to_string())
    for v, t in tables.items():
        why = t[t.wrong].assign(
            page=np.where(~t[t.wrong].answerable, "page taken out",
                          np.where(t[t.wrong].right_page_found, "right page seen", "page missed"))
        )  # fmt: skip
        print(f"\n{NAMES[v]}: wrong answers by cause\n", pd.crosstab(why.page, why.reason))


if __name__ == "__main__":
    main()
