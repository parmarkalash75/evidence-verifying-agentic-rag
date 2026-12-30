from types import SimpleNamespace

from ragsearch.answerer import Answer, Answerer, build_prompt
from ragsearch.budget import Budget


class FakeChat:
    def __init__(self, parsed):
        self.parsed = parsed

    def invoke(self, messages):
        usage = {"input_tokens": 1000, "output_tokens": 100,
                 "input_token_details": {"cache_read": 0, "cache_creation": 900}}  # fmt: skip
        raw = SimpleNamespace(usage_metadata=usage)
        return {"raw": raw, "parsed": self.parsed, "parsing_error": "cut off"}


def ask(tmp_path, parsed):
    budget = Budget(tmp_path / "spending.csv")
    answerer = Answerer(budget)
    answerer.chat = FakeChat(parsed)
    return answerer.ask("What was sales growth?", ["page one"], "test"), budget


def test_a_reply_is_priced_and_recorded(tmp_path):
    reply, budget = ask(tmp_path, Answer(working="sum", answer="5%", source_pages=[1]))
    assert reply.answer == "5%"
    assert abs(reply.usd - (100 * 0.10 + 900 * 0.125 + 100 * 0.50) / 1e6) < 1e-12
    assert budget.spent == reply.usd and abs(budget._held) < 1e-12


def test_an_unusable_reply_is_still_paid_for_and_kept(tmp_path):
    reply, budget = ask(tmp_path, None)
    assert reply.answer.startswith("[no usable answer]")
    assert budget.spent > 0


def test_pages_are_numbered_for_citing():
    prompt = build_prompt("Why?", ["first", "second"])
    assert "=== Page 2 ===\nsecond" in prompt and prompt.endswith("Why?")
