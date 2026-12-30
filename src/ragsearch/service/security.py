"""Who may ask, how often, and how much they may send."""

import hashlib
import hmac
import math
import threading
import time
from collections import deque

from starlette.types import ASGIApp, Message, Receive, Scope, Send


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def who_is(key: str, key_hashes: dict[str, str]) -> str | None:
    """The caller's name, or None. Every hash is compared, so timing gives nothing away."""
    given, name = hash_key(key), None
    for candidate, digest in key_hashes.items():
        if hmac.compare_digest(given, digest):
            name = candidate
    return name


class RateLimiter:
    """At most `most` requests per caller in any `seconds`-long window. Kept in memory."""

    def __init__(self, most: int, seconds: float, clock=time.monotonic):
        self.most, self.seconds, self.clock = most, seconds, clock
        self._times: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def wait(self, caller: str) -> int:
        """0 if the request may go ahead (it is then counted), else whole seconds to wait."""
        now = self.clock()
        with self._lock:
            times = self._times.setdefault(caller, deque())
            while times and now - times[0] >= self.seconds:
                times.popleft()
            if len(times) >= self.most:
                return max(1, math.ceil(times[0] + self.seconds - now))
            times.append(now)
            return 0


class BodyLimit:
    """Refuses a request body over `most` bytes, before anything tries to read it as JSON."""

    def __init__(self, app: ASGIApp, most: int):
        self.app, self.most = app, most

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        parts, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            parts.append(message.get("body", b""))
            size += len(parts[-1])
            more = message.get("more_body", False)
            if size > self.most:
                return await self._refuse(send)
        body = b"".join(parts)
        sent = False

        async def replay() -> Message:
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        return await self.app(scope, replay, send)

    async def _refuse(self, send: Send) -> None:
        body = b'{"detail":"The request is too large."}'
        headers = [(b"content-type", b"application/json"), (b"content-length", b"%d" % len(body)),
                   (b"connection", b"close")]  # fmt: skip
        await send({"type": "http.response.start", "status": 413, "headers": headers})
        await send({"type": "http.response.body", "body": body})
