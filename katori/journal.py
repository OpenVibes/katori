"""The small entries next to meals: weights, drinks, favourites, and what agents suggest."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import objects
from .db import Conflict, Invalid, NotFound, jdump, jload
from .entry import client_hash, replay
from .nutrients import mentions_amount, scaled, tidy, total
from .times import DAY
from .who import Who, app_itself

if TYPE_CHECKING:
    from .core import Core

Row = dict[str, Any]


class Journal:
    def __init__(self, core: Core) -> None:
        self.core, self.db = core, core.db

    def _dates(self, r: Row) -> Row:
        return {k: self.core.clock.iso(r[k]) for k in ("created_at", "updated_at")}

    def _row(self, table: str, rid: int, what: str) -> Row:
        r = self.db.one(f"SELECT * FROM {table} WHERE id=? AND deleted_at IS NULL", (rid,))
        if r is None:
            raise NotFound(f"There is no such {what}.")
        return r

    def _made(self, who: Who, kind: str, rid: int, title: str, summary: str, day: str | None = None, parent: int | None = None) -> int:
        after = objects.read(self.db, f"{kind}:{rid}")
        return self.core.log.record(who, f"{kind}.created", f"{kind}:{rid}", title, summary, before=after and after | {"deleted": True},
                                    after=after, day=day, parent=parent)

    def delete(self, who: Who, kind: str, rid: int) -> None:
        table = objects.PLAIN[kind][0]
        with self.db.tx():
            r = self._row(table, rid, {"water": "drink"}.get(kind, kind))
            before, title = objects.read(self.db, f"{kind}:{rid}"), self._title(kind, r)
            self.db.x(f"UPDATE {table} SET deleted_at=? WHERE id=?", (self.core.clock.now(), rid))
            self.core.log.record(who, f"{kind}.deleted", f"{kind}:{rid}", title, f"Deleted {title}", before=before,
                                 after=objects.read(self.db, f"{kind}:{rid}"), day=r.get("day"))
            if kind == "weight":
                self.core.profile.follow_weight()

    @staticmethod
    def _title(kind: str, r: Row) -> str:
        return {"weight": lambda: f"{tidy(r['kg'], 2)} kg", "water": lambda: f"{r['ml']} ml", "favourite": lambda: r["name"],
                "suggestion": lambda: r["text"]}[kind]()

    def _at(self, value: str | None) -> float:
        at = self.core.clock.parse(value) if value else self.core.clock.now()
        if at > self.core.clock.now() + 600:
            raise Invalid("The time can't be in the future.")
        return at

    # -------------------------------------------------------------- weights

    def weight_out(self, w: Row) -> Row:
        average = self.db.val("SELECT AVG(kg) FROM weights WHERE deleted_at IS NULL AND at<=? AND at>?", (w["at"], w["at"] - 7 * DAY))
        return {"id": w["id"], "client_id": w["client_id"], "kg": tidy(w["kg"], 2), "at": self.core.clock.iso(w["at"]),
                "average_7d": tidy(average if average is not None else w["kg"]), **self._dates(w), "deleted_at": self.core.clock.iso(w["deleted_at"])}

    def weights(self, start: str | None = None, end: str | None = None, by: str = "eaten", limit: int = 50, cursor: str | None = None) -> Row:
        column = {"eaten": "at", "created": "created_at", "updated": "updated_at"}.get(by)
        if column is None:
            raise Invalid("by must be eaten, created or updated.")
        a, b = self.core.clock.span(start, end)
        sql, args = "SELECT * FROM weights WHERE deleted_at IS NULL", []
        for cond, value in ((f"{column}>=?", a), (f"{column}<?", b)):
            if value is not None:
                sql, args = f"{sql} AND {cond}", args + [value]
        page = self.core.page(sql, args, column, limit, cursor)
        return {"weights": [self.weight_out(w) for w in page["rows"]], "next_cursor": page["next_cursor"]}

    def add_weight(self, who: Who, d: Row, parent: int | None = None) -> tuple[Row, bool]:
        digest = client_hash(d)
        with self.db.tx():
            rid = replay(self.db, "weights", d, digest)
            new = rid is None
            if new:
                now = self.core.clock.now()
                rid = self.db.x("INSERT INTO weights(client_id,client_hash,kg,at,created_at,updated_at) VALUES(?,?,?,?,?,?)",
                                (d.get("client_id"), digest, d["kg"], self._at(d.get("at")), now, now)).lastrowid
                title = f"{tidy(d['kg'], 2)} kg"
                self._made(who, "weight", rid, title, f"Weight: {title}", parent=parent)
                self.core.profile.follow_weight()
            return self.weight_out(self.db.one("SELECT * FROM weights WHERE id=?", (rid,))), new  # type: ignore[arg-type]

    # -------------------------------------------------------------- water

    def water_out(self, w: Row) -> Row:
        return {"id": w["id"], "client_id": w["client_id"], "ml": w["ml"], "at": self.core.clock.iso(w["at"]), **self._dates(w),
                "deleted_at": self.core.clock.iso(w["deleted_at"])}

    def add_water(self, who: Who, d: Row) -> tuple[Row, bool]:
        digest = client_hash(d)
        with self.db.tx():
            rid = replay(self.db, "water", d, digest)
            new = rid is None
            if new:
                now, at = self.core.clock.now(), self._at(d.get("at"))
                day = self.core.clock.day_of(at)
                rid = self.db.x("INSERT INTO water(client_id,client_hash,ml,at,day,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                                (d.get("client_id"), digest, d["ml"], at, day, now, now)).lastrowid
                self._made(who, "water", rid, f"{d['ml']} ml", f"Drank {d['ml']} ml", day)
            return self.water_out(self.db.one("SELECT * FROM water WHERE id=?", (rid,))), new  # type: ignore[arg-type]

    # -------------------------------------------------------------- favourites

    def _favourite_items(self, r: Row) -> list[Row]:
        out = []
        for i in jload(r["items"], []):
            try:
                f = self.core.foods.get(i["food"], deleted=True)
            except NotFound:
                continue
            out.append(i | {"name": f["name"], "per100": f["per100"], "partial": f["partial"]})
        return out

    def favourite(self, rid: int) -> list[Row]:
        items = self._favourite_items(self._row("favourites", rid, "favourite"))
        if not items:
            raise Conflict("None of this favourite's foods exist any more.")
        return items

    def favourite_out(self, r: Row) -> Row:
        items = self._favourite_items(r)
        sums, unknown = total((scaled(i["per100"], i["grams"]), i["partial"]) for i in items)
        return {"id": r["id"], "name": r["name"],
                "items": [{"food": i["food"], "name": i["name"], "count": tidy(i["count"], 2), "unit": i["unit"], "grams": tidy(i["grams"])}
                          for i in items],
                "kcal": None if "kcal" in unknown else tidy(sums["kcal"], 0),
                "protein_g": None if "protein_g" in unknown else tidy(sums["protein_g"]), **self._dates(r)}

    def favourites(self) -> list[Row]:
        return [self.favourite_out(r) for r in self.db.q("SELECT * FROM favourites WHERE deleted_at IS NULL ORDER BY name COLLATE NOCASE, id")]

    def add_favourite(self, who: Who, meal_id: int, name: str) -> Row:
        with self.db.tx():
            m = self.core.flow.row(meal_id)
            items = [{k: i[k] for k in ("food", "count", "unit", "grams")} for i in self.core.meals.items(meal_id) if i["food"]]
            if not items:
                raise Conflict("This meal has no foods from the tables to keep.")
            now, name = self.core.clock.now(), " ".join(name.split())[:80] or self.core.meals.title(m["id"])
            rid = self.db.x("INSERT INTO favourites(name,items,created_at,updated_at) VALUES(?,?,?,?)", (name, jdump(items), now, now)).lastrowid
            self._made(who, "favourite", rid, name, f"New favourite: {name}")
            return self.favourite_out(self._row("favourites", rid, "favourite"))

    # -------------------------------------------------------------- suggestions

    def suggestion_out(self, r: Row) -> Row:
        foods = []
        for i in jload(r["foods"], []):
            f = self.core.foods.get(i["food"], deleted=True)
            v = scaled(f["per100"], i["grams"])
            foods.append({"food": i["food"], "name": f["name"], "grams": tidy(i["grams"]),
                          "kcal": None if "kcal" in f["partial"] else tidy(v["kcal"], 0),
                          "protein_g": None if "protein_g" in f["partial"] else tidy(v["protein_g"])})
        return {"id": r["id"], "day": r["day"], "text": r["text"], "foods": foods, "by": r["by"], **self._dates(r)}

    def suggestions(self, day: str) -> list[Row]:
        return [self.suggestion_out(r) for r in self.db.q("SELECT * FROM suggestions WHERE day=? AND deleted_at IS NULL ORDER BY id DESC", (day,))]

    def suggest(self, who: Who, text: str, foods: list[Row], day: str | None) -> Row:
        text, on = " ".join(text.split()), self.core.clock.day(day)
        if not text:
            raise Invalid("Say something in `text`.")
        if mentions_amount(text):
            raise Invalid("Leave the numbers out: send foods with grams and Katori adds them.")
        if not 0 <= (self.core.clock.today() - on).days <= 1:
            raise Invalid("Suggestions are for today or yesterday.")
        with self.db.tx():
            for f in foods:
                try:
                    self.core.foods.get(f["food"])
                except NotFound as e:
                    raise Invalid(e.detail) from None
            now = self.core.clock.now()
            rid = self.db.x("INSERT INTO suggestions(day,text,foods,by,created_at,updated_at) VALUES(?,?,?,?,?,?)",
                            (on.isoformat(), text[:200], jdump(foods), who.name, now, now)).lastrowid
            self._made(who, "suggestion", rid, text[:120], text, on.isoformat())
            for r in self.db.q("SELECT * FROM suggestions WHERE day=? AND deleted_at IS NULL ORDER BY id DESC LIMIT -1 OFFSET 3", (on.isoformat(),)):
                self.delete(app_itself(), "suggestion", r["id"])
            return self.suggestion_out(self._row("suggestions", rid, "suggestion"))
