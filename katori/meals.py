"""Meals and the foods on them: showing, correcting, the trash."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import objects
from .db import Conflict, Forbidden, Invalid, NotFound, jload
from .nutrients import Values, rounded, scaled, tidy, total
from .plate import Item
from .who import Who

if TYPE_CHECKING:
    from .core import Core

SLOTS = ("breakfast", "lunch", "snack", "dinner")


class Meals:
    def __init__(self, core: Core) -> None:
        self.core, self.db = core, core.db

    # -------------------------------------------------------------- showing

    def items(self, mid: int) -> list[Item]:
        rows = self.db.q("SELECT * FROM items WHERE meal_id=? ORDER BY position, id", (mid,))
        for r in rows:
            r["per100"], r["partial"] = jload(r["per100"], {}), jload(r["partial"], [])
        return rows

    @staticmethod
    def sum(items: list[Item]) -> tuple[Values, dict[str, int]]:
        """All null for a meal without foods: nothing is known about it yet."""
        return total((scaled(i["per100"], i["grams"]), i["partial"]) for i in items)

    def totals(self, mid: int) -> tuple[Values, dict[str, int]]:
        return self.sum(self.items(mid))

    def title(self, mid: int, items: list[Item] | None = None) -> str:
        names = [i["name"] for i in (self.items(mid) if items is None else items)]
        if names:
            return ", ".join(names[:2]) + (f" +{len(names) - 2}" if len(names) > 2 else "")
        m = self.core.flow.row(mid)
        return m["words"][:80] or m["slot"].capitalize()

    def headline(self, m: dict[str, Any]) -> str:
        at = f"{self.core.clock.local(m['eaten_at']):%H:%M}"
        what = "meal photo" if m["photo_id"] else "meal"
        return f"{what} at {at}" + (f": {m['words']}" if m["words"] else "")

    def item_out(self, i: Item) -> dict[str, Any]:
        return {"id": i["id"], "food": i["food"], "name": i["name"], "count": tidy(i["count"], 2), "unit": i["unit"],
                "unit_grams": tidy(i["unit_grams"]), "grams": tidy(i["grams"]), "grams_from": i["grams_from"],
                "confidence": i["confidence"], "checked": bool(i["checked"]),
                "nutrients": rounded(scaled(i["per100"], i["grams"])), "unknown": i["partial"]}

    def out(self, m: dict[str, Any], who: Who, items: list[Item] | None = None) -> dict[str, Any]:
        items = self.items(m["id"]) if items is None else items
        sums, unknown = self.sum(items)
        iso, step = self.core.clock.iso, m["step"]
        claim = self.core.flow.claims.current(m["id"]) if step == "taken" else None
        return {"id": m["id"], "client_id": m["client_id"], "title": self.title(m["id"], items), "slot": m["slot"], "day": m["day"],
                "eaten_at": iso(m["eaten_at"]), "words": m["words"], "note": m["note"], "source": m["source"], "barcode": m["barcode"],
                "status": m["status"],
                "analysis": {"step": step, "path": m["path"], "by": m["by"], "tries": m["tries"], "asked_at": iso(m["asked_at"]),
                             "local_at": iso(m["local_at"]), "until": iso(claim["until"]) if claim else None, "reason": m["reason"]},
                "photo": self.core.photos.out(m["photo_id"], not who.me), "items": [self.item_out(i) for i in items],
                "totals": rounded(sums), "unknown": unknown, "created_at": iso(m["created_at"]), "updated_at": iso(m["updated_at"]),
                "deleted_at": iso(m["deleted_at"])}

    def get(self, mid: int, who: Who) -> dict[str, Any]:
        return self.out(self.core.flow.row(mid), who)

    def rows(self, start: str | None = None, end: str | None = None, by: str = "eaten", slot: str | None = None,
             status: str | None = None, q: str = "", deleted: bool = False, limit: int = 50, cursor: str | None = None) -> dict[str, Any]:
        column = {"eaten": "eaten_at", "created": "created_at", "updated": "updated_at"}.get(by)
        if column is None:
            raise Invalid("by must be eaten, created or updated.")
        a, b = self.core.clock.span(start, end)
        sql, args = f"SELECT * FROM meals WHERE deleted_at IS {'NOT ' if deleted else ''}NULL", []
        for cond, value in ((f"{column}>=?", a), (f"{column}<?", b), ("slot=?", slot or None), ("status=?", status or None)):
            if value is not None:
                sql, args = f"{sql} AND {cond}", args + [value]
        for w in q.split():
            like = "%" + w.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            sql += (" AND (words LIKE ? ESCAPE '\\' OR EXISTS (SELECT 1 FROM items i WHERE i.meal_id=meals.id "
                    "AND i.name LIKE ? ESCAPE '\\'))")
            args += [like, like]
        return self.core.page(sql, args, column, limit, cursor)

    def list(self, who: Who, *filters: Any) -> dict[str, Any]:
        page = self.rows(*filters)
        return {"meals": [self.out(m, who) for m in page["rows"]], "next_cursor": page["next_cursor"]}

    # -------------------------------------------------------------- changing

    def log(self, who: Who, mid: int, before: objects.State | None, summary: str, event: str = "meal.updated") -> int:
        self.db.x("UPDATE meals SET updated_at=? WHERE id=?", (self.core.clock.now(), mid))
        return self.core.log.record(who, event, f"meal:{mid}", self.title(mid), summary, before=before,
                                    after=objects.read(self.db, f"meal:{mid}"), day=self.core.flow.row(mid)["day"])

    def _live(self, mid: int) -> dict[str, Any]:
        m = self.core.flow.row(mid)
        if m["deleted_at"] is not None:
            raise Conflict("This meal is in the trash.", "deleted")
        return m

    def patch(self, who: Who, mid: int, slot: str | None = None, eaten_at: str | None = None, words: str | None = None,
              confirmed: bool | None = None) -> None:
        with self.db.tx():
            m, before, said = self._live(mid), objects.read(self.db, f"meal:{mid}"), []
            if slot is not None and slot != m["slot"]:
                self.db.x("UPDATE meals SET slot=? WHERE id=?", (slot, mid))
                said.append(slot.capitalize())
            if eaten_at is not None:
                at = self.core.entry.eaten_at({"eaten_at": eaten_at}, None)
                self.db.x("UPDATE meals SET eaten_at=?, day=? WHERE id=?", (at, self.core.clock.day_of(at), mid))
                said.append(f"{self.core.clock.local(at):%d %b, %H:%M}")
            if words is not None and words.strip() != m["words"]:
                self.db.x("UPDATE meals SET words=? WHERE id=?", (words.strip()[:500], mid))
                said.append("Your words")
            event = "meal.updated"
            if confirmed is not None:
                if not who.me:
                    raise Forbidden("Only the person can say that a meal is right.", "session_only")
                if confirmed and not self.items(mid):
                    raise Conflict("There are no foods to confirm yet.")
                if confirmed:
                    self.db.x("UPDATE items SET checked=1 WHERE meal_id=?", (mid,))
                    self.core.flow.settle(mid)
                    event = "meal.confirmed"
                    said.append("Looks right")
                elif m["status"] == "confirmed":
                    self.db.x("UPDATE meals SET status='estimate' WHERE id=?", (mid,))
                    said.append("An estimate again")
            if said:
                self.log(who, mid, before, ", ".join(said), event)

    def add_item(self, who: Who, mid: int, data: dict[str, Any]) -> None:
        with self.db.tx():
            self._live(mid)
            before = objects.read(self.db, f"meal:{mid}")
            item, _ = self.core.plate.build(data, "person" if who.me else "agent")
            last = self.db.val("SELECT MAX(position) FROM items WHERE meal_id=?", (mid,), default=-1)
            self.core.plate.insert(mid, item | {"answered": None}, last + 1)
            self.core.flow.settle(mid)
            self.log(who, mid, before, f"Added {item['name']}, {tidy(item['grams'])} g")

    def _item(self, who: Who, mid: int, item: int) -> Item:
        i = self.db.one("SELECT * FROM items WHERE id=? AND meal_id=?", (item, mid))
        if i is None:
            raise NotFound("This meal has no such food.")
        if i["checked"] and not who.me:
            raise Conflict("The person has checked this food. Ask them to change it.", "edited")
        return i

    def delete_item(self, who: Who, mid: int, item: int) -> None:
        with self.db.tx():
            self._live(mid)
            i, before = self._item(who, mid, item), objects.read(self.db, f"meal:{mid}")
            self.db.x("DELETE FROM items WHERE id=?", (item,))
            self.core.flow.settle(mid)
            self.log(who, mid, before, f"Removed {i['name']}")

    def patch_item(self, who: Who, mid: int, item: int, food: str | None = None, count: float | None = None, unit: str | None = None,
                   grams: float | None = None, learn: bool = True) -> dict[str, Any] | None:
        """Correct one food. What the change touches decides what is learned (contract section 8). Returns what was learned."""
        with self.db.tx():
            self._live(mid)
            i, before = self._item(who, mid, item), objects.read(self.db, f"meal:{mid}")
            new = {k: i[k] for k in ("count", "unit", "unit_grams", "grams", "grams_from", "food", "name")}
            if food is not None:
                try:
                    f = self.core.foods.get(food)
                except NotFound as e:
                    raise Invalid(e.detail) from None
                values = self.core.plate.values(f, f["name"])
                self.db.x("UPDATE items SET per100=?, partial=? WHERE id=?", (values["per100"], values["partial"], item))
                new |= {"food": f["id"], "name": f["name"], "swapped": int(f["name"] != i["name"] or bool(i["swapped"]))}
            learn = learn and unit is None          # another unit says nothing about the weight of one
            if unit == "g":
                grams = next(x for x in (grams, count, new["grams"]) if x is not None)
                count = unit = None
                new |= {"count": None, "unit": None, "unit_grams": None}
            if count is not None and unit is None and new["unit"] is None:
                raise Invalid("Choose a unit first.")
            if unit is not None:
                known = self.core.foods.get(new["food"], deleted=True) if new["food"] else None
                new |= {"unit": unit, "count": count if count is not None else new["count"] or 1.0}
                if grams is None:
                    each, source = self.core.foods.weigh(known, new["name"], new["count"], unit)
                    new |= {"unit_grams": each, "grams": new["count"] * each, "grams_from": source}
            elif count is not None:
                new["count"] = count
                if grams is None:
                    new["grams"] = count * new["unit_grams"]
            if grams is not None:
                new |= {"grams": grams, "grams_from": "person" if who.me else "seen"}
                new["unit_grams"] = grams / new["count"] if new["count"] else None
            self.core.plate.bounds(new["count"], new["grams"])
            self.db.x(f"UPDATE items SET {','.join(k + '=?' for k in new)}, checked=?, confidence=NULL WHERE id=?",
                      (*new.values(), int(who.me), item))
            self.core.flow.settle(mid)
            top = self.log(who, mid, before, self._difference(i, new))
            if grams is None or not learn or not who.me or not new["food"]:
                return None
            return self.core.my_foods.learn(who, new["food"], new["unit"] or "serving", new["unit_grams"] or grams, top)

    @staticmethod
    def _difference(old: Item, new: Item) -> str:
        if new["name"] != old["name"]:
            return f"{old['name']} → {new['name']}"
        return f"{old['name']}: {tidy(old['grams'])} g → {tidy(new['grams'])} g"

    # -------------------------------------------------------------- the trash

    def delete(self, who: Who, mid: int) -> None:
        with self.db.tx():
            self._live(mid)
            before, title = objects.read(self.db, f"meal:{mid}"), self.title(mid)
            self.core.flow.claims.end(mid, "deleted")
            self.db.x("UPDATE meals SET deleted_at=?, hook='' WHERE id=?", (self.core.clock.now(), mid))
            self.log(who, mid, before, f"Deleted {title}", "meal.deleted")

    def restore(self, who: Who, mid: int) -> None:
        with self.db.tx():
            if self.core.flow.row(mid)["deleted_at"] is None:
                return
            before = objects.read(self.db, f"meal:{mid}")
            self.db.x("UPDATE meals SET deleted_at=NULL WHERE id=?", (mid,))
            self.core.flow.resume(mid, who)
            self.log(who, mid, before, f"Restored {self.title(mid)}", "meal.restored")

    def delete_forever(self, who: Who, mid: int) -> None:
        with self.db.tx():
            m, items = self.core.flow.row(mid), self.items(mid)
            title = self.title(mid, items) if items else m["slot"].capitalize()         # never the person's words
            photo = self.db.one("SELECT * FROM photos WHERE id=?", (m["photo_id"],)) if m["photo_id"] else None
            self.db.x("DELETE FROM meals WHERE id=?", (mid,))
            if photo:
                self.db.x("DELETE FROM photos WHERE id=?", (photo["id"],))
                self.db.after(lambda: self.core.photos.discard(photo["file"]))
            self.core.log.forget(f"meal:{mid}", title)
            self.core.log.record(who, "meal.deleted", f"meal:{mid}", title, f"Deleted {title} for good", day=m["day"])
