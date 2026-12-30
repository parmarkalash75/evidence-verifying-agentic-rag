"""Turn checked answers into a company memo.

The AI never types a figure into a memo. It writes a name such as {growth_now}, and plain code puts
the checked number in. The rating comes from written rules, not from the AI.
"""

import re
from typing import Literal

from pydantic import BaseModel, Field

from .agent import plain, printed
from .calculator import calculate
from .reports import AREA, KIND

AREAS = ("growth", "profitability", "debt", "risk")
SCALE = {"dollars": 1e-6, "thousand dollars": 1e-3, "million dollars": 1.0, "billion dollars": 1e3,
         "thousand": 1e-3, "million": 1.0, "billion": 1e3}  # fmt: skip
UNIT_OF = {"percent": {"percent"}, "times": {"times", "plain number"}, "money": set(SCALE)}

NAMES = {
    "growth_now": "revenue growth, latest year",
    "growth_before": "revenue growth, year before",
    "revenue": "revenue, latest year",
    "op_margin_now": "operating margin, latest year",
    "op_margin_before": "operating margin, year before",
    "net_margin": "net profit margin, latest year",
    "cash_margin": "operating cash flow as a share of revenue",
    "debt": "total debt without leases",
    "debt_to_equity": "debt divided by equity",
    "interest_cover": "operating income divided by interest expense",
    "current_ratio": "current assets divided by current liabilities",
    "america_share": "share of revenue from North America, the Americas or the US",
    "top_ten": "share of revenue from the ten largest clients",
    "attrition": "voluntary staff attrition",
    "goodwill_share": "goodwill as a share of total assets",
}


def fact(name: str, result: dict, currency: str) -> dict:
    """What the memo may use from one agent run, and why a person should look if it is weak."""
    out = {"name": name, "area": AREA[name], "kind": KIND[name], "value": None, "shown": "",
           "why": "", "warnings": [], "figures": [], "formula": "", "pages": result["pages"]}  # fmt: skip
    if result["handed_over_because"]:
        return out | {"why": result["handed_over_because"]}
    draft = [t for t in result["tries"] if t["step"] == "draft"][-1]["form"]
    value = calculate(draft["formula"], {f["name"]: f["value"] for f in draft["figures"]})
    out |= {"figures": draft["figures"], "formula": draft["formula"], "note": draft["note"]}
    if isinstance(value, bool) or draft["unit"] not in UNIT_OF[KIND[name]]:
        return out | {"why": f"the answer came in an unexpected unit: {result['answer']}"}
    if KIND[name] == "money":
        value *= SCALE[draft["unit"]]
        code = "INR" if "rupees" in currency else "USD"
        shown = f"{code} {value:,.0f} million"
    else:
        shown = f"{value:.1f}%" if KIND[name] == "percent" else f"{value:.2f} times"
    if result["searches"] > 1:
        out["warnings"].append(f"needed {result['searches']} searches")
    return out | {"value": value, "shown": shown}


# --- the rating: written rules, kept in questions/MEMO_RULES.md -----------------------------------
def scorecard(value: dict[str, float | None]) -> dict[str, tuple[str, str]]:
    """Strong, watch or weak for each area, with the reason. Unknown if nothing is known."""

    def level(x, strong, watch, high_is_good=True):
        if x is None:
            return None
        if not high_is_good:
            x, strong, watch = -x, -strong, -watch
        return 2 if x >= strong else 1 if x >= watch else 0

    v = value.get
    margin = level(v("op_margin_now"), 15, 8)
    if margin and None not in (v("op_margin_now"), v("op_margin_before")):
        margin -= v("op_margin_now") < v("op_margin_before") - 2
    parts = {
        "growth": {"growth_now": level(v("growth_now"), 5, 0)},
        "profitability": {"op_margin_now": margin},
        "debt": {"debt_to_equity": level(v("debt_to_equity"), 0.5, 1.0, high_is_good=False),
                 "interest_cover": level(v("interest_cover"), 8, 3)},
        "risk": {"current_ratio": level(v("current_ratio"), 1.5, 1.0),
                 "america_share": level(v("america_share"), 60, 75, high_is_good=False)},
    }  # fmt: skip
    out = {}
    for area, measures in parts.items():
        known = {k: x for k, x in measures.items() if x is not None}
        missing = [k for k in measures if k not in known]
        if not known:
            out[area] = ("unknown", "no checked figure")
            continue
        worst = min(known, key=known.get)
        reason = f"decided by {NAMES[worst]}"
        if missing:
            reason += "; missing: " + ", ".join(NAMES[m] for m in missing)
        out[area] = (("weak", "watch", "strong")[known[worst]], reason)
    return out


def recommend(card: dict[str, tuple[str, str]]) -> str:
    levels = [level for level, _ in card.values()]
    if levels.count("unknown") >= 2:
        return "Not enough evidence"
    if levels.count("weak") >= 2:
        return "Do not rely on as sole supplier"
    if "weak" in levels or "unknown" in levels or levels.count("strong") < 3:
        return "Go ahead with conditions"
    return "Go ahead"


# --- risks in words, each with a quote ------------------------------------------------------------
RISK_SEARCHES = [
    "{co} risk factors: loss of a major client, contract termination, client concentration",
    "{co} risk factors: artificial intelligence reducing demand or prices for services",
    "{co} risk factors: hiring and keeping skilled employees, wages, visas and immigration",
    "{co} legal proceedings, lawsuits, investigations and contingencies",
    "{co} risk factors: cyberattack, data breach or service outage affecting clients",
    "{co} risk factors: debt, credit rating, restructuring, acquisitions and goodwill impairment",
]
RISKS = """\
A large company is deciding whether to sign a five-year outsourcing contract with the company in \
these annual report pages. From the pages only, give the five risks that matter most for that \
decision, most important first. Prefer facts particular to this company (a named lawsuit, a named event, a stated \
dependence) over wording any company could use. For each: one plain sentence a beginner can follow, \
without any figure in it, and one unbroken word-for-word quote of 15 to 60 words, copied exactly, \
with nothing left out. Choose the quote first, then say only what that quote itself says: no result, \
cause or detail that stands elsewhere on the page. Keep "could" and "may" where the quote has them. \
`page` is the number in the "=== Page n ===" line."""


class Risk(BaseModel):
    title: str = Field(description="Three to six words.")
    statement: str = Field(description="One plain sentence. No figures, no digits.")
    quote: str = Field(description="Word for word from the page.")
    page: int


class Risks(BaseModel):
    risks: list[Risk]


RISK_CHECK = """\
You check statements against quotes from a company's annual report. For each numbered statement, \
say whether the quote by itself supports everything it says, without adding or strengthening \
anything. A risk the report only says could happen must not be stated as something that happened."""


class RiskVerdict(BaseModel):
    number: int
    supported: bool
    problem: str = Field(description="Empty if supported.")


class RiskVerdicts(BaseModel):
    verdicts: list[RiskVerdict]


def risk_problem(risk: Risk, texts: list[str]) -> str:
    if not 1 <= risk.page <= len(texts):
        return "names a page that was not given"
    if not plain(risk.quote) or plain(risk.quote) not in plain(texts[risk.page - 1]):
        return "the quote is not on the page word for word"
    if re.search(r"\d", risk.statement + risk.title):
        return "a figure was typed into the statement"
    return ""


# --- the words of the memo ------------------------------------------------------------------------
WRITE = """\
You write a short company assessment for a manager deciding whether to sign a five-year outsourcing \
contract with this company. The rating and the checked figures are given; do not change or question \
the rating, explain it.

- Never type a digit or a number in words. To use a figure, write its name in curly brackets, such \
as {growth_now}; the program puts the number and its unit in. Use only names from the list given. \
Refer to years as "the latest year" and "the year before". You may write "ten largest clients". Say \
which region a revenue share is for, using the note beside it.
- Say only what the figures and the risks given show. Do not explain causes. Do not compare with \
other companies or with the industry; you have not been shown them.
- If a figure is missing, say plainly that it could not be confirmed and a person should look it up.
- Plain English, short sentences, no jargon left unexplained."""


class Memo(BaseModel):
    summary: str = Field(description="50 to 80 words: the recommendation and the main reasons.")
    growth: str = Field(description="40 to 70 words.")
    profitability: str = Field(description="40 to 70 words.")
    debt: str = Field(description="40 to 70 words.")
    risk: str = Field(description="40 to 70 words, on the risk figures, not the three risks.")
    conditions: list[str] = Field(
        description="Two or three things to agree or check before signing, one sentence each."
    )


MEMO_CHECK = """\
You check a draft company memo before it is released. Compare every sentence with the figures, \
rating and risks given. Object only if a sentence states something they do not support, gets a \
direction or comparison wrong, gives a cause that is not given, contradicts the rating, or hides \
that a figure is missing. Do not object to style, or to sensible advice in the conditions."""


class MemoVerdict(BaseModel):
    problems: list[str] = Field(description="One per bad sentence, quoting it. Empty if none.")
    verdict: Literal["release", "rewrite"]


_NAME = re.compile(r"\{(\w+)\}")
_NUMBER_WORD = re.compile(
    r"\b(two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|sixty|seventy|"
    r"eighty|ninety|hundred|thousand|million|billion|half|third|quarter|double[d]?|percent)\b",
    re.IGNORECASE,
)
_ALLOWED = re.compile(r"five-year|ten largest|(two|three) (risks|conditions|things)", re.IGNORECASE)


def parts(memo: Memo) -> list[str]:
    return [memo.summary, memo.growth, memo.profitability, memo.debt, memo.risk, *memo.conditions]


def wording_problem(memo: Memo, facts: dict[str, dict]) -> str:
    """Plain-code check: no typed figures, and only figures that passed the checks."""
    for text in parts(memo):
        for name in _NAME.findall(text):
            if name not in facts:
                return f"{{{name}}} is not a figure on the list"
            if facts[name]["value"] is None:
                return f"{{{name}}} could not be confirmed, so it cannot be used"
        bare = _ALLOWED.sub("", _NAME.sub("", text))
        if re.search(r"\d", bare):
            return f"a digit was typed in: {text[:80]}"
        if m := _NUMBER_WORD.search(bare):
            return f"a number was typed as a word ({m[0]}): {text[:80]}"
    return ""


def fill_in(text: str, facts: dict[str, dict]) -> str:
    return _NAME.sub(lambda m: facts[m[1]]["shown"], text)


# --- things plain code can see are odd ------------------------------------------------------------
def other_revenue(revenue: float | None, report: str) -> str:
    """Reports can print two totals for revenue. Find one close to, but not, the one used."""
    others = set()
    for line in report.splitlines():
        if revenue and re.match(r"\|\s*(total |net )*revenues?\b[^|]{0,8}\|", line, re.IGNORECASE):
            for x in re.findall(r"\d[\d,]*\.?\d*", line):
                size = float(x.replace(",", ""))
                for scaled in (size, size / 1000):
                    if 0.0002 < abs(scaled - revenue) / revenue < 0.01:  # nearer is only rounding
                        others.add(f"{scaled:,.0f}")
    if not others:
        return ""
    return (f"The memo uses {revenue:,.0f} million, but a revenue line in the report also shows "
            f"{' and '.join(sorted(others))} million. Check which one is meant.")  # fmt: skip


# --- tracing: done again from scratch on the finished memo ---------------------------------------
def trace(f: dict, page_text) -> str:
    """Empty if every input is on its page with its quote and the sum gives the number shown."""
    for x in f["figures"]:
        text = page_text(f["pages"][x["page"] - 1])
        if not printed(x["value"], text):
            return f"{x['value']:g} is not printed on the page named"
        if plain(x["quote"]) not in plain(text):
            return f"the quote for {x['value']:g} is not on the page word for word"
        if not printed(x["value"], x["quote"]):
            return f"{x['value']:g} is not in its quote"
    value = calculate(f["formula"], {x["name"]: x["value"] for x in f["figures"]})
    again = [value * s for s in ({1.0} if f["kind"] != "money" else set(SCALE.values()))]
    if not any(abs(v - f["value"]) <= 1e-9 * max(1, abs(v)) for v in again):
        return "the sum does not give the number shown"
    return ""
