"""Looking foods up by name, their portions, and what one unit weighs."""

from __future__ import annotations

import re
import unicodedata
from typing import TYPE_CHECKING, Any

from .db import Invalid, NotFound, jload
from .nutrients import rounded, tidy
from .tables import UNITS

if TYPE_CHECKING:
    from .core import Core

# What is made from raw foods: these words rule a raw one out.
MADE = ("chutney pickle achar sauce jam juice shake halwa kheer cake sabzi sabji curry fry fried masala bhaji gravy soup cooked boiled "
        "steamed roast roasted stew bhurji kofta pakora dal grilled baked korma")
# A bowl of these weighs far less than a bowl of dal, so the general sizes don't fit.
LIGHT_GROUPS, BIG_UNITS = ("snack", "nuts", "spices"), ("cup", "bowl", "katori", "glass", "plate")
TIER = {"mine": 0, "dish": 1, "table": 2, "packet": 3}
Food = dict[str, Any]


def words_of(text: str) -> list[str]:
    """Lower-case words without accents and plural endings, the same way for both sides of a comparison."""
    plain = "".join(c if c.isalnum() or unicodedata.category(c)[0] == "M" else " " for c in unicodedata.normalize("NFKD", text.lower())
                    if not "\u0300" <= c <= "\u036f" and unicodedata.category(c) != "Cf")
    out = []
    for w in re.findall(r"[a-z0-9]+|[^\sa-z0-9]+", plain):         # the vowel signs of Hindi and its neighbours stay
        if len(w) > 2:
            w = w[:-1] if w.endswith("s") and not w.endswith("ss") else w
            w = w[:-1] if w.endswith("e") else w
            w = w[:-1] + "i" if w.endswith("y") else w
        out.append(w)
    return out


def names_of(food: Food) -> list[list[str]]:
    """The name and aliases as words, also without brackets and with "Egg, boiled" turned into "boiled egg"."""
    texts = [food["name"], *food["aliases"], re.sub(r"\s*\([^)]*\)", "", food["name"])]
    if food["name"].count(",") == 1 and "(" not in food["name"]:
        a, b = food["name"].split(",")
        texts.append(f"{b} {a}")
    seen: dict[str, list[str]] = {}
    for t in texts:
        w = words_of(t)
        if w:
            seen.setdefault("".join(w), w)
    return list(seen.values())


class Foods:
    def __init__(self, core: Core) -> None:
        self.core, self.db = core, core.db
        self._cache: tuple[Any, dict[str, Food], dict[str, list[str]], dict[str, tuple[int, float]]] | None = None

    def _all(self) -> tuple[dict[str, Food], dict[str, list[str]], dict[str, tuple[int, float]]]:
        """(foods by id, ids by joined name, times and last time eaten by id); read again after any change."""
        seq = (self.core.seq(), self.db.rollbacks)
        if self._cache is None or self._cache[0] != seq:
            foods = {r["id"]: self.parse(r) for r in self.db.q("SELECT * FROM foods WHERE deleted_at IS NULL AND gone=0")}
            names: dict[str, list[str]] = {}
            for f in foods.values():
                f["names"] = names_of(f)
                for w in f["names"]:
                    names.setdefault("".join(w), []).append(f["id"])
            eaten = {r["food"]: (r["n"], r["last"]) for r in self.db.q(
                "SELECT i.food, COUNT(*) n, MAX(m.eaten_at) last FROM items i JOIN meals m ON m.id=i.meal_id "
                "WHERE m.deleted_at IS NULL AND i.food IS NOT NULL GROUP BY i.food")}
            for ids in names.values():
                ids.sort(key=lambda i: (TIER[foods[i]["kind"]], -eaten.get(i, (0, 0))[0], foods[i]["position"]))
            self._cache = (seq, foods, names, eaten)
        return self._cache[1:]

    @staticmethod
    def parse(r: Food) -> Food:
        return r | {"aliases": jload(r["aliases"], []), "per100": jload(r["per100"], {}), "partial": jload(r["partial"], [])}

    def get(self, fid: str, *, deleted: bool = False) -> Food:
        r = self.db.one("SELECT * FROM foods WHERE id=?", (fid,))
        if r is None or (r["deleted_at"] and not deleted):
            raise NotFound(f"There is no food with the id '{fid}'.")
        return self.parse(r)

    # -------------------------------------------------------------- names

    def find(self, name: str) -> Food | None:
        """The food with exactly this name or alias: my foods first, then dishes, then the tables."""
        foods, names, _ = self._all()
        ids = names.get("".join(words_of(name)))
        return self._as_eaten(foods[ids[0]], name) if ids else None

    def _as_eaten(self, food: Food, said: str) -> Food:
        """"1 katori chana" on a plate is cooked chana: a dry food gives way to its cooked twin, unless "dry" was said."""
        if ", dry" not in food["name"] or "dry" in said.lower():
            return food
        foods, names, _ = self._all()
        twin = names.get("".join(words_of(food["name"].replace(", dry", ", cooked"))))
        return foods[twin[0]] if twin else food

    def close(self, name: str, limit: int = 3) -> list[Food]:
        """Foods that share words with this name, the closest first."""
        foods, _, eaten = self._all()
        said = set(words_of(name))
        scored = []
        for f in foods.values():
            best = max((len(said & set(w)) * 2 / (len(said) + len(set(w))) for w in f["names"]), default=0)
            if best > 0:
                scored.append((-best, TIER[f["kind"]], -eaten.get(f["id"], (0, 0))[0], f["position"], f["id"]))
        return [foods[s[-1]] for s in sorted(scored)[:limit]]

    def within(self, said: str) -> Food | None:
        """For the local model: the food with the longest name whose every word occurs in what was said.
        A raw food never stands in for something made from it: "aloo sabzi" isn't a raw potato."""
        foods, _, eaten = self._all()
        heard, best = set(words_of(said)), None
        made = heard & set(words_of(MADE))
        for f in foods.values():
            if made and f["state"] in ("raw", "dry"):
                continue
            size = max((len(w) for w in f["names"] if set(w) <= heard), default=0)
            if size:
                rank = (-size, f["state"] == "raw", TIER[f["kind"]], -eaten.get(f["id"], (0, 0))[0], f["position"], f["id"])
                best = rank if best is None or rank < best else best
        return self._as_eaten(foods[best[-1]], said) if best else None

    def search(self, q: str = "", kind: str | None = None, diet: str | None = None, start: str | None = None,
               end: str | None = None, limit: int = 50, cursor: str | None = None) -> dict[str, Any]:
        foods, _, eaten = self._all()
        a, b = self.core.clock.span(start, end)
        want = words_of(q)
        joined = "".join(want)
        digits = q.strip()
        found = []
        for f in foods.values():
            n, last = eaten.get(f["id"], (0, 0.0))
            if (kind and f["kind"] != kind) or (diet and f["diet"] != diet):
                continue
            if (a is not None or b is not None) and (not n or (a is not None and last < a) or (b is not None and last >= b)):
                continue
            if not want:
                if f["kind"] != "mine" and not n:
                    continue
                starts = exact = False
            elif digits.isdigit() and (digits in f["aliases"] or f["id"] == f"off:{digits}"):
                starts = exact = True
            else:
                hits = [w for w in f["names"] if all(any(x.startswith(y) for x in w) for y in want)]
                if not hits:
                    continue
                starts = any("".join(w).startswith(joined) for w in hits)
                exact = any("".join(w) == joined for w in hits)
            found.append(((f["kind"] != "mine", not exact, -n, not starts, TIER[f["kind"]], len(f["name"]) if want else 0, f["name"]), f))
        found.sort(key=lambda x: x[0])
        offset = int(cursor) if (cursor or "").isdigit() else 0
        limit = max(1, min(limit, 200))
        page = [self.out(f) for _, f in found[offset:offset + limit]]
        return {"foods": page, "next_cursor": str(offset + limit) if len(found) > offset + limit else None}

    # -------------------------------------------------------------- portions

    def portion(self, fid: str, unit: str) -> tuple[float, str] | None:
        """What one unit of this food weighs, and where that comes from."""
        mine = self.db.val("SELECT grams FROM my_portions WHERE food_id=? AND unit=? AND deleted_at IS NULL", (fid, unit))
        if mine is not None:
            return mine, "mine"
        table = self.db.val("SELECT grams FROM food_portions WHERE food_id=? AND unit=?", (fid, unit))
        if table is not None:
            return table, "table"
        if unit == "serving" or (unit in BIG_UNITS and self._light(fid)):
            return None
        general = self.db.val("SELECT grams FROM food_portions WHERE food_id='*' AND unit=?", (unit,))
        return None if general is None else (general, "general")

    def _light(self, fid: str) -> bool:
        f = self.db.one("SELECT f.name, f.grp, COALESCE(b.state, f.state) state FROM foods f LEFT JOIN foods b ON b.id=f.based_on WHERE f.id=?", (fid,))
        return f is not None and (f["state"] in ("dry", "dried") or ", dry" in f["name"] or f["grp"].startswith(LIGHT_GROUPS))

    def weigh(self, food: Food | None, name: str, count: float, unit: str) -> tuple[float, str]:
        """Grams of one unit; a plain sentence when nobody knows."""
        if unit not in UNITS:
            raise Invalid(f"'{unit}' isn't a unit. Use one of: {', '.join(UNITS)}.")
        if unit == "g":
            return 1.0, "seen"
        got = self.portion(food["id"] if food else "", unit)
        if got is None:
            raise Invalid(f"How many grams is one {unit} of {name}? Send grams.")
        return got

    def portions_of(self, fid: str) -> list[dict[str, Any]]:
        rows = {r["unit"]: {"unit": r["unit"], "grams": tidy(r["grams"]), "mine": False} for r in self.db.q(
            "SELECT unit, grams FROM food_portions WHERE food_id=? ORDER BY position", (fid,))}
        for r in self.db.q("SELECT unit, grams FROM my_portions WHERE food_id=? AND deleted_at IS NULL ORDER BY updated_at", (fid,)):
            rows[r["unit"]] = {"unit": r["unit"], "grams": tidy(r["grams"]), "mine": True}
        return list(rows.values())

    def last_unit(self, fid: str) -> str | None:
        return self.db.val("SELECT i.unit FROM items i JOIN meals m ON m.id=i.meal_id WHERE i.food=? AND i.unit IS NOT NULL "
                           "AND i.unit<>'g' AND m.deleted_at IS NULL ORDER BY m.eaten_at DESC, i.id DESC LIMIT 1", (fid,))

    def first_unit(self, fid: str) -> str | None:
        return self.db.val("SELECT unit FROM food_portions WHERE food_id=? ORDER BY position LIMIT 1", (fid,)) or self.db.val(
            "SELECT unit FROM my_portions WHERE food_id=? AND deleted_at IS NULL ORDER BY updated_at DESC LIMIT 1", (fid,))

    def usual(self, fid: str) -> dict[str, Any] | None:
        """The middle one of my last five amounts, else one of the first portion."""
        last = self.db.q("SELECT i.count, i.unit, i.grams FROM items i JOIN meals m ON m.id=i.meal_id WHERE i.food=? "
                         "AND m.deleted_at IS NULL ORDER BY m.eaten_at DESC, i.id DESC LIMIT 5", (fid,))
        if last:
            mid = sorted(last, key=lambda r: r["grams"])[len(last) // 2]
            if mid["unit"]:
                return {"count": tidy(mid["count"], 2), "unit": mid["unit"], "grams": tidy(mid["grams"])}
            return {"count": tidy(mid["grams"]), "unit": "g", "grams": tidy(mid["grams"])}
        unit = self.first_unit(fid)
        got = self.portion(fid, unit) if unit else None
        return {"count": 1, "unit": unit, "grams": tidy(got[0])} if got else None

    def out(self, f: Food) -> dict[str, Any]:
        n, last = self._all()[2].get(f["id"], (0, None))
        return {"id": f["id"], "kind": f["kind"], "name": f["name"], "aliases": f["aliases"], "group": f["grp"], "state": f["state"],
                "diet": f["diet"], "per100": rounded(f["per100"]), "partial": f["partial"], "portions": self.portions_of(f["id"]),
                "usual": self.usual(f["id"]), "serving_g": tidy(f["serving_g"]), "based_on": f["based_on"], "strength": f["strength"],
                "source": f["source"], "basis": f["basis"], "times_eaten": n, "last_eaten_at": self.core.clock.iso(last)}

    def most_eaten(self, limit: int, since: float | None = None) -> list[Food]:
        foods, _, _ = self._all()
        rows = self.db.q("SELECT i.food, COUNT(*) n FROM items i JOIN meals m ON m.id=i.meal_id WHERE m.deleted_at IS NULL "
                         "AND i.food IS NOT NULL AND m.eaten_at>=? GROUP BY i.food ORDER BY n DESC, MAX(m.eaten_at) DESC", (since or 0,))
        return [foods[r["food"]] for r in rows if r["food"] in foods][:limit]
