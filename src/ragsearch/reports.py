"""Full annual reports for the company memos: who they are, their pages, and the fixed questions."""

import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

FOLDER = Path("reports")


@dataclass(frozen=True)
class Company:
    name: str
    year: int  # the report's own fiscal year
    year_end: str
    currency: str
    form: str
    filed: str
    link: str  # the original at the SEC


_SEC = "https://www.sec.gov/Archives/edgar/data/"
COMPANIES = {
    c.name: c
    for c in (
        Company("Accenture", 2025, "31 August 2025", "US dollars", "10-K", "2025-10-10",
                _SEC + "1467373/000146737325000217/acn-20250831.htm"),
        Company("Cognizant", 2025, "31 December 2025", "US dollars", "10-K", "2026-02-12",
                _SEC + "1058290/000105829026000008/ctsh-20251231.htm"),
        Company("DXC", 2026, "31 March 2026", "US dollars", "10-K", "2026-05-08",
                _SEC + "1688568/000168856826000022/dxc-20260331.htm"),
        Company("Infosys", 2026, "31 March 2026", "US dollars", "20-F", "2026-06-15",
                _SEC + "1067491/000119312526270520/infy-20260331.htm"),
        Company("Wipro", 2026, "31 March 2026", "Indian rupees", "20-F", "2026-06-02",
                _SEC + "1123799/000119312526253514/wit-20260331.htm"),
    )
}  # fmt: skip

# The same 15 questions for every company: id, area, kind of number, wording.
QUESTIONS = [
    ("growth_now", "growth", "percent",
     "By what percentage did {co}'s total revenue change from fiscal {p} to fiscal {y}?"),
    ("growth_before", "growth", "percent",
     "By what percentage did {co}'s total revenue change from fiscal {pp} to fiscal {p}?"),
    ("revenue", "growth", "money",
     "What was {co}'s total revenue in fiscal {y}, in millions of {cur}?"),
    ("op_margin_now", "profitability", "percent",
     "What was {co}'s operating income as a percentage of total revenue in fiscal {y}?"),
    ("op_margin_before", "profitability", "percent",
     "What was {co}'s operating income as a percentage of total revenue in fiscal {p}?"),
    ("net_margin", "profitability", "percent",
     "What was {co}'s net income as a percentage of total revenue in fiscal {y}?"),
    ("cash_margin", "profitability", "percent",
     ("What was {co}'s net cash from operating activities as a percentage of total revenue in "
     "fiscal {y}?")),
    ("debt", "debt", "money",
     ("What was {co}'s total debt at the end of fiscal {y}, short-term plus long-term borrowings "
     "without lease liabilities, in millions of {cur}?")),
    ("debt_to_equity", "debt", "times",
     ("What was {co}'s total debt (short-term plus long-term borrowings, without lease "
     "liabilities) divided by its total equity at the end of fiscal {y}?")),
    ("interest_cover", "debt", "times",
     ("What was {co}'s operating income divided by its interest expense (finance cost) in fiscal "
     "{y}?")),
    ("current_ratio", "risk", "times",
     ("What were {co}'s total current assets divided by its total current liabilities at the end "
     "of fiscal {y}?")),
    ("america_share", "risk", "percent",
     ("What percentage of {co}'s total revenue in fiscal {y} came from North America (or the "
     "Americas or the United States, whichever the report gives)?")),
    ("top_ten", "risk", "percent",
     "What percentage of {co}'s total revenue in fiscal {y} came from its ten largest clients?"),
    ("attrition", "risk", "percent",
     "What was {co}'s voluntary employee attrition rate in fiscal {y}?"),
    ("goodwill_share", "risk", "percent",
     "What was {co}'s goodwill as a percentage of total assets at the end of fiscal {y}?"),
]  # fmt: skip
AREA = {q[0]: q[1] for q in QUESTIONS}
KIND = {q[0]: q[2] for q in QUESTIONS}


def questions_for(c: Company) -> dict[str, str]:
    words = {"co": c.name, "y": c.year, "p": c.year - 1, "pp": c.year - 2, "cur": c.currency}
    return {q[0]: q[3].format(**words) for q in QUESTIONS}


_ITEM = re.compile(r"^item (\d+[a-k]?)\b\.? *(.*)$", re.IGNORECASE)
_PRINTED = (
    re.compile(r"\| (?:Cognizant|ACCENTURE \d{4} FORM 10-K) \| (F-\d+|\d+) \|"),
    re.compile(r"\n-?(\d{1,3})-?\s*$"),
)


def load_report(name: str) -> pd.DataFrame:
    """One row per page. The text marks each page break with a line of three dashes."""
    c = COMPANIES[name]
    rows, item = [], "front matter"
    for n, text in enumerate(re.split(r"\n---\n", (FOLDER / f"{name}.txt").read_text()), 1):
        for line in text.splitlines():
            if m := _ITEM.match(line.strip()):
                item = f"Item {m[1].upper()}"
        printed = next((m[1] for p in _PRINTED if (m := p.search(text))), "")
        if len(text.split()) < 15:
            continue
        rows.append({"context_id": f"{name}-{n}", "context": text.strip(), "table": "",
                     "company_name": name, "report_year": c.year, "number": n, "item": item,
                     "printed": printed})  # fmt: skip
    return pd.DataFrame(rows)


def place(row) -> str:
    """Where a reader finds a page: the page number printed on it if there is one."""
    page = f"printed page {row.printed}" if row.printed else f"page {row.number} of the text"
    return f"{row['item']}, {page}"
