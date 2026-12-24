"""A day, a range of days, what is left, and what would fill the gap. All sums are made here, never in a client."""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from .db import jload
from .nutrients import NUTRIENTS, Values, rounded, scaled, tidy, total
from .times import DAY
from .who import Who

if TYPE_CHECKING:
    from .core import Core

DIETS = {"veg": 0, "egg": 1, "non-veg": 2}
STARTERS = (("paneer", 100, "g"), ("egg", 2, "piece"), ("chana", 1, "katori"), ("dal tadka", 1, "katori"), ("dahi", 1, "katori"),
            ("milk", 1, "glass"), ("peanuts", 30, "g"), ("chicken breast", 100, "g"))
WORTH = 5                       # grams of protein below which nothing is suggested
Item = dict[str, Any]


class Days:
    def __init__(self, core: Core) -> None:
        self.core, self.db = core, core.db

    # -------------------------------------------------------------- reading many days at once

    def _items(self, first: str, last: str) -> dict[str, list[Item]]:
        out: dict[str, list[Item]] = {}
        for r in self.db.q("SELECT i.*, m.day, m.status FROM items i JOIN meals m ON m.id=i.meal_id WHERE m.day BETWEEN ? AND ? "
                           "AND m.deleted_at IS NULL ORDER BY i.meal_id, i.position, i.id", (first, last)):
            r["per100"], r["partial"] = jload(r["per100"], {}), jload(r["partial"], [])
            out.setdefault(r["day"], []).append(r)
        return out

    def _drinks(self, first: str, last: str) -> dict[str, float]:
        return {r["day"]: r["ml"] for r in self.db.q("SELECT day, SUM(ml) ml FROM water WHERE deleted_at IS NULL AND day BETWEEN ? AND ? "
                                                     "GROUP BY day", (first, last))}

    def _totals(self, items: list[Item], drinks: float) -> tuple[Values, dict[str, int]]:
        if not items:
            return {n: 0.0 for n in NUTRIENTS} | {"water_g": float(drinks)}, {}
        sums, unknown = self.core.meals.sum(items)
        if drinks:
            sums["water_g"] = (sums["water_g"] or 0) + drinks
        return sums, unknown

    # -------------------------------------------------------------- one day

    def day(self, on: date, who: Who, meals: bool = True) -> dict[str, Any]:
        d = on.isoformat()
        rows = self.db.q("SELECT * FROM meals WHERE day=? AND deleted_at IS NULL ORDER BY eaten_at DESC, id DESC", (d,))
        items = self._items(d, d).get(d, [])
        water = self.db.q("SELECT * FROM water WHERE day=? AND deleted_at IS NULL ORDER BY at DESC, id DESC", (d,))
        drunk = sum(w["ml"] for w in water)
        sums, unknown = self._totals(items, drunk)
        targets = self.core.profile.targets(on)
        left = {t["nutrient"]: None if unknown.get(t["nutrient"]) else
                tidy(t["value"] - (sums[t["nutrient"]] or 0), 1 if t["nutrient"] == "protein_g" else 0) for t in targets}
        by_status = [m["status"] for m in rows]
        return {"day": d, "meals": [self.core.meals.out(m, who, [i for i in items if i["meal_id"] == m["id"]]) for m in rows] if meals else rows,
                "totals": rounded(sums), "unknown": unknown, "targets": targets, "left": left,
                "water": {"drunk_ml": drunk, "entries": [self.core.journal.water_out(w) for w in water]},
                "counts": {"meals": len(rows), "analysing": by_status.count("analysing"), "estimates": by_status.count("estimate"),
                           "failed": by_status.count("failed")},
                "gap": self.gap(items, targets) if on == self.core.clock.today() else None,
                "suggestions": self.core.journal.suggestions(d)}

    def short(self, on: date, who: Who) -> dict[str, Any]:
        """The day for an agent: the same numbers, meals in one line each."""
        d = self.day(on, who, meals=False)
        water = d.pop("water")["drunk_ml"]
        return d | {"meals": [self.brief(m) for m in d["meals"]], "water_ml": water}

    def brief(self, m: dict[str, Any]) -> dict[str, Any]:
        sums, _ = self.core.meals.totals(m["id"])
        return {"id": m["id"], "title": self.core.meals.title(m["id"]), "slot": m["slot"], "eaten_at": self.core.clock.iso(m["eaten_at"]),
                "status": m["status"], "kcal": tidy(sums["kcal"], 0), "protein_g": tidy(sums["protein_g"])}

    # -------------------------------------------------------------- fill the gap

    def gap(self, items: list[Item], targets: list[dict[str, Any]]) -> dict[str, Any] | None:
        aim = {t["nutrient"]: t["value"] for t in targets}
        if "protein_g" not in aim:
            return None
        sums, unknown = self._totals(items, 0)
        if "kcal" in unknown:
            return None
        vague = sum(i["per100"]["kcal"] * i["grams"] / 100 for i in items if "protein_g" in i["partial"])
        if unknown.get("protein_g") and vague >= 0.1 * (sums["kcal"] or 0):
            return None
        left = aim["protein_g"] - (sums["protein_g"] or 0)
        if left < WORTH:
            return None
        room = max(150.0, aim["kcal"] - (sums["kcal"] or 0)) if "kcal" in aim else None
        at_most, shown = bool(unknown.get("protein_g")), tidy(left)
        return {"nutrient": "protein_g", "left": shown, "at_most": at_most, "options": self._options(left, room),
                "text": f"At most {shown} g protein left" if at_most else f"{shown} g protein left"}

    def _candidates(self) -> list[tuple[dict[str, Any], dict[str, Any], str]]:
        """(food, usual amount, where from): what I eat often, filled up with a starter list."""
        since = self.core.clock.now() - 60 * DAY
        often = {r["food"] for r in self.db.q("SELECT i.food FROM items i JOIN meals m ON m.id=i.meal_id WHERE m.deleted_at IS NULL AND "
                                              "m.eaten_at>=? AND i.food IS NOT NULL GROUP BY i.food HAVING COUNT(DISTINCT m.id)>=2", (since,))}
        got = [(f, self.core.foods.usual(f["id"]), "mine") for f in self.core.foods.most_eaten(200, since) if f["id"] in often]
        if len(got) < 5:
            for name, count, unit in STARTERS:
                f = self.core.foods.find(name)
                each = 1.0 if unit == "g" else (self.core.foods.portion(f["id"], unit) or (0,))[0] if f else 0
                if f and each and f["id"] not in often:
                    got.append((f, {"count": count, "unit": unit, "grams": tidy(count * each)}, "starter"))
        return [(f, u, w) for f, u, w in got if u]

    def _options(self, left: float, room: float | None) -> list[dict[str, Any]]:
        diet = DIETS[self.core.profile.out()["profile"]["diet"]]
        found = []
        for f, usual, source in self._candidates():
            v = scaled(f["per100"], usual["grams"])
            protein, kcal = v["protein_g"], v["kcal"]
            if DIETS[f["diet"]] > diet or protein is None or kcal is None or {"kcal", "protein_g"} & set(f["partial"]):
                continue
            if protein >= WORTH and (room is None or kcal <= room):
                found.append((-min(protein, left), kcal, {"food": f["id"], "name": f["name"], **usual, "protein_g": tidy(protein),
                                                          "kcal": tidy(kcal, 0), "from": source}, f["grp"] or f["id"]))
        found.sort(key=lambda x: x[:2])
        out, groups = [], set()
        for _, _, option, group in found:
            if group not in groups and len(out) < 3:
                groups.add(group)
                out.append(option)
        return out

    # -------------------------------------------------------------- many days

    def range(self, first: date, last: date) -> dict[str, Any]:
        today = self.core.clock.today()
        last = min(last, today)
        first = min(first, last)
        a, b = first.isoformat(), last.isoformat()
        items, drinks, versions = self._items(a, b), self._drinks(a, b), self.core.profile.versions()
        days, sums, unknown, counted = [], {n: 0.0 for n in NUTRIENTS}, dict[str, int](), 0
        known: set[str] = set()
        left_out = last == today and first != last
        for n in range((last - first).days + 1):
            on = first + timedelta(days=n)
            d = on.isoformat()
            mine = items.get(d, [])
            t, u = self._totals(mine, drinks.get(d, 0))
            days.append(self._day_row(on, mine, t, versions))
            if mine and not (left_out and on == today):
                counted += 1
                for x in NUTRIENTS:
                    if t[x] is not None:
                        sums[x] += t[x]  # type: ignore[operator]
                        known.add(x)
                    if x in u:
                        unknown[x] = unknown.get(x, 0) + u[x]
        eaten: dict[tuple[str, str], list[float]] = {}
        for d in items.values():
            for i in d:
                if i["food"]:
                    eaten.setdefault((i["food"], i["name"]), []).append(i["grams"])
        top = sorted(eaten.items(), key=lambda x: (-len(x[1]), -sum(x[1])))[:5]
        return {"from": a, "to": b, "days_in_range": len(days), "days_counted": counted, "today_left_out": left_out,
                "averages": rounded({x: sums[x] / counted if counted and x in known else None for x in NUTRIENTS}), "unknown": unknown,
                "targets": self.core.profile.targets(last, versions), "days": days, "protein_streak": self.streak(versions),
                "top_foods": [{"food": f, "name": n, "times": len(g), "grams": tidy(sum(g))} for (f, n), g in top],
                "weights": self.core.journal.weights(a, b, limit=200)["weights"]}

    def _day_row(self, on: date, items: list[Item], t: Values, versions: list[Any]) -> dict[str, Any]:
        target = next((x["value"] for x in self.core.profile.targets(on, versions) if x["nutrient"] == "protein_g"), None)
        shown = rounded(t) if items else {n: None for n in NUTRIENTS}
        return {"day": on.isoformat(), "logged": bool(items), **{n: shown[n] for n in ("kcal", "protein_g", "carbs_g", "fat_g")},
                "protein_target": target, "protein_met": self._met(items, t, target),
                "estimates": len({i["meal_id"] for i in items if i["status"] == "estimate"})}

    @staticmethod
    def _met(items: list[Item], t: Values, target: float | None) -> bool:
        return bool(items) and target is not None and (t["protein_g"] or 0) >= 0.9 * target - 1e-9

    def streak(self, versions: list[Any]) -> int:
        """Days in a row with enough protein up to yesterday, and today when it is already met."""
        today, n = self.core.clock.today(), 0
        end = today
        while True:
            start = end - timedelta(days=59)
            items = self._items(start.isoformat(), end.isoformat())
            for back in range(60):
                on = end - timedelta(days=back)
                mine = items.get(on.isoformat(), [])
                target = next((x["value"] for x in self.core.profile.targets(on, versions) if x["nutrient"] == "protein_g"), None)
                if self._met(mine, self._totals(mine, 0)[0], target):
                    n += 1
                elif on != today:
                    return n
            end = start - timedelta(days=1)
