"""Compare the self-checking versions with the simpler ones on one set. Free: no AI is called.

Usage: python scripts/score_agent.py SET      Rules: questions/SELF_CHECK_RULES.md.
Writes results/<set>_self_check.csv and results/<set>_self_check_verdicts.csv.
"""

import json
import sys
from pathlib import Path

import pandas as pd

from ragsearch.answers import Reference, check
from ragsearch.data import load_set
from ragsearch.evaluate import interval

SIMPLE = ["basic", "labels", "two_way"]


def rate(hits: pd.Series) -> str:
    low, high = interval(hits.to_numpy(dtype=float))
    return f"{hits.mean() * 100:.1f}% ({low:.1f} to {high:.1f}), {int(hits.sum())}/{len(hits)}"


def is_wrong(result: str) -> bool:
    return result in ("wrong", "unreadable")


def load(which: str, version: str, questions: pd.DataFrame) -> pd.DataFrame | None:
    file = Path(f"results/answers/{which}_{version}.jsonl")
    replies = pd.DataFrame(map(json.loads, file.read_text().splitlines()))
    if set(replies.id) != set(questions.id):
        print(f"{version}: {len(replies)} of {len(questions)} questions answered, left out")
        return None
    t = questions.merge(replies, on="id", validate="one_to_one")

    def verdict(r, answer):
        return check(answer, Reference(r.kind, r.value, r.scale, r.either_sign)).result

    t["result"] = [verdict(r, r.answer) for r in t.itertuples()]
    t["wrong"] = t.result.map(is_wrong)
    t["right_page_cited"] = [a in c for a, c in zip(t.answer_page, t.cited)]
    if "tries" in t:  # the first draft, before any check
        t["first"] = [verdict(r, r.tries[0]["answer"] or "I don't know") for r in t.itertuples()]
    return t.assign(version=version)


def main(which: str) -> None:
    questions = load_set(which)
    files = sorted(Path("results/answers").glob(f"{which}_agent*.jsonl"))
    versions = SIMPLE + [f.stem.removeprefix(f"{which}_") for f in files]
    tables = {v: t for v in versions if (t := load(which, v, questions)) is not None}
    rows = []
    for v, t in tables.items():
        can, cannot = t[t.answerable], t[~t.answerable]
        given = can[can.result != "refused"]
        row = {"version": v, "wrong answers": rate(t.wrong)}
        row["coverage"] = rate(can.result != "refused")
        row["right answers"] = rate(can.result == "right")
        row["wrong, of answers given"] = rate(t[t.result != "refused"].wrong)
        row["correct refusals"] = rate(cannot.result == "refused")
        row["wrong, answerable / page taken out"] = f"{can.wrong.sum()} / {cannot.wrong.sum()}"
        row["right without its page"] = int((cannot.result == "right").sum())
        row["source accuracy"] = rate(given.right_page_cited)
        if "first" in t:
            bad, good = t[t["first"].map(is_wrong)], t[t["first"] == "right"]
            row["wrong first drafts caught"] = rate(~bad.wrong)
            row["right first drafts lost"] = rate(good.result != "right")
            row["searches per question"] = round(t.searches.mean(), 2)
        row["usd per question"] = round(t.usd.mean(), 5)
        row["seconds, median"] = round(t.seconds.median(), 1)
        for other in SIMPLE:
            if v.startswith("agent") and other in tables:
                a = t.set_index("id").wrong.astype(float)
                b = tables[other].set_index("id").wrong.astype(float).loc[a.index]
                low, high = interval((a - b).to_numpy())
                row[f"change against {other}"] = (
                    f"{(a - b).mean() * 100:+.1f} points ({low:+.1f} to {high:+.1f}), "
                    f"{(a.sum() / b.sum() - 1) * 100:+.0f}%"
                )
        rows.append(row)
    table = pd.DataFrame(rows)
    table.to_csv(f"results/{which}_self_check.csv", index=False)
    keep = ["version", "id", "answerable", "result", "answer", "kind", "value", "scale",
            "right_page_cited", "handed_over_because"]  # fmt: skip
    pd.concat(tables.values())[lambda x: [k for k in keep if k in x]].to_csv(
        f"results/{which}_self_check_verdicts.csv", index=False
    )
    print(table.set_index("version").T.to_string())


if __name__ == "__main__":
    main(sys.argv[1])
