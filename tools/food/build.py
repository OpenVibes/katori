#!/usr/bin/env python3
"""Build data/foods.csv from USDA FoodData Central archives + own_estimate foods."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

from aliases import build_aliases
from curation import curate_foods
from diet import classify_diet
from own_foods import OWN_FOODS
from sources import NUTRIENT_COLUMNS, ensure_archives, load_foundation, load_sr_legacy

HEADER: tuple[str, ...] = (
    "id",
    "name",
    "aliases",
    "group",
    "state",
    "diet",
    *NUTRIENT_COLUMNS,
    "source",
)


def _fmt(val: float | None, decimals: int = 2) -> str:
    if val is None:
        return ""
    rounded = round(val, decimals)
    if rounded == 0:
        return "0"
    return f"{rounded:.{decimals}f}".rstrip("0").rstrip(".")


def build(cache_dir: Path, out_path: Path, force_download: bool = False) -> None:
    foundation_zip, sr_zip = ensure_archives(cache_dir, force=force_download)
    foundation = load_foundation(foundation_zip)
    sr_legacy = load_sr_legacy(sr_zip)
    curated = curate_foods(foundation, sr_legacy)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    by_group: Counter[str] = Counter()
    by_source: Counter[str] = Counter()
    by_diet: Counter[str] = Counter()
    with_aliases = 0
    empty_cells = 0

    rows_to_write: list[tuple[str, str, list[str]]] = []

    for food, name, group, state in curated:
        diet = classify_diet(food.fdc_id, food.description, group)
        alias_str = build_aliases(food.fdc_id, food.description, name)
        if alias_str:
            with_aliases += 1
        row = [f"usda:{food.fdc_id}", name, alias_str, group, state, diet]
        for col in NUTRIENT_COLUMNS:
            val = food.nutrients.get(col)
            decimals = 1 if col in ("kcal", "sodium_mg", "calcium_mg") else 2
            cell = _fmt(val, decimals=decimals)
            if cell == "":
                empty_cells += 1
            row.append(cell)
        row.append(food.source)
        rows_to_write.append((group, name.lower(), row))
        by_group[group] += 1
        by_source[food.source] += 1
        by_diet[diet] += 1

    for own in OWN_FOODS:
        alias_str = "|".join(own.aliases)
        if alias_str:
            with_aliases += 1
        row = [own.id, own.name, alias_str, own.group, own.state, own.diet]
        for col in NUTRIENT_COLUMNS:
            val = own.nutrients.get(col)
            decimals = 1 if col in ("kcal", "sodium_mg", "calcium_mg") else 2
            cell = _fmt(val, decimals=decimals)
            if cell == "":
                empty_cells += 1
            row.append(cell)
        row.append(own.source)
        rows_to_write.append((own.group, own.name.lower(), row))
        by_group[own.group] += 1
        by_source[own.source] += 1
        by_diet[own.diet] += 1

    rows_to_write.sort(key=lambda item: (item[0], item[1], item[2][0]))

    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(HEADER)
        for _, _, row in rows_to_write:
            writer.writerow(row)

    print(f"Wrote {len(rows_to_write)} foods to {out_path}")
    print(f"  Sources : {dict(by_source)}")
    print(f"  Diets   : {dict(by_diet)}")
    print(f"  Aliases : {with_aliases} foods tagged with Indian/common aliases")
    print(f"  Unknowns: {empty_cells} empty nutrient cells (never imputed as 0)")
    print("  Groups  :")
    for group, count in sorted(by_group.items()):
        print(f"    {group:12s} {count:4d}")


def main() -> None:
    tool_dir = Path(__file__).resolve().parent
    repo_root = tool_dir.parent.parent
    parser = argparse.ArgumentParser(description="Build Katori foods.csv from USDA FDC archives.")
    parser.add_argument("--cache-dir", type=Path, default=tool_dir / ".cache")
    parser.add_argument("--out", type=Path, default=repo_root / "data" / "foods.csv")
    parser.add_argument("--download", action="store_true", help="Re-download USDA zips.")
    args = parser.parse_args()
    build(args.cache_dir, args.out, force_download=args.download)


if __name__ == "__main__":
    main()
