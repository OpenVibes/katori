"""Contract v2 checks for portions, alias uniqueness, and names_test.csv."""

from __future__ import annotations

import csv
import re
from pathlib import Path

CONTRACT_UNITS: frozenset[str] = frozenset({
    "piece",
    "slice",
    "katori",
    "bowl",
    "glass",
    "cup",
    "plate",
    "tbsp",
    "tsp",
    "serving",
    "g",
})
REQUIRED_PORTION_COLS = ("id", "unit", "grams", "basis")
REQUIRED_GENERAL_UNITS = ("katori", "glass", "cup", "tbsp", "tsp", "plate", "bowl")
REQUIRED_NAMES_COLS = ("typed", "expected_id")


def normalize_name(text: str) -> str:
    """Match CONTRACT.md §8: ignore case, spaces/punctuation, and plural s/es."""
    cleaned = re.sub(r"[^a-z0-9]+", "", text.lower())
    if len(cleaned) > 4 and cleaned.endswith("es") and cleaned[:-2].endswith(("s", "x", "z", "ch", "sh")):
        return cleaned[:-2]
    if len(cleaned) > 3 and cleaned.endswith("s") and not cleaned.endswith("ss"):
        return cleaned[:-1]
    return cleaned


def _is_liquid_sweet_or_powder(name: str) -> bool:
    nl = name.lower()
    return any(
        k in nl
        for k in (
            "sugar",
            "syrup",
            "honey",
            "molasses",
            "jam",
            "jell",
            "marmalade",
            "butter",
            "cocoa",
            "gelatin",
            "ice cream",
            "frozen yogurt",
            "pudding",
            "sherbet",
            "sorbet",
        )
    )


def check_portions(
    portions_path: Path,
    foods: dict[str, dict[str, str]],
    dishes: dict[str, dict[str, str]],
    errors: list[str],
) -> None:
    with portions_path.open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if tuple(reader.fieldnames or ()) != REQUIRED_PORTION_COLS:
            errors.append(f"portions.csv header mismatch: {reader.fieldnames} (expected {REQUIRED_PORTION_COLS})")
            return
        rows = list(reader)

    seen: set[tuple[str, str]] = set()
    units_by_id: dict[str, list[str]] = {}
    general_units: set[str] = set()
    specific_targets: set[str] = set()

    for idx, row in enumerate(rows, start=2):
        pid = row["id"].strip()
        unit = row["unit"].strip()
        basis = row["basis"].strip()
        if unit not in CONTRACT_UNITS:
            errors.append(f"portions.csv:{idx}: invalid unit {unit!r} for {pid}")
        try:
            g = float(row["grams"])
        except ValueError:
            errors.append(f"portions.csv:{idx}: invalid grams {row['grams']!r}")
            continue
        if g <= 0:
            errors.append(f"portions.csv:{idx}: non-positive grams {g} for {pid}/{unit}")
        if not basis:
            errors.append(f"portions.csv:{idx}: empty basis for {pid}/{unit}")
        if (pid, unit) in seen:
            errors.append(f"portions.csv:{idx}: duplicate ({pid}, {unit})")
        seen.add((pid, unit))

        if pid == "*":
            general_units.add(unit)
        elif pid in foods or pid in dishes:
            specific_targets.add(pid)
            units_by_id.setdefault(pid, []).append(unit)
        else:
            errors.append(f"portions.csv:{idx}: unknown id {pid!r}")

    missing_gen = [u for u in REQUIRED_GENERAL_UNITS if u not in general_units]
    if missing_gen:
        errors.append(f"portions.csv missing general '*' units: {missing_gen}")
    if len(specific_targets) < 150:
        errors.append(f"portions.csv covers only {len(specific_targets)} foods/dishes (< 150)")

    # Manager Rule 3: portions belong to what people count.
    for did, drow in dishes.items():
        grp = drow["group"]
        units = set(units_by_id.get(did, ()))
        if grp in ("bread", "sweet", "snack_fried", "snack_dry", "egg_dish") and "piece" not in units:
            errors.append(f"portions.csv: dish {did} [{grp}] missing 'piece'")
        if grp in ("dal", "sabzi_dry", "sabzi_gravy", "paneer_curry", "nonveg_curry", "rice", "dessert") and "katori" not in units:
            errors.append(f"portions.csv: dish {did} [{grp}] missing 'katori'")
        if grp == "drink" and not ({"glass", "cup"} & units):
            errors.append(f"portions.csv: dish {did} [drink] missing 'glass' or 'cup'")

    for fid, frow in foods.items():
        grp = frow["group"]
        nl = frow["name"].lower()
        state = frow["state"]
        units = set(units_by_id.get(fid, ()))
        if grp in ("baked", "eggs", "fruit", "snacks") and "piece" not in units:
            errors.append(f"portions.csv: food {fid} ({frow['name']}) [{grp}] missing 'piece'")
        if grp == "sweets" and not _is_liquid_sweet_or_powder(frow["name"]) and "piece" not in units:
            errors.append(f"portions.csv: sweet food {fid} ({frow['name']}) missing 'piece'")
        if grp == "dairy" and any(k in nl for k in ("yogurt", "kefir", "curd", "dahi")) and "katori" not in units:
            errors.append(f"portions.csv: curd/yogurt {fid} ({frow['name']}) missing 'katori'")
        if grp == "grains" and state == "cooked" and "rice" in nl and "katori" not in units:
            errors.append(f"portions.csv: cooked rice {fid} ({frow['name']}) missing 'katori'")
        if grp == "pulses" and state == "cooked" and any(k in nl for k in ("dal", "lentil", "bean", "pea", "chickpea", "rajma", "chana", "lobia")) and "katori" not in units:
            errors.append(f"portions.csv: cooked pulse {fid} ({frow['name']}) missing 'katori'")
        if grp == "drinks" and "powder" not in nl and "concentrate" not in nl and not ({"glass", "cup"} & units):
            errors.append(f"portions.csv: drink {fid} ({frow['name']}) missing 'glass' or 'cup'")

    print(
        f"portions.csv  : {len(rows)} rows | {len(specific_targets)} distinct foods/dishes + "
        f"{len(general_units)} general '*' units (all contract units & counting rules OK)"
    )


def check_aliases_and_names_test(
    names_path: Path,
    foods: dict[str, dict[str, str]],
    dishes: dict[str, dict[str, str]],
    errors: list[str],
) -> None:
    """Verify global alias uniqueness across foods+dishes and test data/names_test.csv."""
    index: dict[str, list[str]] = {}
    alias_owner: dict[str, tuple[str, str]] = {}

    for table_name, table in (("dishes.csv", dishes), ("foods.csv", foods)):
        for rid, row in table.items():
            row_seen: set[str] = set()
            candidates = [row["name"]] + [a.strip() for a in row["aliases"].split("|") if a.strip()]
            for term in candidates:
                key = normalize_name(term)
                if not key or key in row_seen:
                    continue
                row_seen.add(key)
                index.setdefault(key, []).append(rid)
                if key in alias_owner:
                    prev_id, prev_term = alias_owner[key]
                    errors.append(
                        f"alias collision on {key!r}: {prev_id} ({prev_term!r}) vs {rid} ({term!r}) in {table_name}"
                    )
                else:
                    alias_owner[key] = (rid, term)

    if not names_path.exists():
        errors.append(f"Missing required {names_path.name}")
        return

    with names_path.open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if tuple(reader.fieldnames or ()) != REQUIRED_NAMES_COLS:
            errors.append(f"names_test.csv header mismatch: {reader.fieldnames}")
            return
        rows = list(reader)

    if len(rows) < 150:
        errors.append(f"names_test.csv has only {len(rows)} rows (< 150 required)")

    passed = 0
    seen_typed: set[str] = set()
    for idx, row in enumerate(rows, start=2):
        typed = row["typed"].strip()
        expected = row["expected_id"].strip()
        key = normalize_name(typed)
        if key in seen_typed:
            errors.append(f"names_test.csv:{idx}: duplicate typed query {typed!r}")
        seen_typed.add(key)
        matches = index.get(key, [])
        if len(matches) != 1:
            errors.append(f"names_test.csv:{idx}: {typed!r} matched {matches} (expected single {expected})")
        elif matches[0] != expected:
            errors.append(f"names_test.csv:{idx}: {typed!r} matched {matches[0]} (expected {expected})")
        else:
            passed += 1

    print(
        f"names_test.csv: {passed}/{len(rows)} matched uniquely | "
        f"{len(alias_owner)} unique normalized names/aliases across foods+dishes"
    )
