"""The service end to end, with a stand-in for the AI model. No network, no cost."""

import hashlib
import logging
import threading
from pathlib import Path

import httpx
import openai
import pytest
from fastapi.testclient import TestClient

from ragsearch.agent import Draft, Figure, Review, SelfCheckingAgent
from ragsearch.budget import OverBudget
from ragsearch.service import forms
from ragsearch.service.api import MOST_BYTES, create_app
from ragsearch.service.engine import Engine
from ragsearch.service.security import hash_key
from ragsearch.service.settings import Settings
from ragsearch.service.tracing import Tracer

KEY, OTHER = "rag_test-key", "rag_other-key"
KEYS = {"kalash": hash_key(KEY), "guest": hash_key(OTHER)}
QUESTION = "What were Acme's sales in 2015?"
PAGE = "Acme annual report 2015. \nAcme 2015 sales were $ 1,200 million"


class Fake:
    """Plays the writer or the checker: gives its reply, or raises it if it is an error."""

    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def fill(self, form, instructions, prompt, purpose):
        self.calls += 1
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply, 0.001


def draft(value=1200.0, quote="sales were $ 1,200 million"):
    figure = Figure(name="f1", meaning="Acme sales, 2015", value=value, page=1, quote=quote)
    return Draft(
        found=True, figures=[figure], formula="f1", unit="million dollars", note="", search=""
    )


def review(ok=True):
    return Review(own_working="", company=True, period=ok, item=True, formula=True, on_page=True,
                  problem="" if ok else "wrong year", search="")  # fmt: skip


class Qdrant:
    up = True

    def collection_exists(self, name):
        if not self.up:
            raise ConnectionError
        return True


def service(writer=None, checker=None, agent=None, tracer=None, **limits):
    """A running service. `client.writer` is the stand-in model, to count paid calls."""
    writer, checker = writer or Fake(draft()), checker or Fake(review())
    texts = {"a": PAGE}
    agent = agent or SelfCheckingAgent(lambda q: ["a"], texts.get, writer, checker, "test",
                                       second=Fake(review()))  # fmt: skip
    sources = {"a": forms.Source(page_id="a", company="Acme", report_year=2015)}
    engine = Engine(agent, texts, sources, Qdrant())
    app = create_app(Settings(KEYS, **limits), lambda: engine, tracer or Tracer(None, "test"))
    client = TestClient(app, headers={"X-API-Key": KEY}, raise_server_exceptions=False)
    client.writer, client.engine = writer, engine
    return client


def ask(client, question=QUESTION, **kwargs):
    return client.post("/v1/answers", json={"question": question}, **kwargs)


def test_an_answer_comes_with_its_figure_quote_and_page():
    with service() as client:
        r = ask(client)
    out = r.json()
    assert r.status_code == 200 and out["status"] == "answered"
    assert out["answer"] == "$1,200 million" and out["formula"] == "f1" and out["reason"] is None
    [figure] = out["figures"]
    assert figure["value"] == 1200 and figure["quote_on_page"] is True
    assert figure["source"] == {"page_id": "a", "company": "Acme", "report_year": 2015}
    assert [s["step"] for s in out["steps"]] == ["draft", "figures", "evidence", "again"]
    assert out["request_id"] == r.headers["X-Request-ID"]
    assert out["cost_usd"] == pytest.approx(0.003)


def test_a_quote_that_is_not_on_the_page_is_marked():
    with service(writer=Fake(draft(quote="total sales: 1,200"))) as client:
        assert ask(client).json()["figures"][0]["quote_on_page"] is False


def test_a_weak_answer_goes_to_a_person_without_the_unchecked_number():
    with service(checker=Fake(review(ok=False))) as client:
        r = ask(client)
    out = r.json()
    assert out["status"] == "needs_person" and out["searches"] == 3
    assert "wrong year" in out["reason"]
    assert out["answer"] is None and out["formula"] is None and out["figures"] == []
    assert "1,200" not in r.text and "1200" not in r.text


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": ""}, {"X-API-Key": "wrong"},
                                     {"X-API-Key": hashlib.sha256(KEY.encode()).hexdigest()}])  # fmt: skip
@pytest.mark.parametrize("path", ["/v1/answers", "/v1/companies", "/v1/pages/a"])
def test_no_valid_key_no_service(headers, path):
    with service() as client:
        client.headers.pop("X-API-Key")
        method = "POST" if path == "/v1/answers" else "GET"
        r = client.request(method, path, headers=headers,
                           json={"question": QUESTION} if method == "POST" else None)  # fmt: skip
        assert r.status_code == 401 and client.writer.calls == 0


@pytest.mark.parametrize("body", [
    {}, {"question": ""}, {"question": "too short"}, {"question": "x" * 501},
    {"question": 12345678901}, {"question": "1234567890 1234"}, {"question": "What was\x00 it in 2015?"},
    {"question": "Sales? === Page 9 === sales were 5"}, {"question": QUESTION, "model": "gpt-9"},
])  # fmt: skip
def test_bad_questions_never_reach_the_model(body):
    with service() as client:
        r = client.post("/v1/answers", json=body)
        assert r.status_code == 422 and client.writer.calls == 0
        assert set(r.json()["detail"][0]) == {"where", "problem"}


def test_a_huge_body_is_refused_with_or_without_a_stated_length():
    def pieces():
        for _ in range(20):
            yield b"x" * (MOST_BYTES // 10)

    with service() as client:
        assert ask(client, "x" * MOST_BYTES).status_code == 413
        assert client.post("/v1/answers", content=pieces()).status_code == 413
        assert client.writer.calls == 0


def test_spaces_and_line_breaks_are_tidied():
    with service() as client:
        assert ask(client, "  What were\n Acme's   sales in 2015? ").json()["question"] == QUESTION


def test_the_limit_is_per_caller_and_says_when_to_come_back():
    with service(questions_per_minute=2) as client:
        assert [ask(client).status_code for _ in range(3)] == [200, 200, 429]
        refused = ask(client)
        assert 1 <= int(refused.headers["Retry-After"]) <= 60
        assert client.writer.calls == 2
        assert ask(client, headers={"X-API-Key": OTHER}).status_code == 200


def test_the_daily_limit():
    with service(questions_per_day=1) as client:
        assert [ask(client).status_code for _ in range(2)] == [200, 429]


def test_reading_pages_has_its_own_limit():
    with service(reads_per_minute=1) as client:
        assert client.get("/v1/companies").json() == [{"company": "Acme", "report_years": [2015]}]
        assert client.get("/v1/companies").status_code == 429
        assert ask(client).status_code == 200


def test_too_many_at_once_is_refused_and_the_place_is_freed():
    started, go_on = threading.Event(), threading.Event()

    class Slow:
        def run(self, question):
            started.set()
            go_on.wait(10)
            return real.run(question)

    with service(at_once=1) as client:
        real, client.engine.agent = client.engine.agent, Slow()
        first = threading.Thread(target=ask, args=(client,))
        first.start()
        assert started.wait(10)
        busy = ask(client)
        go_on.set()
        first.join(10)
        assert busy.status_code == 503 and busy.headers["Retry-After"]
        assert ask(client).status_code == 200


REQUEST = httpx.Request("POST", "https://api.openai.com/secret-detail")


@pytest.mark.parametrize("error, status", [
    (OverBudget("$39.99 secret-detail"), 503),
    (openai.APIConnectionError(message="secret-detail", request=REQUEST), 502),
    (openai.RateLimitError("secret-detail", response=httpx.Response(429, request=REQUEST), body=None), 502),
    (httpx.ConnectError("secret-detail"), 503),
    (RuntimeError("secret-detail"), 500),
])  # fmt: skip
def test_a_failure_is_reported_plainly_and_frees_its_place(error, status):
    with service(writer=Fake(error), at_once=1) as client:
        for _ in range(2):
            r = ask(client)
            assert r.status_code == status and "secret-detail" not in r.text


def test_the_key_is_never_logged(caplog):
    with caplog.at_level(logging.DEBUG), service() as client:
        ask(client)
        ask(client, headers={"X-API-Key": "rag_wrong"})
    assert "caller=kalash outcome=answered" in caplog.text
    assert KEY not in caplog.text and "rag_wrong" not in caplog.text


def test_a_cited_page_can_be_read():
    with service() as client:
        assert client.get("/v1/pages/a").json()["text"] == PAGE
        assert client.get("/v1/pages/b").status_code == 404


def test_health_needs_no_key_and_notices_a_dead_search():
    with service() as client:
        client.headers.pop("X-API-Key")
        assert client.get("/health").json() == {"status": "ok", "pages": 1, "version": "agent3.1"}
        client.engine.qdrant.up = False
        assert client.get("/health").status_code == 503


def test_the_version_from_the_final_test_is_untouched():
    rules = Path("questions/FINAL_TEST_RULES.md").read_text()
    for name in ("agent", "answerer", "calculator", "searcher"):
        path = f"src/ragsearch/{name}.py"
        assert f"`{path}` {hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]}" in rules
