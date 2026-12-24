"""Reads the food files (contract section 15) into the database. Stops at the first mistake, with file and line."""

from __future__ import annotations

import csv
import hashlib
import re
import time
from pathlib import Path
from typing import Any, Iterator

from .db import DB, jdump
from .nutrients import NUTRIENTS, Values, dish

UNITS = ("piece", "slice", "katori", "bowl", "glass", "cup", "plate", "tbsp", "tsp", "serving", "g")
FILES = ("foods.csv", "dishes.csv", "dish_items.csv", "portions.csv")
DIETS = {"veg": "veg", "vegan": "veg", "egg": "egg", "non-veg": "non-veg"}
_MEAT = re.compile(r"\b(chicken|beef|pork|ham|bacon|fish|shrimp|prawn|gelatin|mutton|lamb|turkey|salami|sausage|anchov\w*|tuna|salmon)s?\b", re.I)


class FoodFileError(Exception):
    pass


def _rows(path: Path, needed: tuple[str, ...]) -> Iterator[tuple[str, dict[str, str]]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        gone = [c for c in needed if c not in (reader.fieldnames or [])]
        if gone:
            raise FoodFileError(f"{path.name}, line 1: the column {gone[0]} is missing.")
        for row in reader:
            yield f"{path.name}, line {reader.line_num}", {k: (v or "").strip() for k, v in row.items() if k}


def _number(where: str, column: str, value: str) -> float | None:
    if value == "":
        return None
    try:
        n = float(value)
    except ValueError:
        n = -1.0
    if not 0 <= n < 1e6:
        raise FoodFileError(f"{where}: {column} is '{value}', not a number.")
    return n


def _diet(where: str, row: dict[str, str]) -> str:
    if row.get("diet"):
        if row["diet"] not in DIETS:
            raise FoodFileError(f"{where}: unknown diet '{row['diet']}'.")
        return DIETS[row["diet"]]
    if row["group"] in ("meat", "poultry", "fish") or _MEAT.search(row["name"]):
        return "non-veg"
    return "egg" if row["group"] == "eggs" or re.search(r"\begg", row["name"], re.I) else "veg"


def _aliases(value: str) -> list[str]:
    return [a.strip() for a in value.split("|") if a.strip()]


def read(folder: Path) -> tuple[list[dict[str, Any]], list[tuple[str, str, float, int]]]:
    """(foods and dishes as database rows, portions). Raises FoodFileError."""
    foods: dict[str, dict[str, Any]] = {}
    for where, r in _rows(folder / "foods.csv", ("id", "name", "group", *NUTRIENTS)):
        if not re.fullmatch(r"(usda|own):[\w-]+", r["id"]) or r["id"] in foods:
            raise FoodFileError(f"{where}: the id '{r['id']}' is unknown or used twice.")
        per100: Values = {n: _number(where, n, r[n]) for n in NUTRIENTS}
        foods[r["id"]] = {"id": r["id"], "kind": "table", "name": r["name"], "aliases": _aliases(r.get("aliases", "")),
                          "grp": r["group"], "state": r.get("state", ""), "diet": _diet(where, r), "per100": per100,
                          "partial": [n for n in NUTRIENTS if per100[n] is None],
                          "source": r.get("source", ""), "basis": ""}
    parts: dict[str, list[tuple[Values, list[str], float]]] = {}
    for where, r in _rows(folder / "dish_items.csv", ("dish_id", "food_id", "grams")):
        food, grams = foods.get(r["food_id"]), _number(where, "grams", r["grams"])
        if food is None:
            raise FoodFileError(f"{where}: no food has the id '{r['food_id']}'.")
        if not grams:
            raise FoodFileError(f"{where}: grams are missing.")
        parts.setdefault(r["dish_id"], []).append((food["per100"], food["partial"], grams))
    dishes: dict[str, dict[str, Any]] = {}
    for where, r in _rows(folder / "dishes.csv", ("id", "name", "group", "cooked_weight_g")):
        cooked = _number(where, "cooked_weight_g", r["cooked_weight_g"])
        if not re.fullmatch(r"dish:[a-z0-9_-]+", r["id"]) or r["id"] in dishes:
            raise FoodFileError(f"{where}: the id '{r['id']}' is unknown or used twice.")
        if not cooked or r["id"] not in parts:
            raise FoodFileError(f"{where}: {r['id']} has no cooked weight or no ingredients.")
        per100, partial = dish(parts.pop(r["id"]), cooked)
        dishes[r["id"]] = {"id": r["id"], "kind": "dish", "name": r["name"], "aliases": _aliases(r.get("aliases", "")),
                           "grp": r["group"], "state": "cooked", "diet": _diet(where, r), "per100": per100, "partial": partial,
                           "source": "Katori recipe from USDA ingredients", "basis": r.get("basis", "")}
    if parts:
        raise FoodFileError(f"dish_items.csv: no dish has the id '{next(iter(parts))}'.")
    foods |= dishes
    portions: list[tuple[str, str, float, int]] = []
    seen: set[tuple[str, str]] = set()
    for n, (where, r) in enumerate(_rows(folder / "portions.csv", ("id", "unit", "grams"))):
        grams = _number(where, "grams", r["grams"])
        if r["id"] != "*" and r["id"] not in foods:
            raise FoodFileError(f"{where}: no food has the id '{r['id']}'.")
        if r["unit"] not in UNITS or r["unit"] == "g" or not grams:
            raise FoodFileError(f"{where}: unknown unit '{r['unit']}' or no grams.")
        if (r["id"], r["unit"]) in seen:
            raise FoodFileError(f"{where}: {r['id']} has '{r['unit']}' twice.")
        seen.add((r["id"], r["unit"]))
        portions.append((r["id"], r["unit"], grams, n))
    return list(foods.values()), portions


def load(db: DB, folder: Path) -> bool:
    """Bring the database in line with the files when they changed. Meals keep the values they were saved with."""
    digest = hashlib.sha256(b"1")
    for name in FILES:
        if not (folder / name).is_file():
            raise FoodFileError(f"{folder / name} is missing.")
        digest.update((folder / name).read_bytes())
    if db.meta("food_files") == digest.hexdigest():
        return False
    foods, portions = read(folder)
    t = time.time()
    with db.tx():
        db.x("UPDATE foods SET gone=1 WHERE kind IN ('table','dish')")
        for n, f in enumerate(foods):
            db.x("""INSERT INTO foods(id,kind,name,aliases,grp,state,diet,per100,partial,source,basis,position,created_at,updated_at)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name, aliases=excluded.aliases,
                    grp=excluded.grp, state=excluded.state, diet=excluded.diet, per100=excluded.per100, partial=excluded.partial,
                    source=excluded.source, basis=excluded.basis, position=excluded.position, updated_at=excluded.updated_at, gone=0""",
                 (f["id"], f["kind"], f["name"], jdump(f["aliases"]), f["grp"], f["state"], f["diet"], jdump(f["per100"]),
                  jdump(f["partial"]), f["source"], f["basis"], n, t, t))
        db.x("DELETE FROM food_portions WHERE food_id='*' OR food_id IN (SELECT id FROM foods WHERE kind IN ('table','dish'))")
        for p in portions:
            db.x("INSERT INTO food_portions(food_id,unit,grams,position) VALUES(?,?,?,?)", p)
        db.set_meta("food_files", digest.hexdigest())
        db.next_seq()
    return True
