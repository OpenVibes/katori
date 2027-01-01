"""The FastAPI app: REST under /api/v1, the web app at /app/, a landing page at /, MCP at /mcp."""

from __future__ import annotations

import asyncio
import logging
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Mount, Route

from . import __version__, access, people_routes
from .auth import Auth
from .config import Settings
from .core import Core
from .db import DB, AppError
from .deps import COOKIE
from .gate import Gate
from .guard import Guard
from .mcp_tools import create_mcp
from .routes import router
from .routes_auth import person, router as auth_router, single_sign_on
from .routes_meals import router as meals_router
from .shapes import sentence
from .tables import FoodFileError, load
from .worker import Workers

log = logging.getLogger("katori")
WEB = Path(__file__).parent / "web"
HTML_CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
PLACEHOLDER = """<!doctype html><meta charset="utf-8"><title>Katori</title>
<body style="background:#131718;color:#EEF2F1;font:16px system-ui;margin:12vh auto;max-width:34rem;padding:0 1rem">
<h1>Katori</h1><p>The web app isn't in this build. The API is at <a style="color:#E8588A" href="/api/docs">/api/docs</a>.</p>"""


class Site(StaticFiles):
    def __init__(self, directory: Path, spa: bool = False) -> None:
        super().__init__(directory=directory, html=True, check_dir=False)
        self.root, self.spa = Path(directory), spa

    async def get_response(self, path: str, scope):  # type: ignore[no-untyped-def]
        if not (self.root / "index.html").is_file():
            return HTMLResponse(PLACEHOLDER)
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as e:
            if e.status_code == 404 and self.spa and "." not in path.rsplit("/", 1)[-1]:
                return await super().get_response("index.html", scope)
            raise


def _load_foods(core: Core) -> None:
    """A mistake in the food files must not cost a running server its foods; a new one can't start without any."""
    try:
        if load(core.db, core.settings.food_dir):
            log.info("The food tables were read again")
    except FoodFileError as e:
        if not core.db.val("SELECT COUNT(*) FROM foods WHERE kind IN ('table','dish')", default=0):
            raise
        log.error("The food tables weren't read, the old ones stay: %s", e)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.data.mkdir(parents=True, exist_ok=True)
    db = DB(settings.data / "katori.sqlite")
    core = Core(settings, db)
    _load_foods(core)
    auth = Auth(db, settings.session_days, core.clock.iso, core.new_links, settings.registration)
    managers, mcp_asgi = create_mcp(core, auth)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        core.bus.bind(asyncio.get_running_loop())
        workers = Workers(core)
        if settings.run_background:
            workers.start()
        try:
            async with AsyncExitStack() as stack:
                for m in managers:
                    await stack.enter_async_context(m.run())
                yield
        finally:
            await asyncio.to_thread(workers.stop)

    app = FastAPI(title="Katori", version=__version__, docs_url="/api/docs", redoc_url=None,
                  openapi_url="/api/openapi.json", lifespan=lifespan)
    app.state.settings, app.state.core, app.state.auth, app.state.db = settings, core, auth, db
    people = app.state.people = auth.people
    app.state.sso = single_sign_on(app)
    app.include_router(auth_router)
    app.include_router(people_routes.router(people, person, auth.set_password))
    app.include_router(app.state.sso.router())
    app.include_router(meals_router)
    app.include_router(router)

    for path in ("/mcp", "/mcp/"):
        app.router.routes.append(Route(path, endpoint=mcp_asgi, methods=["GET", "POST", "DELETE"], include_in_schema=False))

    @app.exception_handler(AppError)
    async def _err(_: Request, e: AppError) -> JSONResponse:
        headers = {"Retry-After": str(e.retry_after)} if e.retry_after else None
        return JSONResponse({"detail": e.detail} | ({"code": e.code} if e.code else {}), status_code=e.status, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def _invalid(_: Request, e: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": sentence(e.errors())}, status_code=422)

    @app.exception_handler(UnicodeEncodeError)
    async def _broken_text(_: Request, e: UnicodeEncodeError) -> JSONResponse:
        """Half of a character ("\\ud800") passes as JSON, but can be neither hashed nor stored."""
        return JSONResponse({"detail": "This text has broken characters."}, status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, e: StarletteHTTPException) -> JSONResponse:
        return JSONResponse({"detail": e.detail if isinstance(e.detail, str) else "Error."}, status_code=e.status_code,
                            headers=getattr(e, "headers", None))

    app.add_middleware(Guard, fastapi_app=app)
    app.add_middleware(Gate, people=people, check=app.state.auth.check, cookie=COOKIE, rules=access.RULES, tools=access.TOOLS, streams=access.STREAMS)

    @app.middleware("http")
    async def _headers(request: Request, call_next):  # type: ignore[no-untyped-def]
        r = await call_next(request)
        who = getattr(request.state, "who", None)
        if who is not None and who.change_id is not None:
            r.headers["X-Change-Id"] = str(who.change_id)
        r.headers.setdefault("X-Content-Type-Options", "nosniff")
        r.headers.setdefault("Referrer-Policy", "no-referrer")
        if not request.url.path.startswith("/api/"):
            r.headers.setdefault("Cache-Control", "no-cache")
        if (r.headers.get("content-type") or "").lower().startswith("text/html") and not request.url.path.startswith("/api/docs"):
            r.headers.setdefault("Content-Security-Policy", HTML_CSP)
        return r

    @app.get("/api/v1/health")
    def health() -> dict[str, object]:
        return {"app": "katori", "version": __version__, "ok": True}

    @app.get("/app", include_in_schema=False)
    def app_redirect() -> RedirectResponse:
        return RedirectResponse("/app/")

    app.router.routes.append(Mount("/app", app=Site(WEB / "app", spa=True), name="web"))
    app.router.routes.append(Mount("/", app=Site(WEB / "landing"), name="landing"))
    return app
