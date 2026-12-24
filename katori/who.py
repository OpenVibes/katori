"""Who is making a change, and what they may do."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .db import Forbidden

LEVEL = {"read": 0, "analyse": 1, "full": 2, "session": 3}
REFUSAL = {"analyse": "This key can only read.", "full": "This key can't do that.",
           "session": "Only you can do that, signed in on the web or in the app."}


@dataclass
class Who:
    type: str                       # me | agent | app
    name: str
    via: str                        # web | phone | api | mcp | system
    scope: str = "session"
    token_id: int | None = None
    change_id: int | None = None    # filled in by the first change made; sent back as X-Change-Id

    @property
    def me(self) -> bool:
        return self.type == "me"

    def need(self, scope: str) -> None:
        if LEVEL[self.scope] < LEVEL[scope]:
            raise Forbidden(REFUSAL[scope], "session_only" if scope == "session" else "")


def app_itself() -> Who:
    return Who("app", "Katori", "system")


def who_of(token: dict[str, Any], via: str | None = None) -> Who:
    if token["kind"] == "session":
        return Who("me", "phone" if token["client"] == "phone" else "web", token["client"], "session", token["id"])
    return Who("agent", token["name"], via or "api", token["scope"], token["id"])
