"""Work out the published results again from the saved answers. Free: no AI is called.

Usage: uv run python scripts/reproduce.py [--memos]      Takes about a minute.

Everything runs in a temporary copy, so no file here changes. Each table made there is then
compared with the published one. It also checks that the files locked before the final test
are still the same. `--memos` adds the memo scores; run scripts/get_reports.py first.

This checks the scoring, not the AI. The final questions have been used, so asking the models
again would be a new experiment and not a repeat of this one.
"""

import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent.parent
SKIP = shutil.ignore_patterns(".git", ".venv", "cache", "__pycache__", ".pytest_cache", "*.db")
MAIN = [
    ("Search, side by side", ["scripts/compare.py"], []),
    ("Practice answers", ["scripts/score_answers.py"],
     ["results/practice_answers.csv", "results/practice_verdicts.csv"]),
    *[(f"Self-checking, {s} set", ["scripts/score_agent.py", s],
       [f"results/{s}_self_check.csv", f"results/{s}_self_check_verdicts.csv"])
      for s in ("tuning", "practice", "check", "confirm")],
    ("Second checker", ["scripts/confirm_details.py"], ["results/confirm_details.csv"]),
    ("FINAL TEST", ["scripts/score_final.py"],
     ["results/final_test.csv", "results/final_test_verdicts.csv"]),
]  # fmt: skip
MEMOS = [("Company memos", ["scripts/score_memos.py"],
          ["results/memos/scores.csv", "results/memos/summary.csv"])]  # fmt: skip
R = "analysis/results/"
ANALYSIS = [
    ("Decisions database", ["build_database.py", "--final"], []),
    ("SQL analysis", ["run_sql.py"], [R + "sql"]),
    ("Risk score, fitting", ["risk_score.py", "fit"], [R + "risk_candidates.csv"]),
    ("Risk score, final answers", ["risk_score.py", "test"],
     [R + "risk_final.csv", R + "risk_final_bands.csv", R + "risk_final_answers.csv"]),
    ("Cost model", ["cost_model.py"],
     [R + "cost_final_base.csv", R + "cost_final_scenarios.csv", R + "cost_final_savings.csv"]),
    ("Extra comparisons", ["extra_comparisons.py"], [R + "extra_comparisons.csv"]),
]  # fmt: skip


def locked_files() -> list[str]:
    """Files whose fingerprint no longer matches the list written before the final test."""
    rules = (ROOT / "questions/FINAL_TEST_RULES.md").read_text()
    listed = re.findall(r"^- `(\S+)` ([0-9a-f]{12})$", rules, flags=re.MULTILINE)
    if len(listed) != 10:
        raise SystemExit(f"Expected 10 locked files in FINAL_TEST_RULES.md, found {len(listed)}")
    return [name for name, mark in listed
            if not hashlib.sha256((ROOT / name).read_bytes()).hexdigest().startswith(mark)]  # fmt: skip


def difference(new: Path, old: Path) -> str:
    """Empty if the tables agree. Numbers may differ by one part in a million."""
    a, b = pd.read_csv(new), pd.read_csv(old)
    if list(a) != list(b) or len(a) != len(b):
        return "different shape"
    for c in a:
        numbers = all(pd.api.types.is_numeric_dtype(t[c]) for t in (a, b))
        same = (np.isclose(a[c].astype(float), b[c].astype(float), rtol=1e-6, atol=1e-9,
                           equal_nan=True) if numbers
                else a[c].fillna("").astype(str) == b[c].fillna("").astype(str))  # fmt: skip
        if not same.all():
            return f"column {c!r} differs in {int((~same).sum())} rows"
    return ""


def tables(copy: Path, outputs: list[str]) -> list[tuple[Path, Path]]:
    found = []
    for name in outputs:
        published = ROOT / name
        for old in sorted(published.glob("*.csv")) if published.is_dir() else [published]:
            found.append((copy / old.relative_to(ROOT), old))
    return found


def run(copy: Path, steps: list, folder: str, python: list[str]) -> list[str]:
    bad = []
    for title, command, outputs in steps:
        pairs = tables(copy, outputs)
        for new, _ in pairs:
            new.unlink()  # so a table that is not made again cannot pass
        done = subprocess.run([*python, *command], cwd=copy / folder,
                              capture_output=True, text=True, check=False)  # fmt: skip
        if done.returncode:
            print(f"FAILED  {title}\n{done.stderr[-1500:]}")
            bad.append(title)
            continue
        wrong = [f"{old.name}: {'not made' if not new.exists() else d}" for new, old in pairs
                 if not new.exists() or (d := difference(new, old))]  # fmt: skip
        print(f"{'DIFFERENT' if wrong else 'same'}  {title}" + "".join(f"\n    {w}" for w in wrong))
        bad += [title] * bool(wrong)
    return bad


def main() -> None:
    changed = locked_files()
    print(f"{'CHANGED: ' + ', '.join(changed) if changed else 'same'}  10 files locked beforehand")
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "copy"
        shutil.copytree(ROOT, copy, ignore=SKIP)
        steps = MAIN + (MEMOS if "--memos" in sys.argv else [])
        bad = run(copy, steps, ".", [sys.executable])
        # The analysis has its own packages, so uv prepares them from its own lock file.
        bad += run(copy, ANALYSIS, "analysis", ["uv", "run", "--locked", "--quiet", "python"])
        t = pd.read_csv(copy / "results/final_test.csv").set_index("version")
    print("\nFinal test, 981 questions")
    print(t[["wrong answers", "coverage"]].to_string())
    print("\nSelf-checking against basic RAG:", t.loc["agent3", "change against basic"])
    if bad or changed:
        raise SystemExit(f"\nNot reproduced: {', '.join(bad + changed)}")
    print("\nEvery table was reproduced.")


if __name__ == "__main__":
    main()
