"""Request dependencies: who is calling, and what they may do."""

from __future__ import annotations

from typing import Callable

from fastapi import Request

from .db import Unauthorized
from .who import Who, who_of

COOKIE = "kts"
CSRF_HEADER = "x-katori"


def raw_token(request: Request) -> str | None:
    h = request.headers.get("authorization") or ""
    return h[7:].strip() if h.lower().startswith("bearer ") else request.cookies.get(COOKIE)


def caller(request: Request) -> Who | None:
    cached = getattr(request.state, "who", None)
    if cached is None:
        token = request.app.state.auth.check(raw_token(request))
        request.state.token = token
        cached = request.state.who = who_of(token) if token else None
    return cached


def need(scope: str) -> Callable[[Request], Who]:
    def dep(request: Request) -> Who:
        who = caller(request)
        if who is None:
            raise Unauthorized("Sign in first.")
        who.need(scope)
        return who
    return dep


reader, analyser, full, session = need("read"), need("analyse"), need("full"), need("session")
