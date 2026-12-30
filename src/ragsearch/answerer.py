"""Ask the AI model a question about some report pages, and get one short answer back.

This is the "basic RAG" answer step: one call, no checking, no second try. Every simpler version
uses exactly this step, so versions differ only in the pages they were given.
"""

import time
from dataclasses import dataclass

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from .budget import Budget, cost

MODEL = "gpt-6-luna"
EFFORT = "medium"  # the model's own default
MAX_OUTPUT = 16_000  # tokens, thinking included; a longer answer is cut off
PAGES = 3

INSTRUCTIONS = """\
You answer questions about company annual reports, using only the report pages you are given.

- Give one number with its unit (such as 12.34%, $45.6 million or 1.52x), or yes or no.
- Do not round to fewer than three digits. Write a fall or a loss as a negative number, unless \
the question already asks for the size of a decrease.
- If the pages do not contain what is needed to answer, the answer is: I don't know."""


class Answer(BaseModel):
    working: str = Field(description="The figures used and the sum, in one or two sentences.")
    answer: str = Field(description="One number with its unit, or yes, or no, or: I don't know")
    source_pages: list[int] = Field(description="Numbers of the pages the figures came from.")


@dataclass(frozen=True)
class Reply:
    answer: str
    working: str
    source_pages: list[int]
    usage: dict
    usd: float
    seconds: float


def build_prompt(question: str, pages: list[str]) -> str:
    shown = "\n\n".join(f"=== Page {n} ===\n{text}" for n, text in enumerate(pages, 1))
    return f"{shown}\n\n=== Question ===\n{question}"


def read_usage(message) -> dict:
    """Token counts from the raw reply. Thinking tokens are already inside `output`."""
    u = message.usage_metadata
    details = u.get("input_token_details") or {}
    return {
        "input": u["input_tokens"],
        "output": u["output_tokens"],
        "cached": details.get("cache_read") or 0,
        "cache_write": details.get("cache_creation") or 0,
    }


class Answerer:
    def __init__(self, budget: Budget, model: str = MODEL):
        self.budget, self.model = budget, model
        # The network adds the real key. The library only refuses to start without some text here.
        chat = ChatOpenAI(
            model=model, api_key="added-by-the-network", use_responses_api=True, store=False,
            reasoning={"effort": EFFORT}, max_tokens=MAX_OUTPUT, timeout=300, max_retries=4,
        )  # fmt: skip
        self.chat = chat.with_structured_output(
            Answer, method="json_schema", strict=True, include_raw=True
        )

    def ask(self, question: str, pages: list[str], purpose: str) -> Reply:
        prompt = build_prompt(question, pages)
        # One token per two characters is far more than real text uses, so this is a safe ceiling.
        most = cost(self.model, input=len(INSTRUCTIONS + prompt) // 2 + 1000, output=MAX_OUTPUT)
        self.budget.hold(most)
        start = time.time()
        try:
            result = self.chat.invoke([("system", INSTRUCTIONS), ("human", prompt)])
            usage = read_usage(result["raw"])
            usd = self.budget.record(self.model, purpose, usage)
        finally:
            self.budget.release(most)
        got = result["parsed"]
        if got is None:  # paid for, but not in the agreed form: kept, and scored as unreadable
            text = f"[no usable answer] {result['parsing_error']}"[:300]
            return Reply(text, "", [], usage, usd, time.time() - start)
        return Reply(got.answer, got.working, got.source_pages, usage, usd, time.time() - start)
