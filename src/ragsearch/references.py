"""Propose a reference answer from the dataset's two answer fields, and flag conflicts.

`program_answer` is a bare number whose scale varies: 21.2% is stored as 0.212 or as 21.2.
`original_answer` is what a person typed, such as "21.2%". Where the two disagree, a reviewer
decides from the page; nothing is settled here by guessing.
"""

import re

import pandas as pd

from .answers import Reference, Unreadable, check, parse

_PERCENT = re.compile(
    r"\b(percent|percentage|proportion|portion|% )|growth rate|\brate\b", re.IGNORECASE
)
_RATIO = re.compile(r"\bratio\b|times", re.IGNORECASE)
_FALL = re.compile(r"\b(decreas|declin|reduc|drop|fell|fall|loss|lower|less)", re.IGNORECASE)
_CHANGE = re.compile(r"\b(change|differ|increase or decrease|growth|return)", re.IGNORECASE)
_SCALE = re.compile(
    r"\bin (thousand|million|billion)s?\b|\( ?(thousand|million|billion)s?\b", re.IGNORECASE
)
_SIZE = {"thousand": 1e3, "million": 1e6, "billion": 1e9}


_PLAIN = re.compile(r"\b(per (?!cent)\w+|price|number of|how many)\b", re.IGNORECASE)


def page_scale(text: str) -> float:
    found = {(a or b).lower() for a, b in _SCALE.findall(text)}
    return _SIZE[found.pop()] if len(found) == 1 else 1.0


def propose(question: str, program: float, original: str, evidence: str, table: str):
    """Return (Reference, list of flags). No flags means the two fields agree."""
    original = "" if original is None or pd.isna(original) else str(original).strip()
    if original.lower().startswith(("yes", "no")) and not re.search(r"\d", original):
        yes = original.lower().startswith("yes")
        flags = [] if yes == (program == 1.0) else ["fields disagree"]
        return Reference("yesno", float(yes)), flags
    flags = [] if original else ["original answer missing"]
    try:
        typed = parse(original) if original else None
    except Unreadable:
        typed, flags = None, ["original answer unreadable"]
    either = bool(_FALL.search(question)) and not _CHANGE.search(question)
    if (typed and typed.unit == "percent") or (not typed and _PERCENT.search(question)):
        value = program * 100
        if typed and abs(abs(program) - abs(typed.value)) < abs(abs(value) - abs(typed.value)):
            value = program
        ref = Reference("percent", value, either_sign=either)
    elif _RATIO.search(question):
        ref = Reference("ratio", program, either_sign=either)
    else:
        scale = page_scale(question)
        if scale == 1 and not _PLAIN.search(question):
            scale = page_scale(evidence + table)
        if typed and typed.scale:
            scale = typed.scale
        ref = Reference("number", program, scale, either)
        if _PERCENT.search(question):
            flags.append("percent or number?")
    if typed:
        verdict = check(original, ref)
        if verdict.result != "right":
            flags.append(f"fields disagree: {verdict.reason or verdict.result}")
    return ref, flags
