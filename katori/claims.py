"""A claim is the right to answer one meal. The database holds at most one that hasn't ended per meal."""

from __future__ import annotations

import hashlib
import secrets
from typing import Any

from .db import DB, Conflict


def _hash(claim: str) -> str:
    return hashlib.sha256(claim.encode()).hexdigest()


class Claims:
    def __init__(self, db: DB) -> None:
        self.db = db

    def current(self, mid: int) -> dict[str, Any] | None:
        return self.db.one("SELECT * FROM claims WHERE meal_id=? AND ended IS NULL", (mid,))

    def end(self, mid: int, why: str) -> None:
        self.db.x("UPDATE claims SET ended=? WHERE meal_id=? AND ended IS NULL", (why, mid))

    def give(self, m: dict[str, Any], holder: str, until: float, local: bool = False, token_id: int | None = None) -> str:
        """A new claim. Whatever claim there was is over."""
        self.end(m["id"], "passed")
        raw = "clm_" + secrets.token_urlsafe(16)
        self.db.x("INSERT INTO claims(meal_id,hash,holder,token_id,local,try,until) VALUES(?,?,?,?,?,?,?)",
                  (m["id"], _hash(raw), holder, token_id, int(local), m["tries"], until))
        return raw

    def renew(self, claim: str, until: float) -> bool:
        return self.db.x("UPDATE claims SET until=? WHERE hash=? AND ended IS NULL", (until, _hash(claim))).rowcount == 1

    def check(self, m: dict[str, Any], claim: str, token_id: int | None = None) -> None:
        """Passes only for the meal's current claim, on time or late; otherwise says what happened."""
        row = self.db.one("SELECT * FROM claims WHERE hash=? AND meal_id=?", (_hash(claim), m["id"]))
        if row and row["token_id"] != token_id:
            raise Conflict("This claim belongs to another agent.", "taken")
        ended = row["ended"] if row else "expired"
        if m["deleted_at"] is not None or ended == "deleted":
            raise Conflict("This meal was deleted.", "deleted")
        if ended is None:
            return
        if ended == "local_only":
            raise Conflict("The photos stay on this server now. Leave this meal to its own model.", "local_only")
        if ended == "edited" or m["settled"] == "person":
            raise Conflict("The person has filled this in.", "edited")
        if m["status"] in ("estimate", "confirmed") or ended == "answered":
            raise Conflict("Already analysed.", "done")
        if m["status"] == "analysing" and m["step"] != "waiting":
            raise Conflict("Someone else is on it now.", "taken")
        raise Conflict("Your turn is over. Call take_meal again.", "expired")
