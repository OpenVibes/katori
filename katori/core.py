"""Puts the parts of Katori together, and holds what they share: settings, the change counter, paging."""

from __future__ import annotations

import secrets
import uuid
from typing import Any

from .bus import Bus
from .config import Settings
from .days import Days
from .db import DB, Invalid
from .entry import Entry
from .flow import Flow
from .foods import Foods
from .journal import Journal
from .local import LocalModel
from .log import Log
from .meals import Meals
from .my_foods import MyFoods
from .notify import Notifier
from .packets import Packets
from .photos import Photos
from .plate import Plate
from .profile import Profiles
from .times import Clock

MODES = ("agent_then_local", "agent", "local")
NUDGES = {"lunch": {"on": False, "at": "15:00"}, "evening": {"on": False, "at": "21:30"}}


class Core:
    def __init__(self, settings: Settings, db: DB) -> None:
        self.settings, self.db, self.bus = settings, db, Bus()
        self.clock = Clock(settings.tz)
        self.notifier = Notifier("katori", db.path, "" if settings.fake else settings.notify_url, settings.notify_key, settings.tz)
        with db.tx():
            for name, value in (("instance_id", str(uuid.uuid4())), ("secret", secrets.token_hex(32)), ("link_number", 1), ("seq", 1)):
                if db.meta(name) is None:
                    db.set_meta(name, value)
        self.instance_id: str = db.meta("instance_id")
        self.log = Log(self)
        self.foods = Foods(self)
        self.my_foods = MyFoods(self)
        self.packets = Packets(self)
        self.photos = Photos(self)
        self.local = LocalModel(self)
        self.flow = Flow(self)
        self.meals = Meals(self)
        self.plate = Plate(self)
        self.entry = Entry(self)
        self.profile = Profiles(self)
        self.days = Days(self)
        self.journal = Journal(self)

    def seq(self) -> int:
        return self.db.meta("seq", 1)

    # -------------------------------------------------------------- settings

    @property
    def mode(self) -> str:
        return self.db.meta("mode", "agent_then_local")

    def settings_out(self) -> dict[str, Any]:
        s, saved = self.settings, self.db.meta("prefs", {})
        ok, error = self.local.state
        return {"analysis": self.mode,
                "works_now": {"agent_hook": bool(s.hook_url) and self.mode != "local", "alerts": self.notifier.enabled,
                              "local": ok, "local_error": error, "local_model": s.local_model if s.ollama_url else ""},
                "tz": s.tz, "nudges": {k: saved.get("nudges", {}).get(k, v) for k, v in NUDGES.items()},
                "note_seen": bool(saved.get("note_seen"))}

    def change_settings(self, analysis: str | None = None, nudges: dict[str, Any] | None = None,
                        note_seen: bool | None = None) -> dict[str, Any]:
        with self.db.tx():
            if analysis is not None:
                if analysis not in MODES:
                    raise Invalid(f"analysis must be one of: {', '.join(MODES)}.")
                was = self.mode
                self.db.set_meta("mode", analysis)
                if analysis == "local" and was != "local":
                    self.flow.keep_at_home()
            saved = self.db.meta("prefs", {})
            if nudges:
                now = saved.get("nudges", {})
                saved["nudges"] = {k: {**v, **now.get(k, {}), **(nudges.get(k) or {})} for k, v in NUDGES.items()}
            if note_seen is not None:
                saved["note_seen"] = note_seen
            self.db.set_meta("prefs", saved)
            self.log.publish("settings")
        return self.settings_out()

    def new_links(self) -> None:
        """Every photo link made so far stops working."""
        self.db.set_meta("link_number", self.db.meta("link_number", 1) + 1)

    # -------------------------------------------------------------- lists

    def page(self, sql: str, args: list[Any], column: str, limit: int, cursor: str | None) -> dict[str, Any]:
        """Newest first by `column`, then id. `sql` must already have a WHERE."""
        limit = max(1, min(limit, 200))
        if cursor:
            try:
                at, _, rid = cursor.partition("_")
                args = args + [float(at), float(at), int(rid)]
            except ValueError:
                raise Invalid("This cursor isn't from this list.") from None
            sql += f" AND ({column}<? OR ({column}=? AND id<?))"
        rows = self.db.q(f"{sql} ORDER BY {column} DESC, id DESC LIMIT ?", args + [limit + 1])
        more = len(rows) > limit
        rows = rows[:limit]
        return {"rows": rows, "next_cursor": f"{rows[-1][column]!r}_{rows[-1]['id']}" if more else None}
