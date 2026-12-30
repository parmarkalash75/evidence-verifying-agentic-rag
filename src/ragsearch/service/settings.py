"""Everything that can be set from outside, read once from environment variables."""

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path


class BadSettings(ValueError):
    """The service refuses to start rather than run unprotected or half set up."""


@dataclass(frozen=True)
class Settings:
    key_hashes: dict[str, str] = field(repr=False)  # name of the caller -> SHA-256 of their key
    questions_per_minute: int = 10
    questions_per_day: int = 200
    reads_per_minute: int = 120
    at_once: int = 4  # questions being answered at the same time
    budget_limit: float = 40.0  # US dollars, counted over the whole ledger
    ledger: Path = Path("results/spending.csv")
    qdrant_url: str = "http://127.0.0.1:6333"
    openai_key: str = field(default="", repr=False)  # empty: something on the network adds it


def read_key_hashes(text: str) -> dict[str, str]:
    """`name:hash,name:hash` as printed by scripts/make_api_key.py."""
    keys = {}
    for entry in filter(None, (e.strip() for e in text.split(","))):
        name, _, digest = entry.partition(":")
        if not re.fullmatch(r"[\w-]{1,40}", name) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise BadSettings("API_KEY_HASHES must look like name:64-hex-digits,name:...")
        if name in keys:
            raise BadSettings(f"API_KEY_HASHES names {name!r} twice")
        keys[name] = digest
    if not keys:
        raise BadSettings("API_KEY_HASHES is empty. Make a key with scripts/make_api_key.py.")
    return keys


def _positive(env: Mapping[str, str], name: str, default, kind):
    try:
        value = kind(env.get(name) or default)
    except ValueError:
        raise BadSettings(f"{name} must be a number") from None
    if not 0 < value < float("inf"):
        raise BadSettings(f"{name} must be above zero")
    return value


def from_environment(env: Mapping[str, str] = os.environ) -> Settings:
    return Settings(
        key_hashes=read_key_hashes(env.get("API_KEY_HASHES", "")),
        questions_per_minute=_positive(env, "QUESTIONS_PER_MINUTE", 10, int),
        questions_per_day=_positive(env, "QUESTIONS_PER_DAY", 200, int),
        reads_per_minute=_positive(env, "READS_PER_MINUTE", 120, int),
        at_once=_positive(env, "QUESTIONS_AT_ONCE", 4, int),
        budget_limit=_positive(env, "BUDGET_LIMIT_USD", 40.0, float),
        ledger=Path(env.get("LEDGER") or "results/spending.csv"),
        qdrant_url=env.get("QDRANT_URL") or "http://127.0.0.1:6333",
        openai_key=env.get("OPENAI_API_KEY", ""),
    )
