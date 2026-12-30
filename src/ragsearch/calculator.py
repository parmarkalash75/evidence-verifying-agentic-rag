"""The calculator: works out a formula such as (f1 - f2) / f2 * 100. No AI, and no other code runs."""

import ast
import operator

_TWO = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_COMPARE = {ast.Gt: operator.gt, ast.Lt: operator.lt, ast.GtE: operator.ge, ast.LtE: operator.le,
            ast.Eq: operator.eq, ast.NotEq: operator.ne}  # fmt: skip
_CALLS = {"abs": abs, "min": min, "max": max}


class BadFormula(ValueError):
    """The formula cannot be worked out."""


def calculate(formula: str, figures: dict[str, float]) -> float | bool:
    def work(node):
        match node:
            case ast.Constant(value=int() | float() as v) if not isinstance(v, bool):
                return v
            case ast.Name(id=name) if name in figures:
                return figures[name]
            case ast.UnaryOp(op=ast.USub(), operand=x):
                return -work(x)
            case ast.UnaryOp(op=ast.UAdd(), operand=x):
                return work(x)
            case ast.BinOp(left=a, op=op, right=b) if type(op) in _TWO:
                return _TWO[type(op)](work(a), work(b))
            case ast.BinOp(left=a, op=ast.Pow(), right=b):  # for yearly growth rates
                base, power = work(a), work(b)
                if base <= 0 or abs(power) > 50:
                    raise BadFormula("power out of range")
                return base**power
            case ast.Compare(left=a, ops=[op], comparators=[b]) if type(op) in _COMPARE:
                return _COMPARE[type(op)](work(a), work(b))
            case ast.Call(func=ast.Name(id=name), args=args, keywords=[]) if (
                name in _CALLS and args
            ):
                values = [work(x) for x in args]
                return _CALLS[name](*values) if name != "abs" else abs(values[0])
        raise BadFormula(f"not allowed in a formula: {ast.unparse(node)}")

    try:
        return work(ast.parse(formula.strip().replace("^", "**"), mode="eval").body)
    except BadFormula:
        raise
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError, RecursionError) as problem:
        raise BadFormula(str(problem)) from problem


UNITS = {
    "percent": "{}%",
    "percentage points": "{} percentage points",
    "basis points": "{} basis points",
    "times": "{}x",
    "dollars": "${}",
    "thousand dollars": "${} thousand",
    "million dollars": "${} million",
    "billion dollars": "${} billion",
    "thousand": "{} thousand",
    "million": "{} million",
    "billion": "{} billion",
    "plain number": "{}",
}


def write_out(value: float | bool, unit: str) -> str:
    """Turn a result into the short answer people see."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    size = abs(value)
    if size == int(size):
        text = f"{size:,.0f}"
    else:
        text = f"{size:,.4f}" if size >= 1 else f"{size:.6f}"
    return ("-" if value < 0 else "") + UNITS[unit].format(text)
