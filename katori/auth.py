"""Accounts, passwords, web sessions and API keys.

The first account owns the server. Anybody else can sign up too; what they may use is up to an admin (access.py,
people.py). KATORI_REGISTRATION=closed stops new accounts. Sessions (`kts_…`) last 30 days and slide while in use;
API keys (`ktk_…`) last until deleted and are `read`, `analyse` or `full`. Passwords use scrypt; tokens are stored
as SHA-256 hashes only.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from typing import Any, Callable

from . import access, db as errors
from .db import DB, Conflict, Forbidden, Invalid, NotFound, TooMany, Unauthorized
from .people import People

SESSION_PREFIX = "kts_"
KEY_PREFIX = "ktk_"
MIN_PASSWORD = 10
SCOPES = ("read", "analyse", "full")


def _h(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=32)
    return f"scrypt$32768$8$1${salt.hex()}${dk.hex()}"


def verify_password(stored: str | None, password: str) -> bool:
    try:
        algo, n, r, p, salt, dk = (stored or "").split("$")
        if algo != "scrypt":
            return False
        got = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p),
                             maxmem=64 * 1024 * 1024, dklen=len(bytes.fromhex(dk)))
        return hmac.compare_digest(got, bytes.fromhex(dk))
    except (ValueError, TypeError):
        return False


def normalize_email(email: str) -> str:
    email = (email or "").strip().lower()
    if "@" not in email or "." not in email.split("@")[-1] or " " in email or len(email) > 320:
        raise Invalid("Enter a valid email address.")
    return email


def check_password_rules(password: str) -> None:
    if len(password or "") < MIN_PASSWORD:
        raise Invalid(f"Use at least {MIN_PASSWORD} characters for the password.")
    if len(password) > 256:
        raise Invalid("That password is too long.")


class Throttle:
    """At most ``limit`` failures per key in ``window`` seconds."""

    def __init__(self, limit: int = 10, window: float = 900) -> None:
        self.limit, self.window = limit, window
        self.fails: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        with self._lock:
            t = time.time()
            self.fails = {k: [x for x in v if t - x < self.window] for k, v in self.fails.items() if t - v[-1] < self.window}
            recent = self.fails.get(key, [])
            if len(recent) >= self.limit:
                raise TooMany("Too many wrong attempts. Wait 15 minutes and try again.",
                              retry_after=int(recent[0] + self.window - t) + 1)

    def fail(self, key: str) -> None:
        with self._lock:
            self.fails.setdefault(key, []).append(time.time())

    def reset(self, key: str) -> None:
        with self._lock:
            self.fails.pop(key, None)


class Auth:
    def __init__(self, db: DB, session_days: int, stamp: Callable[[float | None], str | None],
                 links_changed: Callable[[], None], registration: str = "open"):
        self.db, self.session_days, self.stamp = db, session_days, stamp
        self.people = People(db, errors, access.FEATURES, access.NEWCOMERS)
        self.registration = registration
        self.links_changed = links_changed        # every photo link made so far stops working
        self.throttle = Throttle()
        self._touch: dict[int, float] = {}

    def user_out(self, u: dict[str, Any]) -> dict[str, Any]:
        return {"id": u["id"], "email": u["email"], "name": u["name"] or u["email"].split("@")[0],
                "created_at": self.stamp(u["created_at"])} | self.people.facts(u)

    def key_out(self, t: dict[str, Any]) -> dict[str, Any]:
        return {"id": t["id"], "name": t["name"], "scope": t["scope"], "prefix": t["prefix"],
                "created_at": self.stamp(t["created_at"]), "last_used_at": self.stamp(t["last_used_at"])}

    def has_users(self) -> bool:
        return bool(self.db.val("SELECT COUNT(*) FROM users", default=0))

    def registration_open(self) -> bool:
        return not self.has_users() or self.registration != "closed"

    def get_user(self, user_id: int) -> dict[str, Any]:
        u = self.db.one("SELECT * FROM users WHERE id=?", (user_id,))
        if not u:
            raise NotFound("No such account.")
        return u

    def find_user(self, email: str) -> dict[str, Any] | None:
        return self.db.one("SELECT * FROM users WHERE email=?", ((email or "").strip().lower(),))

    def register(self, email: str, password: str, name: str = "") -> dict[str, Any]:
        check_password_rules(password)
        return self.join(email, name, hash_password(password))

    def join(self, email: str, name: str = "", stored: str | None = None) -> dict[str, Any]:
        """A new account; without a password it opens by single sign-on only. The first one owns the server."""
        email = normalize_email(email)
        with self.db.tx():
            first = not self.has_users()
            if not first and not self.registration_open():
                raise Forbidden("New accounts are switched off on this server.")
            if self.find_user(email):
                raise Conflict("An account with this email already exists. Sign in instead.")
            uid = self.db.x("INSERT INTO users(email, name, password, role, created_at) VALUES(?,?,?,?,?)",
                            (email, (name or "").strip()[:80], stored, "owner" if first else "member", time.time())).lastrowid
            self.people.joined(uid, first)
        return self.get_user(uid)

    def login(self, email: str, password: str, address: str = "") -> dict[str, Any]:
        email = (email or "").strip().lower()
        tries = f"login {address} {email}"
        self.throttle.check(tries)
        u = self.find_user(email)
        if u is None or not verify_password(u["password"], password or ""):
            self.throttle.fail(tries)
            raise Unauthorized("Email or password is wrong.")
        self.throttle.reset(tries)
        if self.people.blocked(u):
            raise Forbidden("This account is switched off. Ask an admin of this server.")
        return u

    def set_password(self, user_id: int, new: str, keep_token: int | None = None) -> None:
        """Ends every other session; keys stay."""
        check_password_rules(new)
        hashed = hash_password(new)
        with self.db.tx():
            self.db.x("UPDATE users SET password=? WHERE id=?", (hashed, user_id))
            self.db.x("DELETE FROM tokens WHERE user_id=? AND kind='session' AND id IS NOT ?", (user_id, keep_token))
            self.links_changed()

    def change_password(self, user_id: int, current: str, new: str, keep_token: int | None = None) -> None:
        u = self.get_user(user_id)
        tries = f"password:{user_id}"
        self.throttle.check(tries)
        if u["password"] and not verify_password(u["password"], current or ""):
            self.throttle.fail(tries)
            raise Forbidden("Your current password isn't right.")
        self.throttle.reset(tries)
        self.set_password(user_id, new, keep_token)

    def issue(self, user_id: int, scope: str, name: str = "", client: str = "web") -> tuple[str, dict[str, Any]]:
        """A new session (scope `session`) or key. The raw token is returned once and never stored."""
        session = scope == "session"
        if not session and scope not in SCOPES:
            raise Invalid("scope must be read, analyse or full.")
        raw = (SESSION_PREFIX if session else KEY_PREFIX) + secrets.token_urlsafe(32)
        t = time.time()
        row = {"user_id": user_id, "kind": "session" if session else "key",
               "name": (name.strip() or ("Browser" if session else "Agent"))[:80], "prefix": raw[:8], "hash": _h(raw),
               "scope": scope, "client": client, "created_at": t, "last_used_at": t if session else None,
               "expires_at": t + self.session_days * 86400 if session else None}
        row["id"] = self.db.x(
            "INSERT INTO tokens(user_id,kind,name,prefix,hash,scope,client,created_at,last_used_at,expires_at) "
            "VALUES(:user_id,:kind,:name,:prefix,:hash,:scope,:client,:created_at,:last_used_at,:expires_at)", row).lastrowid
        return raw, row

    def valid(self, raw: str | None) -> dict[str, Any] | None:
        """The token's row for a valid session or key, else None. Changes nothing."""
        if not raw or not raw.startswith((SESSION_PREFIX, KEY_PREFIX)):
            return None
        t = self.db.one("SELECT * FROM tokens WHERE hash=?", (_h(raw),))
        if not t or (t["expires_at"] and time.time() > t["expires_at"]):
            return None
        u = self.db.one("SELECT * FROM users WHERE id=?", (t["user_id"],))
        return None if not u or self.people.blocked(u) else t

    def check(self, raw: str | None) -> tuple[dict[str, Any], dict[str, Any]] | None:
        """(user, token) for a valid session or key, else None. Sessions slide."""
        t, n = self.valid(raw), time.time()
        if t is None:
            return None
        u = self.db.one("SELECT * FROM users WHERE id=?", (t["user_id"],))
        if not u or self.people.blocked(u):
            return None
        if n - self._touch.get(t["id"], 0) > 120:
            self._touch[t["id"]] = n
            self.db.x("UPDATE tokens SET last_used_at=?, expires_at=? WHERE id=?",
                      (n, n + self.session_days * 86400 if t["kind"] == "session" else None, t["id"]))
            if t["kind"] == "session":
                self.people.seen(u["id"])
        return u, t

    def revoke(self, token_id: int, kind: str, user_id: int | None = None) -> bool:
        if user_id is None:
            return self.db.x("DELETE FROM tokens WHERE id=? AND kind=?", (token_id, kind)).rowcount > 0
        return self.db.x("DELETE FROM tokens WHERE id=? AND kind=? AND user_id=?", (token_id, kind, user_id)).rowcount > 0

    def revoke_all(self, user_id: int) -> None:
        with self.db.tx():
            self.db.x("DELETE FROM tokens WHERE user_id=?", (user_id,))
            self.links_changed()

    def rename(self, user_id: int, name: str) -> dict[str, Any]:
        self.db.x("UPDATE users SET name=? WHERE id=?", ((name or "").strip()[:80], user_id))
        return self.get_user(user_id)

    def keys(self, user_id: int) -> list[dict[str, Any]]:
        return self.db.q("SELECT * FROM tokens WHERE user_id=? AND kind='key' ORDER BY created_at", (user_id,))
