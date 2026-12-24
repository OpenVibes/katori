#!/usr/bin/env python3
"""Validate Katori food tables: foods, dishes, dish_items, portions, names_test."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

from checks_contract import check_aliases_and_names_test, check_portions
from own_foods import OWN_FOODS_BY_ID
from sources import NUTRIENT_COLUMNS, load_all_raw_by_id

REQUIRED_FOOD_COLS = (
    "id",
    "name",
    "aliases",
    "group",
    "state",
    "diet",
    *NUTRIENT_COLUMNS,
    "source",
)
REQUIRED_DISH_COLS = ("id", "name", "aliases", "group", "diet", "cooked_weight_g", "basis")
REQUIRED_ITEM_COLS = ("dish_id", "food_id", "grams")

VALID_FOOD_DIETS = frozenset({"veg", "egg", "non-veg"})
VALID_DISH_DIETS = frozenset({"vegan", "veg", "egg", "non-veg"})
DISH_ID_RE = re.compile(r"^dish:[a-z0-9]+(?:-[a-z0-9]+)*$")

# Sane per-100g ranges per dish group: (min_kcal, max_kcal, min_protein_g, max_protein_g)
DISH_GROUP_RANGES: dict[str, tuple[float, float, float, float]] = {
    "bread": (200, 420, 4.0, 16.0),
    "dal": (75, 185, 3.0, 8.5),
    "rice": (100, 225, 2.0, 11.5),
    "sabzi_dry": (70, 190, 1.5, 13.0),
    "sabzi_gravy": (40, 250, 0.8, 10.0),
    "paneer_curry": (140, 275, 6.5, 14.0),
    "nonveg_curry": (95, 200, 9.5, 18.0),
    "tandoor_kebab": (160, 300, 5.5, 31.0),
    "egg_dish": (105, 260, 4.5, 12.0),
    "breakfast": (90, 290, 2.2, 13.5),
    "snack_fried": (145, 420, 2.0, 18.0),
    "chaat": (50, 265, 2.0, 9.5),
    "snack_dry": (340, 620, 12.0, 28.0),
    "raita_chutney": (15, 260, 0.5, 6.0),
    "drink": (0, 135, 0.0, 12.0),
    "dessert": (150, 430, 2.5, 12.0),
    "sweet": (175, 550, 2.5, 16.5),
}

DAIRY_FAT_IDS = frozenset({"usda:171314", "usda:173410", "usda:173430"})
HONEY_ID = "usda:169640"


def _parse_optional_float(cell: str, ctx: str, errors: list[str]) -> float | None:
    s = cell.strip()
    if s == "":
        return None
    try:
        val = float(s)
    except ValueError:
        errors.append(f"{ctx}: invalid number {cell!r}")
        return None
    if val < 0:
        errors.append(f"{ctx}: negative value {val}")
    return val


def _explain_atwater_exception(
    row: dict[str, str], alcohol_g: float | None, kcal: float, calc: float
) -> str:
    if alcohol_g is not None and alcohol_g > 0.5:
        return f"alcohol ({alcohol_g:.1f} g ethanol at ~7 kcal/g)"
    if kcal <= 2.0:
        return "very low-kcal brewed drink rounding"
    name_l = row["name"].lower()
    if "vinegar" in name_l or "lemon" in name_l or "lime" in name_l:
        return "organic acids (acetic/citric acid) & specific Atwater factor"
    fibre = float(row["fibre_g"]) if row["fibre_g"].strip() else 0.0
    if fibre >= 10.0:
        return f"high dietary fibre ({fibre:.1f} g/100g included in USDA carbs)"
    if row["group"] in ("vegetables", "spices"):
        return f"fibre ({fibre:.1f} g) + USDA plant/spice specific Atwater factors"
    return f"USDA specific Atwater factors (calc={calc:.1f} vs kcal={kcal:.1f})"


def check_foods(
    foods_path: Path, cache_dir: Path, errors: list[str]
) -> tuple[dict[str, dict[str, str]], list[tuple[str, str, float, float, float, str]]]:
    with foods_path.open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if tuple(reader.fieldnames or ()) != REQUIRED_FOOD_COLS:
            errors.append(f"foods.csv header mismatch: {reader.fieldnames}")
            return {}, []
        rows = list(reader)

    if not (900 <= len(rows) <= 1500):
        errors.append(f"foods.csv row count {len(rows)} outside 900..1500 target")

    foods: dict[str, dict[str, str]] = {}
    raw_by_id = load_all_raw_by_id(cache_dir)
    verified_usda = 0
    verified_own = 0
    zero_where_missing = 0
    empty_cells = 0
    exceptions: list[tuple[str, str, float, float, float, str]] = []

    for row in rows:
        fid = row["id"].strip()
        if fid in foods:
            errors.append(f"foods.csv duplicate id {fid}")
            continue
        if not (fid.startswith("usda:") or fid.startswith("own:")):
            errors.append(f"foods.csv id must start with 'usda:' or 'own:': {fid}")
        foods[fid] = row

        diet = row["diet"].strip()
        if diet not in VALID_FOOD_DIETS:
            errors.append(f"{fid}: invalid diet {diet!r}")
        if row["group"] in ("meat", "poultry", "fish") and diet != "non-veg":
            errors.append(f"{fid}: group {row['group']} must have diet=non-veg")
        if row["group"] == "eggs" and diet != "egg":
            errors.append(f"{fid}: group eggs must have diet=egg")

        parsed: dict[str, float | None] = {}
        for col in NUTRIENT_COLUMNS:
            val = _parse_optional_float(row[col], f"{fid}.{col}", errors)
            parsed[col] = val
            if val is None:
                empty_cells += 1

        for core in ("kcal", "protein_g", "carbs_g", "fat_g"):
            if parsed[core] is None:
                errors.append(f"{fid}: missing required macro {core}")

        p, c, f, w = parsed["protein_g"], parsed["carbs_g"], parsed["fat_g"], parsed["water_g"]
        if None not in (p, c, f, w):
            total_mass = (p or 0) + (c or 0) + (f or 0) + (w or 0)
            if total_mass > 106.0:
                errors.append(f"{fid}: mass P+C+F+W={total_mass:.1f} g > 106 g")

        raw_alc: float | None = None
        if fid.startswith("usda:") and raw_by_id:
            num_id = int(fid.split(":", 1)[1])
            raw = raw_by_id.get(num_id)
            if raw is None:
                errors.append(f"{fid}: not found in cached USDA archives")
            else:
                verified_usda += 1
                raw_alc = raw.alcohol_g
                for col in NUTRIENT_COLUMNS:
                    src_val = raw.nutrients.get(col)
                    csv_val = parsed[col]
                    if src_val is None and csv_val is not None:
                        zero_where_missing += 1
                        errors.append(f"{fid}.{col}: CSV has {csv_val} where USDA source has no value")
                    elif src_val is not None and csv_val is None:
                        errors.append(f"{fid}.{col}: CSV is empty where USDA source has {src_val}")
                    elif src_val is not None and csv_val is not None:
                        tol = 0.11 if col in ("kcal", "sodium_mg", "calcium_mg") else 0.011
                        if abs(src_val - csv_val) > tol:
                            errors.append(f"{fid}.{col}: CSV {csv_val} != USDA {src_val}")
        elif fid.startswith("own:"):
            own = OWN_FOODS_BY_ID.get(fid)
            if own is None:
                errors.append(f"{fid}: not defined in own_foods.py")
            else:
                verified_own += 1
                if row["source"] != "own_estimate":
                    errors.append(f"{fid}: expected source 'own_estimate', got {row['source']!r}")

        kcal = parsed["kcal"]
        if kcal is not None and None not in (p, c, f):
            calc = 4.0 * (p or 0) + 4.0 * (c or 0) + 9.0 * (f or 0)
            if not (kcal == 0 and calc == 0):
                diff_pct = abs(calc - kcal) / max(kcal, 1.0)
                if diff_pct > 0.15:
                    reason = _explain_atwater_exception(row, raw_alc, kcal, calc)
                    exceptions.append((fid, row["name"], kcal, calc, diff_pct * 100.0, reason))

    if empty_cells == 0:
        errors.append("foods.csv has 0 empty nutrient cells; expected unknowns to remain blank")

    pass_rate = 100.0 * (len(foods) - len(exceptions)) / max(len(foods), 1)
    if pass_rate < 95.0:
        errors.append(f"Atwater <=15% pass rate is {pass_rate:.2f}% (< 95.0% required)")

    print(
        f"foods.csv     : {len(foods)} foods | empty_cells={empty_cells} | "
        f"verified_usda={verified_usda} own={verified_own} (0-for-null={zero_where_missing})"
    )
    print(
        f"Atwater check : {len(foods) - len(exceptions)}/{len(foods)} ({pass_rate:.2f}%) within 15% "
        f"| {len(exceptions)} exceptions"
    )
    return foods, exceptions


def check_dishes(
    dishes_path: Path,
    items_path: Path,
    foods: dict[str, dict[str, str]],
    errors: list[str],
) -> dict[str, dict[str, str]]:
    with dishes_path.open(encoding="utf-8") as fh:
        dreader = csv.DictReader(fh)
        if tuple(dreader.fieldnames or ()) != REQUIRED_DISH_COLS:
            errors.append(f"dishes.csv header mismatch: {dreader.fieldnames}")
            return {}
        dish_rows = list(dreader)

    with items_path.open(encoding="utf-8") as fh:
        ireader = csv.DictReader(fh)
        if tuple(ireader.fieldnames or ()) != REQUIRED_ITEM_COLS:
            errors.append(f"dish_items.csv header mismatch: {ireader.fieldnames}")
            return {}
        item_rows = list(ireader)

    dishes: dict[str, dict[str, str]] = {}
    for row in dish_rows:
        did = row["id"].strip()
        if did in dishes:
            errors.append(f"dishes.csv duplicate id {did}")
        if not DISH_ID_RE.match(did):
            errors.append(f"dishes.csv id {did!r} must match dish:<kebab-slug>")
        dishes[did] = row
        if row["diet"] not in VALID_DISH_DIETS:
            errors.append(f"{did}: invalid diet {row['diet']!r}")
        if row["group"] not in DISH_GROUP_RANGES:
            errors.append(f"{did}: unknown dish group {row['group']!r}")
        cw = _parse_optional_float(row["cooked_weight_g"], f"{did}.cooked_weight_g", errors)
        if cw is None or cw <= 0:
            errors.append(f"{did}: cooked_weight_g must be > 0")
        if not row["basis"].strip():
            errors.append(f"{did}: empty recipe basis")

    items_by_dish: dict[str, list[tuple[str, float]]] = {}
    seen_pairs: set[tuple[str, str]] = set()
    for row in item_rows:
        did = row["dish_id"].strip()
        fid = row["food_id"].strip()
        g = _parse_optional_float(row["grams"], f"{did}/{fid}.grams", errors)
        if did not in dishes:
            errors.append(f"dish_items.csv unknown dish_id {did}")
            continue
        if fid not in foods:
            errors.append(f"dish_items.csv unknown food_id {fid} in {did}")
            continue
        if g is None or g <= 0:
            errors.append(f"dish_items.csv non-positive grams for {did}/{fid}")
            continue
        if (did, fid) in seen_pairs:
            errors.append(f"dish_items.csv duplicate ingredient ({did}, {fid})")
        seen_pairs.add((did, fid))
        items_by_dish.setdefault(did, []).append((fid, g))

    group_stats: dict[str, list[tuple[float, float]]] = {}
    for did, row in dishes.items():
        items = items_by_dish.get(did, [])
        if not items:
            errors.append(f"{did}: has no ingredients in dish_items.csv")
            continue
        cw = float(row["cooked_weight_g"])
        kcal = sum(float(foods[f]["kcal"]) * g / 100.0 for f, g in items) * 100.0 / cw
        prot = sum(float(foods[f]["protein_g"]) * g / 100.0 for f, g in items) * 100.0 / cw
        carb = sum(float(foods[f]["carbs_g"]) * g / 100.0 for f, g in items) * 100.0 / cw
        fat = sum(float(foods[f]["fat_g"]) * g / 100.0 for f, g in items) * 100.0 / cw

        if prot + carb + fat > 100.0:
            errors.append(f"{did}: macro sum {prot + carb + fat:.1f} g > 100 g/100g")

        group = row["group"]
        if group in DISH_GROUP_RANGES:
            kmin, kmax, pmin, pmax = DISH_GROUP_RANGES[group]
            if not (kmin <= kcal <= kmax):
                errors.append(f"{did} [{group}]: kcal={kcal:.1f} outside {kmin}..{kmax}")
            if not (pmin <= prot <= pmax):
                errors.append(f"{did} [{group}]: protein={prot:.1f}g outside {pmin}..{pmax}")
            group_stats.setdefault(group, []).append((kcal, prot))

        diet = row["diet"]
        for fid, _ in items:
            fdiet = foods[fid]["diet"]
            fgrp = foods[fid]["group"]
            if diet in ("vegan", "veg", "egg") and fdiet == "non-veg":
                errors.append(f"{did} (diet={diet}): contains non-veg {fid}")
            if diet in ("vegan", "veg") and fdiet == "egg":
                errors.append(f"{did} (diet={diet}): contains egg {fid}")
            if diet == "vegan" and (fgrp == "dairy" or fid in DAIRY_FAT_IDS or fid == HONEY_ID):
                if not any(pm in foods[fid]["name"].lower() for pm in ("soy milk", "almond milk", "oat milk")):
                    errors.append(f"{did} (diet=vegan): contains dairy/honey {fid}")

    print(f"dishes.csv    : {len(dishes)} dishes, {len(item_rows)} dish_items (all diets & ranges checked)")
    for grp in sorted(group_stats):
        vals = group_stats[grp]
        ks = [v[0] for v in vals]
        ps = [v[1] for v in vals]
        kmin, kmax, pmin, pmax = DISH_GROUP_RANGES[grp]
        print(
            f"  {grp:14s} n={len(vals):2d} | kcal {min(ks):5.1f}..{max(ks):5.1f} (ok {kmin:3.0f}..{kmax:3.0f}) | "
            f"P {min(ps):4.1f}..{max(ps):4.1f} (ok {pmin:3.1f}..{pmax:4.1f})"
        )
    return dishes


def main() -> None:
    tool_dir = Path(__file__).resolve().parent
    repo_root = tool_dir.parent.parent
    parser = argparse.ArgumentParser(description="Validate Katori food data tables.")
    parser.add_argument("--data-dir", type=Path, default=repo_root / "data")
    parser.add_argument("--cache-dir", type=Path, default=tool_dir / ".cache")
    parser.add_argument("--list-exceptions", action="store_true", help="Print every Atwater >15%% food.")
    args = parser.parse_args()

    errors: list[str] = []
    foods, exceptions = check_foods(args.data_dir / "foods.csv", args.cache_dir, errors)
    dishes = check_dishes(
        args.data_dir / "dishes.csv",
        args.data_dir / "dish_items.csv",
        foods,
        errors,
    )
    check_portions(args.data_dir / "portions.csv", foods, dishes, errors)
    check_aliases_and_names_test(args.data_dir / "names_test.csv", foods, dishes, errors)

    by_reason = Counter(ex[5].split(" (")[0] for ex in exceptions)
    print("\nAtwater >15% exceptions summary:")
    for reason, cnt in by_reason.most_common():
        print(f"  {cnt:3d}  {reason}")
    if args.list_exceptions or len(exceptions) <= 80:
        print("\nAtwater >15% exception list:")
        for fid, name, kcal, calc, pct, reason in sorted(exceptions, key=lambda x: -x[4]):
            print(f"  {fid:12s} | {pct:5.1f}% | kcal={kcal:5.1f} calc={calc:5.1f} | {name} -- {reason}")

    if errors:
        print(f"\nFAILED with {len(errors)} error(s):", file=sys.stderr)
        for err in errors[:60]:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(1)

    print("\nALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
