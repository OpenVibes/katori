"""Turns bad write requests away before their bodies are read: sign-in, the header for cookie writes
(`X-Katori: 1`), and body size caps."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from .deps import CSRF_HEADER, raw_token

KB, MB = 1 << 10, 1 << 20
PHOTO_CAP = 15 * MB
OPEN = ("/api/v1/auth/login", "/api/v1/auth/register", "/api/v1/auth/sso/connect", "/api/v1/auth/sso/finish")
WRITES = ("POST", "PUT", "PATCH", "DELETE")


class Guard:
    def __init__(self, app: ASGIApp, fastapi_app) -> None:  # type: ignore[no-untyped-def]
        self.app, self.fastapi_app = app, fastapi_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] in WRITES and scope["path"].startswith(("/api/v1/", "/mcp")):
            no = self.refuse(Request(scope))
            if no:
                await no(scope, receive, send)
                return
        await self.app(scope, receive, send)

    def refuse(self, r: Request) -> JSONResponse | None:
        def say(status: int, detail: str) -> JSONResponse:
            return JSONResponse({"detail": detail}, status_code=status, headers={"Connection": "close"})

        path = r.url.path
        if path not in OPEN and not path.startswith("/mcp"):
            if not self.fastapi_app.state.auth.check(raw_token(r)):
                return say(401, "Sign in first.")
            if not r.headers.get("authorization", "").lower().startswith("bearer ") and r.headers.get(CSRF_HEADER) != "1":
                return say(403, "Missing the X-Katori: 1 header.")
        photo = path == "/api/v1/meals" and r.headers.get("content-type", "").lower().startswith("multipart/")
        length = r.headers.get("content-length")
        if length is None and r.headers.get("transfer-encoding"):
            return say(411, "Send a Content-Length.")
        if length is not None and (not (length.isascii() and length.isdigit()) or int(length) > (PHOTO_CAP + 64 * KB if photo else 256 * KB)):
            return say(413, "This photo is over 15 MB." if photo else "That's larger than 256 KB.")
        return None
