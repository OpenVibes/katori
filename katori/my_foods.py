"""What the person taught Katori: own foods, and what their portions weigh."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import objects
from .db import Conflict, Forbidden, Invalid, NotFound, jdump
from .nutrients import NUTRIENTS, version
from .tables import UNITS
from .who import Who

if TYPE_CHECKING:
    from .core import Core

MOST = {"kcal": 900, "protein_g": 100, "carbs_g": 100, "fat_g": 100, "fibre_g": 100, "sugar_g": 100, "water_g": 100}      # per 100 g
LABEL_ONLY = "Nutrient numbers can only be typed by you, signed in."


class MyFoods:
    def __init__(self, core: Core) -> None:
        self.core, self.db = core, core.db

    # -------------------------------------------------------------- foods

    def _values(self, who: Who, d: dict[str, Any], old: dict[str, Any] | None) -> dict[str, Any]:
        """The columns a request asks for, checked. `d` holds only the fields that were sent."""
        out: dict[str, Any] = {}
        if d.get("per100") is not None:
            if not who.me:
                raise Forbidden(LABEL_ONLY, "session_only")
            per100 = {n: d["per100"].get(n) for n in NUTRIENTS}
            if per100["kcal"] is None:
                raise Invalid("Calories per 100 g are needed.")
            if any((per100[n] or 0) > most for n, most in MOST.items()):
                raise Invalid("Per 100 g there can be at most 900 kcal, and 100 g of protein, carbs or fat.")
            out |= {"per100": jdump(per100), "partial": jdump([n for n in NUTRIENTS if per100[n] is None]), "based_on": None,
                    "strength": None, "basis": "Typed from a label"}
        base, strength = d.get("based_on") or (old or {}).get("based_on"), d.get("strength") or (old or {}).get("strength")
        if d.get("based_on") or d.get("strength"):
            if d.get("per100") is not None:
                raise Invalid("Send either per100 or based_on with strength.")
            if not base or not strength:
                raise Invalid("Send based_on and strength together.")
            if old and base == old["id"]:
                raise Invalid("A food can't be based on itself.")
            f = self.core.foods.get(base)
            per100 = version(f["per100"], strength)
            # Some fats in the tables have 902 kcal; a version may have as much as the food itself.
            if any((per100[n] or 0) > max(most, f["per100"].get(n) or 0) for n, most in MOST.items()):
                raise Invalid("That is richer than food can be: per 100 g at most 900 kcal, and 100 g of protein, carbs or fat.")
            out |= {"per100": jdump(per100), "partial": jdump(f["partial"]), "based_on": base,
                    "strength": strength, "diet": f["diet"], "grp": f["grp"], "basis": f"{f['name']} × {strength:g}"}
        for key, column in (("name", "name"), ("diet", "diet"), ("group", "grp")):
            if d.get(key):
                out[column] = " ".join(d[key].split())[:80]
        if d.get("aliases") is not None:
            out["aliases"] = jdump([a.strip()[:80] for a in d["aliases"] if a.strip()][:20])
        return out

    def create(self, who: Who, d: dict[str, Any], dry: bool = False) -> dict[str, Any]:
        cols = self._values(who, d, None)
        if "per100" not in cols:
            raise Invalid("Send per100, or based_on with strength.")
        if not cols.get("name"):
            raise Invalid("Give the food a name.")
        now = self.core.clock.now()
        row = {"kind": "mine", "aliases": "[]", "grp": "", "diet": "veg", "source": "Yours", "created_at": now, "updated_at": now, **cols}
        if dry:
            return self.core.foods.out(self.core.foods.parse(
                {"id": "mine:0", "state": "", "serving_g": None, "based_on": None, "strength": None, "basis": "", **row}))
        with self.db.tx():
            n = self.db.meta("last_food", 0) + 1
            self.db.set_meta("last_food", n)
            row["id"] = fid = f"mine:{n}"
            self.db.x(f"INSERT INTO foods({','.join(row)}) VALUES({','.join('?' * len(row))})", tuple(row.values()))
            if row.get("based_on"):         # the same bowl or piece as the food it comes from
                self.db.x("INSERT INTO food_portions SELECT ?, unit, grams, position FROM food_portions WHERE food_id=?", (fid, row["based_on"]))
            after = objects.read(self.db, f"food:{fid}")
            self.core.log.record(who, "food.created", f"food:{fid}", row["name"], f"New food: {row['name']}",
                                 before=after and after | {"deleted": True}, after=after)
        return self.core.foods.out(self.core.foods.get(fid))

    def _mine(self, fid: str) -> dict[str, Any]:
        f = self.core.foods.get(fid)
        if f["kind"] != "mine":
            raise Conflict("Only your own foods can be changed. Make your version of it instead.")
        return f

    def patch(self, who: Who, fid: str, d: dict[str, Any]) -> dict[str, Any]:
        with self.db.tx():
            f = self._mine(fid)
            cols, before = self._values(who, d, f), objects.read(self.db, f"food:{fid}")
            if cols:
                cols["updated_at"] = self.core.clock.now()
                self.db.x(f"UPDATE foods SET {','.join(k + '=?' for k in cols)} WHERE id=?", (*cols.values(), fid))
                name = cols.get("name", f["name"])
                self.core.log.record(who, "food.updated", f"food:{fid}", name, f"Changed {name}", before=before,
                                     after=objects.read(self.db, f"food:{fid}"))
        return self.core.foods.out(self.core.foods.get(fid))

    def delete(self, who: Who, fid: str) -> None:
        with self.db.tx():
            f, before = self._mine(fid), objects.read(self.db, f"food:{fid}")
            self.db.x("UPDATE foods SET deleted_at=? WHERE id=?", (self.core.clock.now(), fid))
            self.core.log.record(who, "food.deleted", f"food:{fid}", f["name"], f"Deleted {f['name']}", before=before,
                                 after=objects.read(self.db, f"food:{fid}"))

    # -------------------------------------------------------------- portions

    def portion_out(self, p: dict[str, Any]) -> dict[str, Any]:
        iso = self.core.clock.iso
        name = self.db.val("SELECT name FROM foods WHERE id=?", (p["food_id"],), default="")
        return {"id": p["id"], "food": p["food_id"], "name": name, "unit": p["unit"], "grams": round(p["grams"], 1), "times": p["times"],
                "created_at": iso(p["created_at"]), "updated_at": iso(p["updated_at"])}

    def portions(self) -> list[dict[str, Any]]:
        return [self.portion_out(p) for p in self.db.q("SELECT * FROM my_portions WHERE deleted_at IS NULL ORDER BY updated_at DESC, id DESC")]

    def set_portion(self, who: Who, fid: str, unit: str, grams: float, parent: int | None = None) -> tuple[dict[str, Any], int, float | None]:
        """(portion, change id, what it was before)"""
        if unit not in UNITS or unit == "g":
            raise Invalid(f"The unit must be one of: {', '.join(UNITS[:-1])}.")
        if not 1 <= grams <= 2000:
            raise Invalid("One portion must weigh between 1 and 2000 g.")
        with self.db.tx():
            food, now = self.core.foods.get(fid), self.core.clock.now()
            old = self.db.one("SELECT * FROM my_portions WHERE food_id=? AND unit=?", (fid, unit))
            live = old if old and old["deleted_at"] is None else None
            before = objects.read(self.db, f"portion:{old['id']}") if old else None
            pid = self.db.x("INSERT INTO my_portions(food_id,unit,grams,created_at,updated_at) VALUES(?,?,?,?,?) ON CONFLICT(food_id,unit) "
                            "DO UPDATE SET grams=excluded.grams, times=times+1, updated_at=excluded.updated_at, deleted_at=NULL RETURNING id",
                            (fid, unit, grams, now, now)).fetchone()[0]
            after = objects.read(self.db, f"portion:{pid}")
            was = f", was {live['grams']:g} g" if live else ""
            cid = self.core.log.record(who, "portion.updated" if live else "portion.created", f"portion:{pid}", food["name"],
                                       f"{food['name']}, {unit}: {grams:g} g{was}", before=before or (after and after | {"deleted": True}),
                                       after=after, parent=parent)
            return self.portion_out(self.db.one("SELECT * FROM my_portions WHERE id=?", (pid,))), cid, live["grams"] if live else None  # type: ignore[arg-type]

    def learn(self, who: Who, fid: str, unit: str, grams: float, parent: int) -> dict[str, Any] | None:
        """A corrected weight becomes my portion; nothing happens for a weight that can't be one."""
        grams = round(grams, 1)
        if not 1 <= grams <= 2000 or self.db.val("SELECT deleted_at FROM foods WHERE id=?", (fid,)) is not None:
            return None
        portion, cid, was = self.set_portion(who, fid, unit, grams, parent)
        return {"portion": portion, "change_id": cid, "was": was}

    def forget_portion(self, who: Who, pid: int) -> None:
        with self.db.tx():
            p = self.db.one("SELECT * FROM my_portions WHERE id=? AND deleted_at IS NULL", (pid,))
            if p is None:
                raise NotFound("There is no such portion.")
            out, before = self.portion_out(p), objects.read(self.db, f"portion:{pid}")
            self.db.x("UPDATE my_portions SET deleted_at=? WHERE id=?", (self.core.clock.now(), pid))
            self.core.log.record(who, "portion.deleted", f"portion:{pid}", out["name"], f"Forgot {out['name']}, {out['unit']}",
                                 before=before, after=objects.read(self.db, f"portion:{pid}"))
