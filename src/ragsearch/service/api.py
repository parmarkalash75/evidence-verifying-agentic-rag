"""The web service. Start it with: uvicorn ragsearch.service.api:start --factory"""

import logging
import os
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Annotated

import httpx
import openai
from fastapi import Depends, FastAPI, HTTPException, Path, Request, Response, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from qdrant_client.http.exceptions import ApiException

from ..budget import OverBudget
from . import forms
from .engine import VERSION, Engine, build
from .security import BodyLimit, RateLimiter, who_is
from .settings import Settings, from_environment
from .tracing import Tracer, client_from_environment

log = logging.getLogger("ragsearch.service")
MOST_BYTES = 8_000  # a 500-character question fits easily, whatever the alphabet
API_KEY = APIKeyHeader(name="X-API-Key", auto_error=False)


def create_app(settings: Settings, make_engine: Callable[[], Engine], tracer: Tracer) -> FastAPI:
    @asynccontextmanager
    async def life(app: FastAPI):
        app.state.engine = make_engine()
        yield
        tracer.close()

    app = FastAPI(
        title="Self-checking answers from company annual reports", version=VERSION, lifespan=life,
        description="Every figure comes with its page and quote. When the evidence is weak, the "
        "question goes to a person with the reason, instead of a guess.",
    )  # fmt: skip
    app.add_middleware(BodyLimit, most=MOST_BYTES)
    per_minute = RateLimiter(settings.questions_per_minute, 60)
    per_day = RateLimiter(settings.questions_per_day, 24 * 60 * 60)
    reads = RateLimiter(settings.reads_per_minute, 60)
    slots = threading.BoundedSemaphore(settings.at_once)

    def caller(key: Annotated[str | None, Security(API_KEY)]) -> str:
        name = who_is(key, settings.key_hashes) if key else None
        if name is None:
            raise HTTPException(
                401, "A valid X-API-Key header is needed.", {"WWW-Authenticate": "ApiKey"}
            )
        return name

    def enforce(limiter: RateLimiter, name: str, limit: str) -> None:
        if wait := limiter.wait(name):
            raise HTTPException(429, f"Limit reached: {limit}.", {"Retry-After": str(wait)})

    def may_read(name: Annotated[str, Depends(caller)]) -> str:
        enforce(reads, name, f"{settings.reads_per_minute} requests a minute")
        return name

    def may_ask(name: Annotated[str, Depends(caller)]) -> str:
        enforce(per_minute, name, f"{settings.questions_per_minute} questions a minute")
        enforce(per_day, name, f"{settings.questions_per_day} questions a day")
        return name

    def engine(request: Request) -> Engine:
        return request.app.state.engine

    Ready = Annotated[Engine, Depends(engine)]

    @app.exception_handler(RequestValidationError)
    async def bad_request(request: Request, bad: RequestValidationError):
        """Says what is wrong without sending the input back."""
        problems = [
            {"where": ".".join(map(str, e["loc"])), "problem": e["msg"]} for e in bad.errors()
        ]
        return JSONResponse({"detail": problems}, 422)

    @app.post("/v1/answers", tags=["answers"])
    def ask(
        body: forms.Ask, response: Response, name: Annotated[str, Depends(may_ask)], ready: Ready
    ) -> forms.Reply:
        """Answer one question, or say why a person should. Usually takes 5 to 20 seconds."""
        request_id, start = uuid.uuid4().hex, time.time()
        response.headers["X-Request-ID"] = request_id
        outcome = "failed"
        if not slots.acquire(blocking=False):
            raise HTTPException(503, "Busy with other questions.", {"Retry-After": "10"})
        try:
            out, trace_id = tracer.run(ready.agent.run, body.question, name, request_id)
            reply = ready.reply(body.question, out, request_id, trace_id)
            outcome = reply.status
            return reply
        except OverBudget:
            outcome = "over budget"
            raise HTTPException(503, "The spending limit has been reached.") from None
        except openai.OpenAIError as problem:
            outcome = type(problem).__name__
            raise HTTPException(502, "The AI model could not be reached.") from None
        except (ApiException, httpx.HTTPError) as problem:
            outcome = type(problem).__name__
            raise HTTPException(503, "The page search could not be reached.") from None
        finally:
            slots.release()
            log.info("request=%s caller=%s outcome=%s seconds=%.1f",
                     request_id, name, outcome, time.time() - start)  # fmt: skip

    @app.get("/v1/pages/{page_id}", tags=["pages"], dependencies=[Depends(may_read)])
    def page(page_id: Annotated[str, Path(max_length=100)], ready: Ready) -> forms.Page:
        """The full text of a cited page, so a person can check it."""
        if page_id not in ready.sources:
            raise HTTPException(404, "No such page.")
        return forms.Page(**ready.sources[page_id].model_dump(), text=ready.texts[page_id])

    @app.get("/v1/companies", tags=["pages"], dependencies=[Depends(may_read)])
    def companies(ready: Ready) -> list[forms.Company]:
        """Which companies and report years can be asked about."""
        return ready.companies()

    @app.get("/health", tags=["service"])
    def health(response: Response, ready: Ready) -> forms.Health:
        """No key needed. 503 if the page search is down. It does not test the AI model."""
        ok = ready.healthy()
        response.status_code = 200 if ok else 503
        return forms.Health(
            status="ok" if ok else "unavailable", pages=len(ready.texts), version=VERSION
        )

    return app


def start() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for chatty in ("httpx", "httpx2"):
        logging.getLogger(chatty).setLevel(logging.WARNING)
    settings = from_environment()
    tracer = Tracer(client_from_environment(os.environ), VERSION)
    log.info("tracing is %s", "on" if tracer.client else "off")
    return create_app(settings, lambda: build(settings), tracer)
