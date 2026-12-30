"""The exact-number checker: is this short answer right?

It has no AI in it. The same answer always gets the same verdict, and every rule is below.
Answers must hold ONE number (or yes / no). Anything else is "unreadable" and never counts as
right, so a system cannot win by listing several numbers.
"""

import math
import re
from dataclasses import dataclass

TOLERANCE = 0.01  # right if within 1% of the reference...
MIN_DIGITS = 2  # ...or if it is the reference honestly rounded to at least this many digits

SCALES = {
    "thousand": 1e3, "k": 1e3,
    "million": 1e6, "millions": 1e6, "mm": 1e6, "m": 1e6,
    "billion": 1e9, "billions": 1e9, "bn": 1e9, "b": 1e9,
    "trillion": 1e12, "trillions": 1e12,
}  # fmt: skip
SCALES["thousands"] = 1e3
_NUMBER = re.compile(
    r"(?P<open>\(\s*)?(?P<sign>[-+]\s*)?(?P<cur>[$€£]\s*)?(?P<sign2>[-+]\s*)?(?P<open2>\(\s*)?"
    r"(?P<digits>\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\d,])|\d+(?:\.\d+)?|\.\d+)"
    r"(?P<exp>e[-+]?\d+)?"
    r"\s*(?P<close>\))?\s*(?P<unit>%|percentage points?|percent|per cent|basis points|bps|"
    r"thousands?|millions?|billions?|trillions?|mm|bn|[kmbx](?![a-z]))?",
    re.IGNORECASE,
)
_DOWN = re.compile(r"\b(decreas|declin|fell|fall|drop|reduc|lower|down\b)", re.IGNORECASE)
_REFUSAL = re.compile(
    r"\b(i don'?t know|i do not know|not sure|cannot|can'?t|unable|not (?:available|found|stated|"
    r"provided|given|enough)|insufficient|no answer|unknown|n/?a)\b",
    re.IGNORECASE,
)


class Unreadable(ValueError):
    """The answer does not hold exactly one number."""


@dataclass(frozen=True)
class Reference:
    """The right answer. kind: percent, bps (basis points), ratio, number, exact (years and counts) or yesno.

    percent values are in percent (21.2, not 0.212). `scale` is what one unit on the page means:
    1e6 when the page says "in millions". yesno uses 1 for yes and 0 for no.
    `either_sign` is for questions such as "what was the percentage decrease", where 5% and -5%
    say the same thing.
    """

    kind: str
    value: float
    scale: float = 1.0
    either_sign: bool = False


@dataclass(frozen=True)
class Verdict:
    result: str  # right, wrong, refused or unreadable
    reason: str = ""


@dataclass(frozen=True)
class Parsed:
    value: float
    decimals: int
    digits: int
    unit: str  # "", "percent", "x" or a scale word
    scale: float | None
    currency: bool


def parse(text: str) -> Parsed:
    clean = text.replace("−", "-").replace("–", "-").replace("\\n", " ")
    clean = re.sub(r"(?<=\d)\s*(?:to|:)\s*1(?:\.0)?(?![\d.,])", " x", clean)
    found = list(_NUMBER.finditer(clean))
    if len(found) != 1:
        raise Unreadable(f"{len(found)} numbers found")
    m = found[0]
    digits = m["digits"].replace(",", "")
    value = float(digits + (m["exp"] or ""))
    decimals = len(digits.partition(".")[2]) - int((m["exp"] or "e0")[1:])
    minus = "-" in (m["sign"] or "") + (m["sign2"] or "")
    brackets = bool(
        (m["open"] or m["open2"]) and clean[m.end("digits") :].lstrip(" %").startswith(")")
    )
    if minus or brackets or _DOWN.search(clean):
        value = -value
    unit = (m["unit"] or "").lower()
    if brackets and not unit and "%" in clean[m.end("digits") :]:
        unit = "%"
    scale = SCALES.get(unit)
    if unit in ("basis points", "bps"):
        value, decimals, unit = value / 100, decimals + 2, "percent"
    elif unit == "%" or unit.startswith("per"):
        unit = "percent"
    significant = len(digits.replace(".", "").lstrip("0"))
    return Parsed(value, decimals, significant, unit, scale, bool(m["cur"]))


def _close(got: float, want: float, half_step: float, digits: int, exact: bool) -> bool:
    if exact:
        return math.isclose(got, want, rel_tol=1e-9)
    if want == 0:
        return got == 0
    gap = abs(got - want)
    slack = 1 + 1e-9  # so that a gap of exactly the limit is not lost to computer rounding
    rounded = digits >= MIN_DIGITS and gap <= half_step * slack
    return gap <= TOLERANCE * abs(want) * slack or rounded


def _readings(p: Parsed, ref: Reference) -> list[tuple[float, float]]:
    """Fair ways to read the number, as (multiply the answer by this, compare with this)."""
    if ref.kind == "percent":
        if p.unit == "percent":
            return [(1, ref.value)]
        if p.scale or p.currency:
            return []
        return [(100, ref.value)] if p.unit == "x" else [(1, ref.value), (100, ref.value)]
    if ref.kind == "bps":
        if p.unit == "percent":
            return [(100, ref.value)]
        return [] if p.scale or p.currency or p.unit else [(1, ref.value)]
    if ref.kind == "ratio":
        if p.unit == "percent":
            return [(0.01, ref.value)]
        return [] if p.scale or p.currency else [(1, ref.value)]
    if p.unit in ("percent", "x"):
        return []
    if p.scale:
        return [(p.scale, ref.value * ref.scale)]
    return [(1, ref.value), (1, ref.value * ref.scale)]


def check(answer: str | None, ref: Reference) -> Verdict:
    text = (answer or "").strip()
    if not text:
        return Verdict("refused")
    word = re.match(r"(yes|no)\b(?! answer)", text, re.IGNORECASE)
    if ref.kind == "yesno":
        if word:
            right = (word[1].lower() == "yes") == bool(ref.value)
            return Verdict("right" if right else "wrong", "" if right else "yes/no the wrong way")
        return (
            Verdict("refused") if _REFUSAL.search(text) else Verdict("unreadable", "not yes or no")
        )
    if _REFUSAL.search(text):
        return Verdict("refused")
    try:
        p = parse(text)
    except Unreadable as problem:
        return Verdict("unreadable", str(problem))
    readings = _readings(p, ref)
    if not readings:
        return Verdict("wrong", "wrong kind of unit")

    def matches(sign: int, shift: float = 1) -> bool:
        return any(
            _close(sign * p.value * by * shift, want, 0.5 * 10**-p.decimals * by * shift,
                   p.digits, ref.kind == "exact")
            for by, want in readings
        )  # fmt: skip

    if matches(1) or (ref.either_sign and matches(-1)):
        return Verdict("right")
    if matches(-1):
        return Verdict("wrong", "right size, wrong direction")
    if any(matches(s, 10.0**k) for s in (1, -1) for k in range(-9, 10) if k):
        return Verdict("wrong", "right digits, wrong scale")
    return Verdict("wrong", "different number")


def paper_match(answer: float, reference: float, tolerance: float = 0.01) -> bool:
    """T2-RAGBench's own looser rule, kept only so our numbers can be set beside the paper's.

    It ignores the sign and any power of ten, so 2.12 counts as 21.2 and 5 counts as -5.
    """
    a, b = abs(answer), abs(reference)
    if a < tolerance and b < tolerance:
        return True
    if a == 0 or b == 0:
        return False
    q = b / a
    return abs(q * 10 ** -round(math.log10(q)) - 1) < tolerance
