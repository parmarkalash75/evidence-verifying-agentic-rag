"""What may be sent to the service, and what it sends back."""

import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

QUESTION_LENGTHS = (10, 500)


def tidy(question: str) -> str:
    question = " ".join(question.split())
    if not question.isprintable():
        raise ValueError("must not contain control characters")
    if "===" in question:  # the agent marks pages this way, so a question could fake a page
        raise ValueError("must not contain ===")
    if not re.search(r"[^\W\d_]{2}", question):
        raise ValueError("must contain words")
    if len(question) < QUESTION_LENGTHS[0]:
        raise ValueError(f"must be at least {QUESTION_LENGTHS[0]} characters")
    return question


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[str, Field(max_length=QUESTION_LENGTHS[1]), AfterValidator(tidy)] = Field(
        examples=["What was the percentage change in Apple's net sales from 2012 to 2013?"]
    )


class Source(BaseModel):
    page_id: str
    company: str
    report_year: int


class CitedFigure(BaseModel):
    name: str = Field(description="The figure's name in the formula: f1, f2, ...")
    meaning: str
    value: float
    quote: str
    quote_on_page: bool = Field(
        description="Plain code found this quote on the page word for word."
    )
    source: Source


class Step(BaseModel):
    search: int = Field(description="1 is the first search; there are at most 3.")
    step: Literal["draft", "figures", "evidence", "again"]
    problem: str = Field(description="Empty if this step had no objection.")


class Reply(BaseModel):
    request_id: str
    version: str = Field(
        description="agent3.1 is agent3 with one fix. The final test was agent3's."
    )
    status: Literal["answered", "needs_person"]
    question: str
    answer: str | None = Field(description="Null when the question is passed to a person.")
    reason: str | None = Field(description="Why it is passed to a person. Null when answered.")
    caution: str | None = Field(description="What to know before using the answer, if anything.")
    formula: str | None
    figures: list[CitedFigure]
    pages_read: list[Source] = Field(description="Pages in front of the model at the last try.")
    steps: list[Step]
    searches: int
    cost_usd: float
    seconds: float
    trace_id: str | None = Field(description="The Langfuse trace, if tracing is on.")


class Page(Source):
    text: str


class Company(BaseModel):
    company: str
    report_years: list[int]


class Health(BaseModel):
    status: Literal["ok", "unavailable"]
    pages: int
    version: str
