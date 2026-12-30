"""List pages that may still answer a question whose page was taken out, for a reviewer to read.

Usage: find_other_answer_pages.py practice|final
Looks at the same company's remaining pages for (1) the needed figures in rounded or rescaled form,
or (2) the answer itself. Finds candidates only; pages judged real go in <name>_other_answer_pages.csv.
"""

import sys

import pandas as pd
from build_question_set import Q
from draw_questions import candidates

from ragsearch.data import load_pages
from ragsearch.evidence import derive, figures


def digits(x: float) -> int:
    return len(f"{abs(x):.8g}".replace(".", "").strip("0"))


def match(want: float, there: list[float]) -> float | None:
    """The figure that equals `want`, or `want` rounded or in other units (3+ digits needed)."""
    want = abs(want)
    for x in there:
        if x == want:
            return x
    if digits(want) < 3:
        return None
    for x in there:
        for shift in (1e-6, 1e-3, 1, 1e3, 1e6):
            if digits(x) >= 3 and abs(x * shift - want) <= 0.0006 * want:
                return x
    return None


def main(name: str) -> None:
    rows = candidates(name, "review").set_index("id", drop=False)
    order = {i: n for n, i in enumerate(rows.id)}
    done = pd.read_csv(Q / f"{name}.csv")
    hidden = set(pd.read_csv(Q / f"{name}_hidden_pages.csv").page)
    given = (
        pd.read_csv(Q / f"{name}_needed_figures.csv", dtype={"figures": str})
        .set_index("order")
        .figures
    )
    pages = load_pages()
    years = pages.set_index("context_id").report_year
    pages = pages[~pages.context_id.isin(hidden)]
    held = {p.context_id: [abs(x) for x in figures(p.context)] for p in pages.itertuples()}
    by_company = pages.groupby("company_name").context_id.apply(list).to_dict()
    for q in done[~done.answerable].itertuples():
        n = order[q.id]
        if n in given.index:
            need = [float(x) for x in given[n].split(";")]
        else:
            need = derive(q.value, figures(rows.evidence[q.id]))[1]
        need = [x for x in need if not 1990 <= abs(x) <= 2030]
        for page in by_company.get(q.company, []):
            there = held[page]
            by_inputs = [match(x, there) for x in need]
            by_answer = (
                match(q.value, there) if q.kind != "yesno" and digits(q.value) >= 3 else None
            )
            rounded = round(abs(q.value), 1)
            if (
                q.kind == "percent"
                and by_answer is None
                and digits(rounded) >= 3
                and rounded in there
            ):
                by_answer = rounded
            if (need and None not in by_inputs) or by_answer is not None:
                near_year = abs(years[page] - years[q.answer_page]) <= 2
                print(
                    n,
                    page,
                    "figures" if None not in by_inputs else "answer",
                    by_inputs if None not in by_inputs else by_answer,
                    near_year,
                    q.question,
                    sep="\t",
                )


if __name__ == "__main__":
    main(sys.argv[1])
