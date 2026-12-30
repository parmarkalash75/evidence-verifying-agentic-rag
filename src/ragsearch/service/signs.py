"""Version agent3.1: agent3, with the sign of a loss-to-profit percentage put right.

agent3 works out a percentage change as (new - old) / old * 100. If the old figure is a loss,
dividing by it flips the sign, so a rise reads as a fall. Here plain code divides by the size of
the old figure instead, before any check, so the checkers see the number that is released.

It acts only when a percentage goes from below zero to above zero. Every other answer is made
exactly as agent3 makes it. Nothing here has been through the final test.
"""

import ast

from ..agent import SelfCheckingAgent, State
from ..calculator import BadFormula, calculate, write_out


def _factors(node: ast.expr) -> list[ast.expr]:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        return _factors(node.left) + _factors(node.right)
    return [node]


def _same(a: ast.expr, b: ast.expr) -> bool:
    return ast.dump(a) == ast.dump(b)


def _change(node: ast.AST) -> tuple[ast.expr, ast.expr] | None:
    """(new, old) if this is (new - old) / old, (new - old) / abs(old) or new / old - 1."""
    match node:
        case ast.BinOp(left=top, op=ast.Div(), right=bottom):
            old = bottom
            match bottom:
                case ast.Call(func=ast.Name(id="abs"), args=[inside]):
                    old = inside
            for factor in _factors(top):
                match factor:
                    case ast.BinOp(left=new, op=ast.Sub(), right=taken) if _same(taken, old):
                        return new, old
        case ast.BinOp(
            left=ast.BinOp(left=new, op=ast.Div(), right=old),
            op=ast.Sub(),
            right=ast.Constant(value=1),
        ):
            return new, old
    return None


def _crossing(node: ast.AST, figures: dict[str, float]) -> tuple[float, float] | None:
    """The new and old figures, if this is a change from below zero to above zero."""
    if not (found := _change(node)):
        return None
    try:
        new, old = (calculate(ast.unparse(part), figures) for part in found)
    except BadFormula:
        return None
    return (new, old) if old < 0 < new else None


def _read(formula: str) -> ast.Expression | None:
    try:
        return ast.parse(formula.strip().replace("^", "**"), mode="eval")
    except (SyntaxError, ValueError, RecursionError):
        return None


class _DivideBySize(ast.NodeTransformer):
    def __init__(self, figures: dict[str, float]):
        self.figures = figures

    def visit_BinOp(self, node: ast.BinOp) -> ast.expr:
        if _crossing(node, self.figures):
            _, old = _change(node)
            size = ast.Call(func=ast.Name(id="abs"), args=[old], keywords=[])
            if isinstance(node.op, ast.Div):
                node.right = size
                return node
            new = node.left.left  # new / old - 1
            return ast.BinOp(ast.BinOp(new, ast.Sub(), old), ast.Div(), size)
        return self.generic_visit(node)


def put_sign_right(formula: str, unit: str, figures: dict[str, float]) -> str:
    """The same formula, unless it is a percentage change from below zero to above zero."""
    if unit != "percent" or (tree := _read(formula)) is None:
        return formula
    if not any(_crossing(n, figures) for n in ast.walk(tree)):
        return formula
    return ast.unparse(_DivideBySize(figures).visit(tree))


def caution(formula: str, unit: str, figures: dict[str, float]) -> str | None:
    """What a reader must know about a percentage that starts below zero."""
    if unit != "percent" or (tree := _read(formula)) is None:
        return None
    for node in ast.walk(tree):
        if pair := _crossing(node, figures):
            new, old = pair
            return (
                f"This went from a loss, or another figure below zero ({old:,g}), to a figure "
                f"above zero ({new:,g}). A percentage change from below zero means little by "
                "itself, so use the two figures."
            )
    return None


class SignCheckedAgent(SelfCheckingAgent):
    def write_draft(self, s: State) -> State:
        out = super().write_draft(s)
        draft = out["draft"]
        if out["problem"] or draft is None:
            return out
        figures = {f.name: f.value for f in draft.figures}
        formula = put_sign_right(draft.formula, draft.unit, figures)
        if formula == draft.formula:
            return out
        draft = draft.model_copy(update={"formula": formula})
        answer = write_out(calculate(formula, figures), draft.unit)
        entry = {**out["tries"][-1], "answer": answer, "form": draft.model_dump()}
        return {**out, "draft": draft, "answer": answer, "tries": [*out["tries"][:-1], entry]}
