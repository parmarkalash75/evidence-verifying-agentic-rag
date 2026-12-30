"""Score every version on the final set, once. Free: no AI is called.

Usage: python scripts/score_final.py [SET]      Rules: questions/FINAL_TEST_RULES.md.
Every range redraws whole answer pages. Writes results/<set>_test.csv and _verdicts.csv.
"""

import sys

import pandas as pd
from score_agent import is_wrong, load

from ragsearch.answers import Reference, check
from ragsearch.data import load_set
from ragsearch.evaluate import page_interval, page_relative_change

SIMPLE = ["basic", "labels", "two_way", "rerank"]
AGENT = "agent3"


def rate(hits: pd.Series, t: pd.DataFrame) -> str:
    low, high = page_interval(hits.to_numpy(dtype=float), t.loc[hits.index, "answer_page"])
    return f"{hits.mean() * 100:.1f}% ({low:.1f} to {high:.1f}), {int(hits.sum())}/{len(hits)}"


def luna_alone(r) -> str:
    """What would have been released without the second checker."""
    passed = [x for x in r.tries if x["step"] == "evidence" and not x["problem"]]
    ref = Reference(r.kind, r.value, r.scale, r.either_sign)
    return check(passed[0]["answer"], ref).result if passed else "refused"


def main(which: str) -> None:
    questions = load_set(which)
    simple = SIMPLE if which == "final" else SIMPLE[:3]
    tables = {v: load(which, v, questions) for v in [*simple, AGENT]}
    missing = [v for v, t in tables.items() if t is None]
    if missing:
        raise SystemExit(f"Not scored: {missing} not complete.")
    rows = []
    for v, t in tables.items():
        can, cannot = t[t.answerable], t[~t.answerable]
        given, given_can = t[t.result != "refused"], can[can.result != "refused"]
        row = {
            "version": v,
            "wrong answers": rate(t.wrong, t),
            "coverage": rate(can.result != "refused", t),
            "right answers": rate(can.result == "right", t),
            "wrong, of answers given": rate(given.wrong, t),
            "correct refusals": rate(cannot.result == "refused", t),
            "wrong, answerable / page taken out": f"{can.wrong.sum()} / {cannot.wrong.sum()}",
            "right without its page": int((cannot.result == "right").sum()),
            "source accuracy": rate(given_can.right_page_cited, t),
            "usd per question": round(t.usd.mean(), 5),
            "seconds, median": round(t.seconds.median(), 1),
        }
        if v == AGENT:
            bad, good = t[t["first"].map(is_wrong)], t[t["first"] == "right"]
            row["wrong first drafts caught"] = rate(~bad.wrong, t)
            row["right first drafts lost"] = rate(good.result != "right", t)
            row["searches per question"] = round(t.searches.mean(), 2)
            t["luna_alone"] = [luna_alone(r) for r in t.itertuples()]
            row["Luna alone: wrong answers"] = rate(t.luna_alone.map(is_wrong), t)
            row["Luna alone: coverage"] = rate(t[t.answerable].luna_alone != "refused", t)
            new = t.set_index("id").wrong
            pages = t.answer_page
            for other in simple:
                old = tables[other].set_index("id").wrong.loc[new.index]
                gap = new.astype(float).to_numpy() - old.astype(float).to_numpy()
                low, high = page_interval(gap, pages)
                change, least, most = page_relative_change(new, old, pages)
                row[f"change against {other}"] = (
                    f"{gap.mean() * 100:+.1f} points ({low:+.1f} to {high:+.1f}); "
                    f"{change:+.0f}% ({least:+.0f}% to {most:+.0f}%)"
                )
        rows.append(row)
    table = pd.DataFrame(rows)
    table.to_csv(f"results/{which}_test.csv", index=False)
    keep = ["version", "id", "answerable", "result", "answer", "kind", "value", "scale",
            "right_page_cited", "handed_over_because", "luna_alone"]  # fmt: skip
    every = pd.concat(tables.values())
    every[[k for k in keep if k in every]].to_csv(f"results/{which}_test_verdicts.csv", index=False)
    print(table.set_index("version").T.to_string())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "final")
