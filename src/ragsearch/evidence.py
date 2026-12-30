"""Work out which figures an answer was made from, and find other pages that hold them all."""

import itertools
import re

_FIGURE = re.compile(r"(?<![\w.])-?(?:\d[\d,]*\.?\d*|\.\d+)")


def figures(text: str) -> list[float]:
    """Every number in a text, in order, without repeats."""
    found = []
    for raw in _FIGURE.findall(text):
        value = float(raw.replace(",", ""))
        if value not in found:
            found.append(value)
    return found


_TWO = {
    "{0}/{1}": lambda a, b: a / b,
    "{0}-{1}": lambda a, b: a - b,
    "({0}-{1})/{1}": lambda a, b: (a - b) / b,
    "{0}+{1}": lambda a, b: a + b,
    "{0}*{1}": lambda a, b: a * b,
    "average of {0}, {1}": lambda a, b: (a + b) / 2,
}
_THREE = {
    "{0}/({1}+{2})": lambda a, b, c: a / (b + c),
    "({0}+{1})/{2}": lambda a, b, c: (a + b) / c,
    "({0}-{1})/{2}": lambda a, b, c: (a - b) / c,
    "{0}/({1}-{2})": lambda a, b, c: a / (b - c),
    "{0}+{1}-{2}": lambda a, b, c: a + b - c,
    "{0}*{1}*{2}": lambda a, b, c: a * b * c,
    "{0}*{1}/{2}": lambda a, b, c: a * b / c,
}
_FOUR = {
    "{0}/{1}-{2}/{3}": lambda a, b, c, d: a / b - c / d,
    "({0}-{1})/({2}-{3})": lambda a, b, c, d: (a - b) / (c - d),
    "({0}+{1})/({2}+{3})": lambda a, b, c, d: (a + b) / (c + d),
}


def derive(answer: float, available: list[float]) -> tuple[str, list[float]] | None:
    """Find simple arithmetic on the available figures that gives the answer.

    It is an aid for reviewers: the arithmetic can match by luck, so a person or model still has
    to check that the figures used are the ones the question asks about.
    """
    targets = (answer, answer / 100, answer * 100)

    def hit(value: float) -> bool:
        return any(abs(value - t) <= 2e-6 * max(abs(t), 1e-9) for t in targets)

    for a in available:
        if hit(a):
            return f"{a:.10g}", [a]
    usable = [x for x in available if x]
    for formulas, size, limit in ((_TWO, 2, 26), (None, 0, 14), (_THREE, 3, 16), (_FOUR, 4, 11)):
        if formulas is None:
            for k in (3, 4, 5):
                for group in itertools.combinations(usable[:limit], k):
                    for word, value in (("sum", sum(group)), ("average", sum(group) / k)):
                        if hit(value):
                            return f"{word} of " + ", ".join(f"{x:.10g}" for x in group), [*group]
            continue
        for group in itertools.permutations(usable[:limit], size):
            for name, formula in formulas.items():
                try:
                    if hit(formula(*group)):
                        return name.format(*(f"{x:.10g}" for x in group)), [*group]
                except ZeroDivisionError:
                    pass
    return None


def pages_holding(needed: list[float], pages, company: str, skip: str) -> list[str]:
    """Ids of the company's other pages that show every needed figure (signs ignored)."""
    want = {abs(x) for x in needed}
    others = pages[(pages.company_name == company) & (pages.context_id != skip)]
    return [
        p.context_id for p in others.itertuples() if want <= {abs(x) for x in figures(p.context)}
    ]
