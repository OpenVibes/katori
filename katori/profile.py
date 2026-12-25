"""The profile, kept as versions: each counts from its day on, so past days keep the targets they had."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Any

from . import objects
from .db import Invalid, jdump, jload
from .nutrients import NUTRIENTS, tidy
from .targets import DEFAULTS, complete, work_out
from .who import Who

if TYPE_CHECKING:
    from .core import Core


class Profiles:
    def __init__(self, core: Core) -> None:
        self.core, self.db = core, core.db

    def versions(self) -> list[tuple[str, dict[str, Any], float]]:
        return [(r["from_day"], jload(r["data"], {}), r["updated_at"]) for r in self.db.q("SELECT * FROM profile_versions ORDER BY from_day")]

    @staticmethod
    def on(versions: list[tuple[str, dict[str, Any], float]], day: str) -> dict[str, Any]:
        """The profile that counted on a day. Days before the first full one use that one."""
        before = [v[1] for v in versions if v[0] <= day]
        if before and complete(before[-1]):
            return before[-1]
        return next((v[1] for v in versions if complete(v[1])), before[-1] if before else versions[0][1] if versions else {})

    def targets(self, day: date, versions: list[Any] | None = None) -> list[dict[str, Any]]:
        return work_out(self.on(self.versions() if versions is None else versions, day.isoformat()), day.year)[0]

    def out(self, data: dict[str, Any] | None = None) -> dict[str, Any]:
        versions, today = self.versions(), self.core.clock.today()
        p = DEFAULTS | (data if data is not None else versions[-1][1] if versions else {})
        targets, formula, warnings = work_out(p, today.year)
        shown = p | {"weight_kg": tidy(p["weight_kg"], 2), "complete": complete(p),
                     "updated_at": self.core.clock.iso(versions[-1][2] if versions else self.core.clock.now())}
        return {"profile": shown, "targets": targets, "formula": formula, "warnings": warnings}

    def patch(self, who: Who, change: dict[str, Any], dry: bool = False) -> dict[str, Any]:
        """`change` holds only the fields that were sent; in `own`, null removes a number."""
        with self.db.tx():
            versions, today = self.versions(), self.core.clock.today()
            data = dict(versions[-1][1]) if versions else {}
            kg = change.pop("weight_kg", None)
            own = {**data.get("own", {}), **(change.pop("own", None) or {})}
            asked = {n: v for n, v in own.items() if v is not None}
            if any(n not in NUTRIENTS for n in own):
                raise Invalid(f"Own numbers can be set for: {', '.join(NUTRIENTS)}.")
            new = data | {k: v for k, v in change.items()} | {"own": asked} | ({"weight_kg": kg} if kg else {})
            if change.get("birth_year") is not None and not today.year - 120 <= change["birth_year"] <= today.year:
                raise Invalid("Check the year of birth.")
            warnings = work_out(new, today.year)[2]
            if warnings and asked.get("kcal") is not None and asked.get("kcal") != data.get("own", {}).get("kcal"):
                raise Invalid(warnings[0].split(", so")[0] + ".")
            if dry:
                return self.out(new)
            before = objects.read(self.db, "profile")
            kept = {k: v for k, v in new.items() if k != "weight_kg"}
            if kept != {k: v for k, v in data.items() if k != "weight_kg"}:
                self._save(today.isoformat(), new | {"weight_kg": data.get("weight_kg")})
                self.core.log.record(who, "profile.updated", "profile", "Profile", "Targets updated", before=before,
                                     after=objects.read(self.db, "profile"))
            if kg and kg != data.get("weight_kg"):
                self.core.journal.add_weight(who, {"kg": kg}, parent=who.change_id)
        return self.out()

    def _save(self, day: str, data: dict[str, Any]) -> None:
        self.db.x("INSERT OR REPLACE INTO profile_versions(from_day,data,updated_at) VALUES(?,?,?)", (day, jdump(data), self.core.clock.now()))

    def follow_weight(self) -> None:
        """The newest weighing counts from today on; an older one entered late changes nothing."""
        kg = self.db.val("SELECT kg FROM weights WHERE deleted_at IS NULL ORDER BY at DESC, id DESC LIMIT 1")
        versions = self.versions()
        if (versions[-1][1].get("weight_kg") if versions else None) != kg:
            self._save(self.core.clock.today().isoformat(), (versions[-1][1] if versions else {}) | {"weight_kg": kg})
            self.core.log.publish("profile")
