"""Count what the AI model costs, and stop before the project limit is reached."""

import csv
import threading
from datetime import UTC, datetime
from pathlib import Path

LIMIT = 40.00  # US dollars for the whole project, approved by Kalash on 29 December 2026
# US dollars per million tokens, from OpenAI's model page, read on 30 December 2026.
PRICES = {
    "gpt-6-luna": {"input": 0.10, "cached": 0.01, "cache_write": 0.125, "output": 0.50},
    "gpt-6.2-sol": {"input": 2.00, "cached": 0.10, "cache_write": 2.50, "output": 10.00},
}
LEDGER = Path("results/spending.csv")
FIELDS = [
    "time_utc",
    "model",
    "purpose",
    "calls",
    "input",
    "cached",
    "cache_write",
    "output",
    "usd",
]


class OverBudget(RuntimeError):
    """The next call could take the project past its limit."""


def cost(model: str, input: int, output: int, cached: int = 0, cache_write: int = 0) -> float:
    """`input` is every input token; cached and cache_write are the parts priced differently."""
    p = PRICES[model]
    plain = input - cached - cache_write
    return (
        plain * p["input"] + cached * p["cached"] + cache_write * p["cache_write"]
        + output * p["output"]
    ) / 1e6  # fmt: skip


class Budget:
    """Adds one ledger row per call. Before each call it sets aside the most that call could cost."""

    def __init__(self, ledger: Path = LEDGER, limit: float = LIMIT):
        self.ledger, self.limit = ledger, limit
        self._lock = threading.Lock()
        self._held = 0.0
        if not ledger.exists():
            ledger.parent.mkdir(parents=True, exist_ok=True)
            ledger.write_text(",".join(FIELDS) + "\n")

    @property
    def spent(self) -> float:
        """Read from the ledger every time, so runs going on side by side see each other."""
        with self.ledger.open() as f:
            return sum(float(row["usd"]) for row in csv.DictReader(f))

    def hold(self, most: float) -> None:
        with self._lock:
            if self.spent + self._held + most > self.limit:
                raise OverBudget(f"${self.spent:.4f} spent of ${self.limit:.2f}; stopping.")
            self._held += most

    def release(self, held: float) -> None:
        with self._lock:
            self._held -= held

    def record(self, model: str, purpose: str, usage: dict, calls: int = 1) -> float:
        usd = cost(model, **usage)
        row = [f"{datetime.now(UTC):%Y-%m-%d %H:%M:%S}", model, purpose, calls]
        row += [usage.get(k, 0) for k in ("input", "cached", "cache_write", "output")]
        with self._lock, self.ledger.open("a", newline="") as f:
            csv.writer(f).writerow([*row, f"{usd:.8f}"])
        return usd
