"""Cut pages into passages, and optionally write a company-and-year label on each one."""

from dataclasses import dataclass

SIZE = 200  # words in a passage
OVERLAP = 40  # words repeated at the start of the next passage


@dataclass(frozen=True)
class Passage:
    page_id: str
    text: str


def label_for(company: str, year: int) -> str:
    return f"{company} annual report {int(year)}. "


def split_words(text: str, size: int = SIZE, overlap: int = OVERLAP) -> list[str]:
    """Fixed-size windows of words. This is the pilot's method."""
    words = text.split()
    starts = range(0, max(1, len(words) - overlap), size - overlap)
    return [" ".join(words[s : s + size]) for s in starts]


def split_table(table: str, lead_in: str, size: int = SIZE) -> list[str]:
    """Keep a table whole. If it is too long, cut between rows and repeat the column headings."""
    rows = [" ".join(line.split()) for line in table.splitlines() if line.strip()]
    heading, body = rows[:2], rows[2:]
    start = ([lead_in] if lead_in else []) + heading
    budget = size - sum(len(r.split()) for r in start)
    pieces, current, used = [], [], 0
    for row in body:
        length = len(row.split())
        if current and used + length > budget:
            pieces.append(current)
            current, used = [], 0
        current.append(row)
        used += length
    pieces.append(current)
    return ["\n".join(start + piece) for piece in pieces]


def split_keeping_tables(text: str, table: str) -> list[str]:
    """Split the prose as usual, but give the table its own passage with the words before it."""
    before, found, after = text.partition(table)
    if not found:
        return split_words(text)
    lead_in = " ".join(before.split()[-OVERLAP:])
    parts = split_words(before) if before.strip() else []
    parts += split_table(table, lead_in)
    parts += split_words(after) if after.strip() else []
    return parts


def make_passages(pages, labelled: bool, whole_tables: bool = False) -> list[Passage]:
    passages = []
    for page in pages.itertuples():
        label = label_for(page.company_name, page.report_year) if labelled else ""
        if whole_tables:
            parts = split_keeping_tables(page.context, page.table)
        else:
            parts = split_words(page.context)
        passages += [Passage(page.context_id, label + part) for part in parts]
    return passages
