"""The self-checking agent.

    search -> draft -> check figures (plain code) -> check evidence (second AI call) -> decide

`decide` releases the answer, searches again (twice at most) or passes the question to a person
with the reason. LangGraph runs the steps and holds what is known so far.
"""

import re
import time
from collections.abc import Callable
from typing import Literal, TypedDict

from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from .answerer import EFFORT, MAX_OUTPUT, MODEL, PAGES, read_usage
from .budget import Budget, cost
from .calculator import UNITS, BadFormula, calculate, write_out

SEARCHES = 3  # the first one, and two more at most

DRAFT = """\
You answer questions about company annual reports, using only the report pages you are given. \
The heading of each page gives its company and report year. Trust the heading, even if the text \
uses an older name of the company.

- List every figure you use, exactly as printed, with a short word-for-word quote that holds it. \
`page` is the number in the "=== Page n ===" line above the text, never a page number printed in \
the report.
- Then write one formula with the figures' names (f1, f2, ...). A calculator works it out, so do \
no arithmetic yourself. Plain counts, such as a number of years, go straight into the formula. \
For a percentage, the formula must give percent: (f1 - f2) / f2 * 100. The difference between two \
percentages is in percentage points. For yes or no, write a comparison: f1 > f2.
- The formula gives ONE number, never a list. If the question asks for a total over several years \
or items, add them. Its unit must match the figures' own scale (thousands, millions).
- A change that is a fall, or a loss, is negative. If the question itself asks for "the decrease", \
"the decline" or similar, give its size as a positive number. A cost or an allowance printed in \
brackets is a positive amount when the question asks how large it is.
- Use only the company, year and item the question asks about. The question's wording can be \
loose: if one figure on the pages clearly is what it means, use it. If the pages do not hold what \
is needed, set found to false and suggest a better search."""

CHECK = """\
You check a colleague's draft answer to a question about a company annual report. Drafts are \
often wrong in ways that look fine. Work it out yourself from the pages first, then judge.

- company: are the figures for the company asked about, not a different company? The heading of \
each page decides this, even if the text uses an older name.
- period: are they for the year or date asked about, from a page that can answer it? If the \
question names a report year and the page is from another year's report, the figures do not count.
- item: is each figure the item asked about, not a similar line, a subtotal or a part?
- formula: does the formula answer the question asked, with the right direction and scale, and \
cover everything asked?
- on_page: do the pages hold the figures, without guessing?

Judge the number, not the style. The question's wording can be loose. If the draft is its one \
natural reading, that is fine. Do not object to a label, rounding, "percent" for percentage \
points, or a decrease given as a positive size.

If any is false, say what is wrong and how to put it right. If a page is missing, write a search \
that would find it: company, year, and the words such a page would use."""

SECOND = (
    CHECK
    + "\n\nDo not object to which page is cited if the number is the same as on the page you prefer."
)


class Figure(BaseModel):
    name: str = Field(description="f1, f2, ...")
    meaning: str = Field(description="What it is, including the company and the year.")
    value: float = Field(description="The number as printed; a loss or bracketed number negative.")
    page: int = Field(description="n from the === Page n === line above it.")
    quote: str = Field(description="Word-for-word piece of the page that holds the number.")


class Draft(BaseModel):
    found: bool = Field(description="False if the pages do not hold what is needed.")
    figures: list[Figure]
    formula: str = Field(description="Such as (f1 - f2) / f2 * 100. Empty if not found.")
    unit: Literal[tuple(UNITS)] = Field(description="Unit of the formula's result.")
    note: str = Field(
        description="One sentence: how this answers the question, or what is missing."
    )
    search: str = Field(description="If not found: a better search. Otherwise empty.")


class Review(BaseModel):
    own_working: str = Field(description="Your own answer from the pages, in one or two sentences.")
    company: bool
    period: bool
    item: bool
    formula: bool
    on_page: bool
    problem: str = Field(description="What is wrong, in one sentence. Empty if nothing.")
    search: str = Field(description="If anything is wrong: a better search. Otherwise empty.")

    @property
    def passed(self) -> bool:
        return self.company and self.period and self.item and self.formula and self.on_page


class Model:
    """One paid model call that must fill in a form. Every call goes through the budget."""

    def __init__(self, budget: Budget, model: str = MODEL, effort: str = EFFORT):
        self.budget, self.model, self.effort = budget, model, effort
        self.chat = ChatOpenAI(
            model=model, api_key="added-by-the-network", use_responses_api=True, store=False,
            reasoning={"effort": effort}, max_tokens=MAX_OUTPUT, timeout=300, max_retries=4,
        )  # fmt: skip

    def fill(self, form: type[BaseModel], instructions: str, prompt: str, purpose: str):
        """Returns (the filled form or None, its cost)."""
        most = cost(self.model, input=len(instructions + prompt) // 2 + 2000, output=MAX_OUTPUT)
        self.budget.hold(most)
        try:
            chat = self.chat.with_structured_output(
                form, method="json_schema", strict=True, include_raw=True
            )
            result = chat.invoke([("system", instructions), ("human", prompt)])
            usd = self.budget.record(self.model, purpose, read_usage(result["raw"]))
        finally:
            self.budget.release(most)
        return result["parsed"], usd


class State(TypedDict, total=False):
    question: str
    query: str
    pages: list[str]  # ids of the pages in front of the model now
    seen: list[str]  # every page found so far
    draft: Draft | None
    answer: str  # what the calculator made of the draft
    problem: str  # why the draft was not accepted; empty if it was
    next_search: str
    tries: list[dict]  # everything that happened, for the record
    usd: float


def plain(text: str) -> str:
    """Letters and digits only, so spacing and table lines cannot make a true quote look false."""
    return re.sub(r"[^a-z0-9.]+", "", text.lower().replace(",", ""))


def printed(value: float, text: str) -> bool:
    """Is this number printed in the text? Signs are ignored; brackets often mean a minus."""
    found = re.findall(r"\d[\d,]*\.?\d*|\.\d+", text)
    return any(abs(float(f.replace(",", "")) - abs(value)) < 1e-9 for f in found)


def settle_pages(draft: Draft, texts: list[str]) -> None:
    """The model sometimes gives the report's own page number. Find the page by its quote."""
    pages = [plain(t) for t in texts]
    for f in draft.figures:
        quote = plain(f.quote)
        if 1 <= f.page <= len(pages) and quote in pages[f.page - 1]:
            continue
        holding = [n for n, p in enumerate(pages, 1) if quote and quote in p]
        if len(holding) == 1:
            f.page = holding[0]


def figure_problem(draft: Draft, texts: list[str]) -> str:
    """Plain-code check that every figure really is on the page it is said to come from."""
    if not draft.figures:
        return "no figures given"
    for f in draft.figures:
        if not 1 <= f.page <= len(texts):  # `settle_pages` could not place it
            return f"{f.name} names a page that was not given"
        page = texts[f.page - 1]
        if not printed(f.value, page):
            return f"{f.name} = {f.value:g} is not printed on page {f.page}"
        if not printed(f.value, f.quote) or plain(f.quote) not in plain(page):
            return f"the quote for {f.name} is not on page {f.page} word for word"
    return ""


class SelfCheckingAgent:
    def __init__(
        self,
        search: Callable[[str], list[str]],
        page_text: Callable[[str], str],
        writer: Model,
        checker: Model,
        purpose: str,
        draft_rules: str = DRAFT,
        check_rules: str = CHECK,
        strict_quotes: bool = False,
        second: Model | None = None,
        second_rules: str = SECOND,
    ):
        self.search_pages, self.page_text = search, page_text
        self.writer, self.checker, self.purpose = writer, checker, purpose
        self.draft_rules, self.check_rules = draft_rules, check_rules
        self.strict_quotes = strict_quotes
        self.second, self.second_rules = second, second_rules
        g = StateGraph(State)
        g.add_node("search", self.search)
        g.add_node("write_draft", self.write_draft)
        g.add_node("check_figures", self.check_figures)
        g.add_node("check_evidence", self.check_evidence)
        g.add_edge(START, "search")
        g.add_edge("search", "write_draft")
        g.add_conditional_edges("write_draft", self.after, ["check_figures", "search", END])
        g.add_conditional_edges("check_figures", self.after, ["check_evidence", "search", END])
        if second:  # a stronger model looks at what the first checker has passed
            g.add_node("check_again", self.check_again)
            g.add_conditional_edges("check_evidence", self.after, ["check_again", "search", END])
            g.add_conditional_edges("check_again", self.after, ["search", END])
        else:
            g.add_conditional_edges("check_evidence", self.after, ["search", END])
        self.graph = g.compile()

    def shown(self, ids: list[str]) -> str:
        return "\n\n".join(f"=== Page {n} ===\n{self.page_text(i)}" for n, i in enumerate(ids, 1))

    def search(self, s: State) -> State:
        found = self.search_pages(s["query"])
        old = s.get("seen", [])
        fresh = [p for p in found if p not in old][:PAGES]
        # A second look keeps the pages the last draft used, since they may be half the answer.
        draft, before = s.get("draft"), s.get("pages", [])
        cited = {f.page for f in draft.figures} if draft else set()
        keep = [p for n, p in enumerate(before, 1) if n in cited]
        if not keep and before:
            keep = before[:1]
        return {"pages": keep + fresh, "seen": old + fresh}

    def write_draft(self, s: State) -> State:
        prompt = f"{self.shown(s['pages'])}\n\n=== Question ===\n{s['question']}"
        if s.get("problem"):  # a second look: say what was wrong with the last draft
            last = s["draft"].formula if s.get("draft") and s["draft"].found else ""
            prompt += "\n\n=== Your last try was not accepted ===\n"
            prompt += (f"Formula: {last}\nResult: {s['answer']}\n" if last else "") + s["problem"]
            prompt += (
                "\nThe pages may have changed. Put it right, or keep to your answer if it is sound."
            )
        draft, usd = self.writer.fill(Draft, self.draft_rules, prompt, f"{self.purpose} draft")
        answer, problem = "", ""
        if draft is None:
            problem = "the model gave no usable draft"
        elif not draft.found:
            problem = "not found: " + draft.note
        else:
            settle_pages(draft, [self.page_text(i) for i in s["pages"]])
            try:
                value = calculate(draft.formula, {f.name: f.value for f in draft.figures})
                answer = write_out(value, draft.unit)
            except BadFormula as bad:
                problem = f"the formula could not be worked out: {bad}"
        return self._note(s, "draft", usd, draft, answer, problem, draft.search if draft else "")

    def check_figures(self, s: State) -> State:
        texts = [self.page_text(i) for i in s["pages"]]
        problem = figure_problem(s["draft"], texts)
        if not self.strict_quotes and problem.startswith("the quote"):
            problem = ""
        return self._note(s, "figures", 0.0, None, s["answer"], problem, "")

    def check_evidence(self, s: State) -> State:
        return self._review(s, "evidence", self.checker, self.check_rules, "check")

    def check_again(self, s: State) -> State:
        return self._review(s, "again", self.second, self.second_rules, "second check")

    def _review(self, s: State, step: str, model: Model, rules: str, purpose: str) -> State:
        d = s["draft"]
        figures = "\n".join(
            f'{f.name} = {f.value:g} ({f.meaning}; page {f.page}: "{f.quote}")' for f in d.figures
        )
        prompt = (
            f"{self.shown(s['pages'])}\n\n=== Question ===\n{s['question']}\n\n=== Draft ===\n"
            f"{figures}\nFormula: {d.formula}\nResult: {s['answer']}\nReason: {d.note}"
        )
        review, usd = model.fill(Review, rules, prompt, f"{self.purpose} {purpose}")
        if review is None:
            problem, search = "the checker gave no usable review", ""
        elif review.passed:
            problem, search = "", ""
        else:
            failed = [k for k in ("company", "period", "item", "formula", "on_page")
                      if not getattr(review, k)]  # fmt: skip
            problem, search = f"{', '.join(failed)}: {review.problem}", review.search
        return self._note(s, step, usd, review, s["answer"], problem, search)

    def _note(self, s, step, usd, form, answer, problem, search) -> State:
        entry = {"step": step, "pages": s["pages"], "answer": answer, "problem": problem,
                 "usd": usd, "form": form.model_dump() if form else None}  # fmt: skip
        out: State = {
            "answer": answer, "problem": problem, "next_search": search,
            "query": search or s["question"], "tries": [*s.get("tries", []), entry],
            "usd": s.get("usd", 0.0) + usd,
        }  # fmt: skip
        if step == "draft":
            out["draft"] = form
        return out

    def after(self, s: State) -> str:
        """Decide: carry on, release, search again, or stop and pass it to a person."""
        steps = [t["step"] for t in s["tries"]]
        if not s["problem"]:
            passed = "check_again" if self.second else END
            return {"draft": "check_figures", "figures": "check_evidence", "evidence": passed,
                    "again": END}[steps[-1]]  # fmt: skip
        return "search" if steps.count("draft") < SEARCHES else END

    def run(self, question: str) -> dict:
        start = time.time()
        s = self.graph.invoke({"question": question, "query": question})
        released = not s["problem"]
        cited = sorted({s["pages"][f.page - 1] for f in s["draft"].figures}) if released else []
        return {
            "answer": s["answer"] if released else "I don't know",
            "handed_over_because": s["problem"], "cited": cited, "pages": s["pages"],
            "searches": sum(t["step"] == "draft" for t in s["tries"]), "tries": s["tries"],
            "usd": s["usd"], "seconds": time.time() - start,
        }  # fmt: skip
