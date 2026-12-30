"""The risk score: how likely is a released answer to be wrong? Free, no AI is called.

Usage: python risk_score.py fit     compare the candidates and save the chosen score
       python risk_score.py test    use it on the saved final answers (rules: RISK_RULES.md)

The score is a logistic regression: it adds up a few warning signs and turns the sum into a
probability. It is fitted on practice, check and confirm answers only.
"""

import json
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold

from build_database import HERE, ROOT, read_jsonl
from signals import signals

RESULTS = HERE / "results"
MODEL_FILE = HERE / "risk_model.json"
ALPHA = 3.0  # how strongly the score is held back from trusting small samples
REVIEW_SHARE = 0.20  # main cutoff: about the riskiest fifth of development answers
FIT_SETS = {
    "agent": [("practice", "agent2"), ("check", "agent2"), ("confirm", "agent3")],
    "two_way": [("practice", "two_way"), ("check", "two_way"), ("confirm", "two_way")],
}
TEST_VERSION = {"agent": "agent3", "two_way": "two_way"}
MORE = ["yesno", "many_cited", "years_named", "cites_first", "searched_again"]
CANDIDATES = {
    "agent": [
        ["differ"],
        ["differ", "silent"],
        ["differ", "silent", "not_percent"],
        ["differ", "silent", "not_percent", "unusual_figures"],
        ["differ", "silent", "not_percent", "unusual_figures", "searched_again", "year_missing"],
        ["differ", "silent", "not_percent", "unusual_figures", "year_missing", *MORE],
    ],
    "two_way": [
        ["differ"],
        ["differ", "silent"],
        ["differ", "year_missing"],
        ["differ", "silent", "not_percent", "year_missing"],
        ["differ", "silent", "not_percent", "year_missing", "many_cited"],
        ["differ", "silent", "not_percent", "year_missing", *MORE[:-1]],
    ],
}
CHOSEN = {"agent": 3, "two_way": 3}  # position in CANDIDATES


def fitting_answers(name: str) -> pd.DataFrame:
    parts = []
    for which, version in FIT_SETS[name]:
        t = signals(which, version)
        if (which, version) == ("check", "agent2"):  # drop what the second checker objected to
            looked = read_jsonl(ROOT / "results/answers/check_stronger_checker.jsonl")
            t = t[~t.id.isin({r["id"] for r in looked if r["objects"]})]
        parts.append(t)
    return pd.concat(parts, ignore_index=True)


def new_model() -> LogisticRegression:
    return LogisticRegression(alpha=ALPHA, max_iter=1000)


def out_of_fold(t: pd.DataFrame, signs: list[str], seed: int) -> np.ndarray:
    """Score every answer with a model that never saw it, or any question on the same page."""
    p = np.zeros(len(t))
    folds = StratifiedGroupKFold(5, shuffle=True, random_state=seed)
    for train, held in folds.split(t, t.wrong, t.answer_page):
        m = new_model().fit(t.loc[train, signs], t.wrong[train])
        p[held] = m.predict_proba(t.loc[held, signs])[:, 1]
    return p


def caught(wrong: np.ndarray, score: np.ndarray, share: float, seed: int = 0) -> float:
    """Share of wrong answers among the riskiest `share` of answers. Ties are broken by chance."""
    order = np.lexsort((np.random.default_rng(seed).random(len(score)), -score))
    return wrong[order[: round(len(wrong) * share)]].sum() / wrong.sum()


def score(t: pd.DataFrame, model: dict) -> np.ndarray:
    total = model["start"] + sum(w * t[s] for s, w in model["weights"].items())
    return (1 / (1 + np.exp(-total))).to_numpy(dtype=float)


def fit() -> None:
    RESULTS.mkdir(exist_ok=True)
    rows, models = [], {}
    for name, candidates in CANDIDATES.items():
        t = fitting_answers(name)
        wrong = t.wrong.to_numpy()
        for n, signs in enumerate(candidates):
            runs = [out_of_fold(t, signs, seed) for seed in range(20)]
            row = {"score": name, "signs": " + ".join(signs), "chosen": n == CHOSEN[name],
                   "answers": len(t), "wrong": wrong.sum(),
                   "ranking quality (0.5 = chance)": np.mean([roc_auc_score(wrong, p) for p in runs])}
            for share in (0.1, 0.2, 0.3):
                row[f"caught, checking {share:.0%}"] = np.mean(
                    [caught(wrong, p, share, s) for s, p in enumerate(runs)])
            rows.append(row)
        signs = candidates[CHOSEN[name]]
        m = new_model().fit(t[signs], wrong)
        model = {"start": float(m.intercept_[0]),
                 "weights": dict(zip(signs, map(float, m.coef_[0])))}
        p = np.sort(score(t, model))[::-1]
        options = np.unique(p)
        shares = np.array([(p >= o - 1e-12).mean() for o in options])
        model["cutoff"] = float(options[np.abs(shares - REVIEW_SHARE).argmin()]) - 1e-9
        model["fitted_on"] = {"answers": len(t), "wrong": int(wrong.sum())}
        models[name] = model
        flagged = score(t, model) >= model["cutoff"]
        print(name, model, "development review share", flagged.mean().round(3),
              "caught (same data, flattering)", wrong[flagged].sum() / wrong.sum())
    pd.DataFrame(rows).round(3).to_csv(RESULTS / "risk_candidates.csv", index=False)
    print(pd.DataFrame(rows).round(2).to_string())
    MODEL_FILE.write_text(json.dumps(models, indent=2) + "\n")


def ranges(t: pd.DataFrame, columns: dict, measures: dict, repeats=5000, seed=1) -> dict:
    """95% range of each measure, redrawing whole pages with all their questions."""
    table = pd.DataFrame({k: np.asarray(v, dtype=float) for k, v in columns.items()})
    groups = table.groupby(t.answer_page.to_numpy()).sum()
    rng, n = np.random.default_rng(seed), len(groups)
    values = groups.to_numpy()
    draws = np.array([values[rng.integers(0, n, n)].sum(axis=0) for _ in range(repeats)])
    drawn = pd.DataFrame(draws, columns=groups.columns)
    return {k: tuple(np.nanpercentile(f(drawn), [2.5, 97.5])) for k, f in measures.items()}


def test() -> None:
    models = json.loads(MODEL_FILE.read_text())
    rows, details, bands = [], [], []
    for name, model in models.items():
        t = signals("final", TEST_VERSION[name])
        t["risk"] = score(t, model)
        for rule, flag in {"risk score": t.risk >= model["cutoff"],
                           "simple rule: another version differs": t.differ > 0}.items():
            c = {"one": np.ones(len(t)), "sent": flag, "wrong": t.wrong, "hit": flag & (t.wrong == 1)}
            m = {
                "sent to a person": lambda x: x.sent / x.one * 100,
                "wrong answers caught": lambda x: x.hit / x.wrong * 100,
                "caught, above chance": lambda x: (x.hit / x.wrong - x.sent / x.one) * 100,
                "wrong, of answers released unchecked":
                    lambda x: (x.wrong - x.hit) / (x.one - x.sent) * 100,
            }  # fmt: skip
            low_high = ranges(t, c, m)
            total = pd.DataFrame({k: [np.sum(v)] for k, v in c.items()})
            row = {"version": TEST_VERSION[name], "rule": rule, "answers": len(t),
                   "wrong": int(t.wrong.sum()), "sent": int(flag.sum()), "caught": int(c["hit"].sum())}
            for k, f in m.items():
                row[k] = f"{f(total).iloc[0]:.1f}% ({low_high[k][0]:.1f} to {low_high[k][1]:.1f})"
            row["ranking quality (0.5 = chance)"] = round(
                roc_auc_score(t.wrong, t.risk if rule == "risk score" else flag), 3)
            same_size = [caught(t.wrong.to_numpy(), t.risk.to_numpy(), flag.mean(), s)
                         for s in range(200)]
            row["risk score, checking the same number"] = f"{np.mean(same_size) * 100:.1f}%"
            rows.append(row)
        band = pd.qcut(t.risk.rank(method="first"), 5, labels=False) + 1
        for b, g in t.groupby(band):
            bands.append({"version": TEST_VERSION[name], "fifth, from least risky": b,
                          "answers": len(g), "expected wrong": round(g.risk.sum(), 1),
                          "actually wrong": int(g.wrong.sum())})
        signs = list(model["weights"])
        details.append(t[["version", "id", "result", "wrong", "risk", *signs]])
    pd.DataFrame(rows).to_csv(RESULTS / "risk_final.csv", index=False)
    pd.DataFrame(bands).to_csv(RESULTS / "risk_final_bands.csv", index=False)
    pd.concat(details).to_csv(RESULTS / "risk_final_answers.csv", index=False)
    print(pd.DataFrame(rows).T.to_string(), "\n", pd.DataFrame(bands).to_string())


if __name__ == "__main__":
    {"fit": fit, "test": test}[sys.argv[1]]()
