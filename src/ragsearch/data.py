"""Load report pages and practice questions from T2-RAGBench (FinQA part, CC BY 4.0).

The test split's pages are searchable, but its questions and answers are dropped the
moment the file is read, so nothing later in the program can see them.
"""

from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from huggingface_hub import hf_hub_download

REPO = "G4KMU/t2-ragbench"
REVISION = "adf7fe1541ac37351ce1142544d8e3b43010ed92"
PAGE_COLUMNS = ["context_id", "context", "table", "company_name", "report_year"]
FINQA = "dreamerdeo/finqa"  # the original dataset the questions were rewritten from
FINQA_REVISION = "50a82979fa410ff5efc29e2c14d9aa43d3877666"
FINAL_PURPOSES = ("draw", "review")  # running a system goes through load_set("final")
ACCESS_LOG = Path("questions/final_access_log.csv")
APPROVAL = Path("questions/FINAL_TEST_APPROVED.md")  # written only after Kalash said yes
SECRET_COLUMNS = ["id", "question", "program_answer", "original_answer"]


def _read_all(split: str) -> pd.DataFrame:
    path = hf_hub_download(
        REPO, f"data/FinQA/{split}/metadata.jsonl", repo_type="dataset", revision=REVISION
    )
    return pd.read_json(path, lines=True)


def _read(split: str) -> pd.DataFrame:
    frame = _read_all(split)
    return frame.drop(columns=SECRET_COLUMNS) if split == "test" else frame


def load_pages() -> pd.DataFrame:
    """Every distinct page from all three splits: 2,789 of them."""
    everything = pd.concat([_read(s)[PAGE_COLUMNS] for s in ("train", "dev", "test")])
    return everything.drop_duplicates("context_id").reset_index(drop=True)


def load_questions(split: str = "dev") -> pd.DataFrame:
    """Questions with the id of the page that answers each. Test questions are refused."""
    if split not in ("train", "dev"):
        raise PermissionError(f"The {split!r} questions are locked until the final test.")
    return _read(split)[["id", "question", "context_id"]].reset_index(drop=True)


def load_set(which: str) -> pd.DataFrame:
    """A finished question set. The final set needs the approval file, and each use is logged."""
    if which == "final":
        if not APPROVAL.exists():
            raise PermissionError("The final test has not been approved.")
        _log("final test", "approved by Kalash on 2026-12-30")
        return pd.read_csv("questions/final.csv")
    if which in ("practice", "check", "confirm"):
        return pd.read_csv(f"questions/{which}.csv")
    if which != "tuning":
        raise PermissionError(f"{which!r} is not a set that systems may run on.")
    rows = pd.read_csv("questions/development.csv")
    return rows[rows.set == which].drop(columns="set").reset_index(drop=True)


def load_for_review(split: str) -> pd.DataFrame:
    """Everything a reviewer needs: both answers, the original question and the marked evidence."""
    if split not in ("train", "dev"):
        raise PermissionError("Use open_final_questions, which keeps a log.")
    return _with_evidence(split)


def open_final_questions(purpose: str, note: str) -> pd.DataFrame:
    """The only way in to the test questions. Every use is written to the access log first."""
    if purpose not in FINAL_PURPOSES:
        raise PermissionError(f"{purpose!r} is not allowed. No system may run on these yet.")
    _log(purpose, note)
    return _with_evidence("test")


def _log(purpose: str, note: str) -> None:
    ACCESS_LOG.parent.mkdir(exist_ok=True)
    if not ACCESS_LOG.exists():
        ACCESS_LOG.write_text("time_utc,purpose,note\n")
    with ACCESS_LOG.open("a") as log:
        log.write(f"{datetime.now(UTC):%Y-%m-%d %H:%M:%S},{purpose},{note.replace(',', ';')}\n")


def _with_evidence(split: str) -> pd.DataFrame:
    ours = _read_all(split)
    name = {"dev": "validation"}.get(split, split)
    path = hf_hub_download(
        FINQA, f"default/{name}/0000.parquet", repo_type="dataset", revision=FINQA_REVISION
    )
    source = pd.read_parquet(path)
    pages = "pdf/" + source.id.str.rsplit("-", n=1).str[0]
    if len(ours) != len(source) or not (pages.values == ours.file_name.values).all():
        raise ValueError("The two datasets no longer line up row by row.")
    return ours.assign(
        first_question=source.question.values,
        evidence=[" ".join(e) for e in source.gold_evidence],
    )
