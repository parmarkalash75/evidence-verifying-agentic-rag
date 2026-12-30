"""The service's separate parts: settings, limits, the real key, and tracing."""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import openai
import pytest
from langfuse import Langfuse
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from test_service import QUESTION, ask, service

from ragsearch.agent import Draft, Model
from ragsearch.budget import Budget
from ragsearch.service.engine import connect
from ragsearch.service.security import RateLimiter, hash_key, who_is
from ragsearch.service.settings import BadSettings, from_environment
from ragsearch.service.tracing import Tracer, client_from_environment

GOOD = {"API_KEY_HASHES": f"kalash:{hash_key('k')}, guest:{hash_key('g')}"}


def test_settings_from_the_environment():
    s = from_environment({**GOOD, "QUESTIONS_PER_MINUTE": "3", "OPENAI_API_KEY": "sk-secret"})
    assert s.questions_per_minute == 3 and s.budget_limit == 40 and len(s.key_hashes) == 2
    assert "sk-secret" not in repr(s) and hash_key("k") not in repr(s)


@pytest.mark.parametrize("env", [
    {}, {"API_KEY_HASHES": " , "}, {"API_KEY_HASHES": "kalash:my-plain-key"},
    {"API_KEY_HASHES": hash_key("k")}, {"API_KEY_HASHES": f"a:{hash_key('k')},a:{hash_key('g')}"},
    {**GOOD, "QUESTIONS_PER_DAY": "0"}, {**GOOD, "BUDGET_LIMIT_USD": "nan"},
    {**GOOD, "BUDGET_LIMIT_USD": "lots"}, {**GOOD, "QUESTIONS_AT_ONCE": "-1"},
])  # fmt: skip
def test_it_refuses_to_start_unprotected_or_half_set_up(env):
    with pytest.raises(BadSettings):
        from_environment(env)


def test_keys_are_recognised_by_their_hash():
    hashes = {"kalash": hash_key("k"), "guest": hash_key("g")}
    assert who_is("g", hashes) == "guest"
    assert who_is("x", hashes) is None and who_is("clé", hashes) is None


def test_the_limit_window_slides():
    now = [0.0]
    limiter = RateLimiter(2, 60, clock=lambda: now[0])
    assert limiter.wait("a") == 0
    now[0] = 30
    assert limiter.wait("a") == 0 and limiter.wait("a") == 30
    now[0] = 60  # the first has left the window; the refused try was not counted
    assert limiter.wait("a") == 0 and limiter.wait("a") == 30


def test_the_real_openai_key_is_sent(monkeypatch, tmp_path):
    """Against a small local server that plays OpenAI and refuses the key."""
    seen = []

    class OpenAI(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append(self.headers["Authorization"])
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(401)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), OpenAI)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("OPENAI_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    model = connect(Model(Budget(tmp_path / "ledger.csv")), "sk-real")
    with pytest.raises(openai.AuthenticationError):
        model.fill(Draft, "rules", "prompt", "test")
    server.shutdown()
    assert seen == ["Bearer sk-real"]


def test_tracing_is_off_without_keys():
    assert client_from_environment({}) is None
    with service() as client:
        assert ask(client).json()["trace_id"] is None


def test_every_step_is_traced_under_one_trace():
    kept = InMemorySpanExporter()
    langfuse = Langfuse(public_key="pk-test", secret_key="sk-test", span_exporter=kept,
                        base_url="http://127.0.0.1:9")  # fmt: skip
    with service(tracer=Tracer(langfuse, "agent3")) as client:
        out = ask(client).json()
        langfuse.flush()
    spans = kept.get_finished_spans()
    assert {"answer", "search", "write_draft", "check_figures", "check_evidence",
            "check_again"} <= {s.name for s in spans}  # fmt: skip
    assert {f"{s.context.trace_id:032x}" for s in spans} == {out["trace_id"]}
    [top] = [s for s in spans if s.name == "answer"]
    assert QUESTION in str(dict(top.attributes)) and "kalash" in str(dict(top.attributes))
