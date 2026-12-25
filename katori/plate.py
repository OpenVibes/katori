"""The foods on one meal: from a name and an amount to grams and saved nutrient values."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .db import Invalid, NotFound, jdump
from .nutrients import NUTRIENTS

if TYPE_CHECKING:
    from .core import Core

UNKNOWN_FOOD = {n: None for n in NUTRIENTS}
Item = dict[str, Any]


class Plate:
    def __init__(self, core: Core) -> None:
        self.core, self.db = core, core.db

    def amount(self, food: dict[str, Any] | None, name: str, a: dict[str, Any], origin: str) -> Item:
        """Grams of one food, by the table "The analyser sends" in contract section 8. `origin`: person | agent | local"""
        count, unit, grams = a.get("count"), a.get("unit"), a.get("grams")
        fid = food["id"] if food else None
        given = "person" if origin == "person" else "seen"
        if unit == "g":
            count, unit, grams = None, None, count if grams is None else grams
        if count is not None and unit is None and grams is None:
            unit = (self.core.foods.last_unit(fid) or self.core.foods.first_unit(fid)) if fid else None
            if unit is None:
                raise Invalid(f"How much {name}? Send a unit or grams.")
        if count is None and grams is None:
            usual = self.core.foods.usual(fid) if fid and unit is None else None
            if usual and usual["unit"] == "g":
                grams = usual["grams"]
            elif usual:
                count, unit = usual["count"], usual["unit"]
            elif unit is None:
                raise Invalid(f"How much {name}? Send a count and a unit, or grams.")
            else:
                count = 1.0
        if count is None or unit is None:
            count = unit = each = None
            source = given
        else:
            mine = self.core.foods.portion(fid, unit) if fid else None
            if grams is not None and not (origin != "person" and mine and mine[1] == "mine"):
                each, source = grams / count, given
            else:
                each, source = self.core.foods.weigh(food, name, count, unit)
                if food and food["kind"] == "packet" and unit == "serving" and source == "table":
                    source = "label"
                grams = count * each
        self.bounds(count, grams)
        return {"count": count, "unit": unit, "unit_grams": each, "grams": grams, "grams_from": source}

    @staticmethod
    def bounds(count: float | None, grams: float | None) -> None:
        if count is not None and not 0.25 <= count <= 100:
            raise Invalid("Delete the food instead." if count == 0 else "The count must be between 0.25 and 100.")
        if grams is None or not 1 <= grams <= 5000:
            raise Invalid("The weight must be between 1 and 5000 g.")

    def build(self, a: dict[str, Any], origin: str) -> tuple[Item, list[dict[str, Any]] | None]:
        """One item from {food?|name?, count?, unit?, grams?, confidence?}, and close foods when nothing has this name."""
        foods, close, confidence = self.core.foods, None, a.get("confidence")
        food: dict[str, Any] | None = None
        if a.get("food"):
            try:
                food = foods.get(a["food"])
            except NotFound as e:
                raise Invalid(e.detail) from None
        elif (a.get("name") or "").strip():
            food = foods.find(a["name"])
            if food is None and origin == "local":
                food = foods.within(a["name"])
                confidence = "low" if food else confidence
            if food is None:
                close = [{"id": f["id"], "name": f["name"]} for f in foods.close(a["name"])]
        else:
            raise Invalid("Say which food: send its id as `food`, or a `name`.")
        name = food["name"] if food else " ".join(a["name"].split())[:80]
        item = self.amount(food, name, a, origin) | self.values(food, name)
        return item | {"confidence": None if origin == "person" else confidence, "checked": int(origin == "person"),
                       "answered": None if origin == "person" else (a.get("name") or name)[:80]}, close

    @staticmethod
    def values(food: dict[str, Any] | None, name: str) -> Item:
        return {"food": food["id"] if food else None, "name": name, "per100": jdump(food["per100"] if food else UNKNOWN_FOOD),
                "partial": jdump(food["partial"] if food else list(NUTRIENTS))}

    def insert(self, mid: int, item: Item, position: int) -> int:
        row = {"meal_id": mid, "position": position, "answered": None, **item}
        return self.db.x(f"INSERT INTO items({','.join(row)}) VALUES({','.join('?' * len(row))})", tuple(row.values())).lastrowid

    def put_items(self, mid: int, answers: list[dict[str, Any]], origin: str) -> list[dict[str, Any]]:
        """Replace all foods of a meal. Returns the names the tables don't have."""
        built = [(self.build(a, origin), a) for a in answers]
        self.db.x("DELETE FROM items WHERE meal_id=?", (mid,))
        for n, ((item, _), _a) in enumerate(built):
            self.insert(mid, item, n)
        return [{"name": item["name"], "close": close} for (item, close), _ in built if close is not None]

    def copy(self, items: list[Item]) -> list[Item]:
        """The same foods and grams, with the foods' values of today."""
        out = []
        for i in items:
            try:
                food = self.core.foods.get(i["food"], deleted=True) if i["food"] else None
            except NotFound:
                food = None
            each = i["grams"] / i["count"] if i["count"] else None
            out.append({"count": i["count"], "unit": i["unit"], "unit_grams": each, "grams": i["grams"], "grams_from": "person",
                        "confidence": None, "checked": 1} | self.values(food, food["name"] if food else i["name"]))
        return out

    def often_wrong(self, limit: int = 10) -> list[dict[str, Any]]:
        return self.db.q("SELECT i.answered said, i.name was, COUNT(*) times FROM items i JOIN meals m ON m.id=i.meal_id "
                         "WHERE i.answered IS NOT NULL AND i.checked=1 AND i.answered<>i.name COLLATE NOCASE AND i.swapped=1 "
                         "AND m.deleted_at IS NULL GROUP BY i.answered COLLATE NOCASE, i.name ORDER BY times DESC, MAX(i.id) DESC LIMIT ?",
                         (limit,))
