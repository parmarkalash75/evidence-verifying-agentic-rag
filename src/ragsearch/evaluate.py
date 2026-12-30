"""Score a search: how high did the right page come?"""

import numpy as np
import pandas as pd

MISSING = 999


def rank_of(page: str, results: list[str]) -> int:
    return results.index(page) + 1 if page in results else MISSING


def top(ranks: np.ndarray, k: int) -> float:
    """Percentage of questions whose right page was in the first k results."""
    return float((ranks <= k).mean() * 100)


def mrr(ranks: np.ndarray) -> float:
    return float(np.where(ranks < MISSING, 1 / ranks, 0).mean())


def interval(values: np.ndarray, repeats: int = 5000, seed: int = 1) -> tuple[float, float]:
    """95% range for a mean, in percentage points, by resampling the questions (bootstrap)."""
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(values), (repeats, len(values)))
    low, high = np.percentile(values[picks].mean(axis=1) * 100, [2.5, 97.5])
    return float(low), float(high)


def gain(new: np.ndarray, old: np.ndarray, k: int = 3) -> tuple[float, float, float]:
    """Change in top-k on the same questions, with its 95% range."""
    difference = (new <= k).astype(float) - (old <= k).astype(float)
    return float(difference.mean() * 100), *interval(difference)


def _page_draws(columns: dict, pages, repeats: int, seed: int):
    """Totals per column (and the question count) for each redraw of whole pages."""
    table = pd.DataFrame({**columns, "count": 1.0, "page": list(pages)})
    groups = table.groupby("page").sum().to_numpy(dtype=float)
    rng = np.random.default_rng(seed)
    n = len(groups)
    return np.array([groups[rng.integers(0, n, n)].sum(axis=0) for _ in range(repeats)])


def page_interval(values, pages, repeats: int = 5000, seed: int = 1) -> tuple[float, float]:
    """95% range for a mean, in percentage points, redrawing whole pages with all their questions.

    Questions on one page tend to be right or wrong together, so this is the honest range
    whenever several questions share a page.
    """
    total, count = _page_draws({"v": np.asarray(values, dtype=float)}, pages, repeats, seed).T
    low, high = np.percentile(total / count * 100, [2.5, 97.5])
    return float(low), float(high)


def page_relative_change(new, old, pages, repeats: int = 5000, seed: int = 1):
    """Change in the number of wrong answers, in percent of the old number, with its 95% range.

    `new` and `old` mark the wrong answers of two versions on the same questions, in the same order.
    """
    new, old = np.asarray(new, dtype=float), np.asarray(old, dtype=float)
    a, b, _ = _page_draws({"new": new, "old": old}, pages, repeats, seed).T
    if (b == 0).any():
        raise ValueError("Too few wrong answers in the old version for a relative change.")
    low, high = np.percentile((a / b - 1) * 100, [2.5, 97.5])
    return float((new.sum() / old.sum() - 1) * 100), float(low), float(high)
