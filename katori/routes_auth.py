"""The account, sessions, keys and settings."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, FastAPI, Request, Response
from pydantic import BaseModel

from .auth import Auth
from .core import Core
from .db import NotFound
from .deps import COOKIE, reader, session
from .shapes import SettingsIn, Strict
from .sso import Hooks, Look, Sso
from .who import Who

router = APIRouter(prefix="/api/v1")
Reader = Annotated[Who, Depends(reader)]
Session = Annotated[Who, Depends(session)]


class Login(BaseModel):
    email: str
    password: str
    client: Literal["web", "phone"] = "web"
    device: str = ""


class Register(Login):
    name: str = ""


class NameIn(Strict):
    name: str


class PasswordIn(Strict):
    current: str = ""
    new: str


class KeyIn(Strict):
    name: str = ""
    scope: Literal["read", "analyse", "full"]


def _auth(request: Request) -> Auth:
    return request.app.state.auth


def _core(request: Request) -> Core:
    return request.app.state.core


def _sign_in(request: Request, response: Response, user_id: int, client: str, device: str) -> str:
    a = _auth(request)
    raw, _ = a.issue(user_id, "session", device.strip() or request.headers.get("user-agent", "")[:60], client)
    if client == "web":
        response.set_cookie(COOKIE, raw, max_age=a.session_days * 86400, httponly=True, samesite="strict", path="/")
    return raw


def _sso_session(request: Request, response: Response, user: dict[str, Any], device: str = "") -> dict[str, Any]:
    raw = _sign_in(request, response, user["id"], "web", device)
    return {"token": raw, "user": _auth(request).user_out(user)}


@router.get("/auth/state")
def state(request: Request) -> dict[str, Any]:
    a = _auth(request)
    return {"needs_owner": not a.has_users(), "registration_open": a.registration_open(),
            "approval": a.people.signup["approve"], "sso": request.app.state.sso.state()}


@router.post("/auth/register")
def register(body: Register, request: Request, response: Response) -> dict[str, Any]:
    a = _auth(request)
    user = a.register(body.email, body.password, body.name)
    return {"user": a.user_out(user), "token": _sign_in(request, response, user["id"], body.client, body.device)}


@router.post("/auth/login")
def login(body: Login, request: Request, response: Response) -> dict[str, Any]:
    a = _auth(request)
    user = a.login(body.email, body.password, request.client.host if request.client else "")
    return {"user": a.user_out(user), "token": _sign_in(request, response, user["id"], body.client, body.device)}


@router.post("/auth/logout")
def logout(request: Request, response: Response, who: Session) -> dict[str, Any]:
    _auth(request).revoke(who.token_id or 0, "session", request.state.token["user_id"])
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.post("/auth/logout-all")
def logout_all(request: Request, response: Response, _: Session) -> dict[str, Any]:
    _auth(request).revoke_all(request.state.token["user_id"])
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/auth/me")
def me(request: Request, who: Reader) -> dict[str, Any]:
    a, token = _auth(request), request.state.token
    user = a.user_out(a.get_user(token["user_id"])) if who.me else None
    return {"user": user, "scope": who.scope, "name": user["name"] if user else token["name"], "instance_id": _core(request).instance_id}


@router.patch("/auth/me")
def rename(body: NameIn, request: Request, _: Session) -> dict[str, Any]:
    a = _auth(request)
    return {"user": a.user_out(a.rename(request.state.token["user_id"], body.name))}


@router.post("/auth/password")
def password(body: PasswordIn, request: Request, response: Response, who: Session) -> dict[str, Any]:
    a, uid = _auth(request), request.state.token["user_id"]
    a.change_password(uid, body.current, body.new)
    return {"token": _sign_in(request, response, uid, who.via, request.state.token["name"])}


@router.get("/keys")
def keys(request: Request, _: Session) -> dict[str, Any]:
    a = _auth(request)
    return {"keys": [a.key_out(k) for k in a.keys(request.state.token["user_id"])]}


@router.post("/keys")
def make_key(body: KeyIn, request: Request, _: Session) -> dict[str, Any]:
    a = _auth(request)
    raw, row = a.issue(request.state.token["user_id"], body.scope, body.name)
    return {"key": a.key_out(row), "token": raw}


@router.delete("/keys/{key_id}")
def delete_key(key_id: int, request: Request, _: Session) -> dict[str, Any]:
    if not _auth(request).revoke(key_id, "key", request.state.token["user_id"]):
        raise NotFound("There is no such key.")
    return {"ok": True}


@router.get("/settings")
def settings(request: Request, _: Reader) -> dict[str, Any]:
    return _core(request).settings_out()


@router.patch("/settings")
def change_settings(body: SettingsIn, request: Request, _: Session) -> dict[str, Any]:
    nudges = {k: {a: b for a, b in v.items() if b is not None} for k, v in body.nudges.model_dump(exclude_none=True).items()} if body.nudges else None
    return _core(request).change_settings(body.analysis, nudges, body.note_seen)


def single_sign_on(app: FastAPI) -> Sso:
    a: Auth = app.state.auth

    def who(request: Request) -> dict[str, Any] | None:
        got = a.check(request.cookies.get(COOKIE))
        return got[0] if got else None

    hooks = Hooks(a.people.linked, a.people.link, a.find_user, a.join, lambda email, password, _: a.login(email, password),
                  _sso_session, who, a.people.blocked)
    return Sso(app.state.settings.sso, hooks,
               Look("Katori", "#131718", "#1B2021", "#EEF2F1", "#E8588A", "#1A0A11", "/app/icon-256.png"),
               COOKIE, ("com.openvibes.katori",))


def person(request: Request) -> dict[str, Any]:
    """The signed-in person, for the People routes. The guard has already asked for our header."""
    session(request)
    return request.state.user
