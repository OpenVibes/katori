"""Load USDA FoodData Central Foundation and SR Legacy archives."""

from __future__ import annotations

import csv
import io
import json
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

FOUNDATION_FILE = "FoodData_Central_foundation_food_json_2026-10-29.zip"
SR_LEGACY_FILE = "FoodData_Central_sr_legacy_food_csv_2018-04.zip"

FOUNDATION_URL = f"https://fdc.nal.usda.gov/fdc-datasets/{FOUNDATION_FILE}"
SR_LEGACY_URL = f"https://fdc.nal.usda.gov/fdc-datasets/{SR_LEGACY_FILE}"

FOUNDATION_SOURCE = "usda_foundation_2026-10"
SR_LEGACY_SOURCE = "usda_sr_legacy_2018-04"

# Priority order of USDA nutrient IDs per output column.
# Never impute 0 when none of the IDs exist for a food.
NUTRIENT_MAP: dict[str, tuple[int, ...]] = {
    "kcal": (1008, 2048, 2047),
    "protein_g": (1003,),
    "carbs_g": (1005, 1050),
    "fat_g": (1004, 1085),
    "fibre_g": (1079, 2033),
    "sugar_g": (2000, 1063),
    "sodium_mg": (1093,),
    "iron_mg": (1089,),
    "calcium_mg": (1087,),
    "b12_ug": (1178,),
    "vitd_ug": (1114,),
    "water_g": (1051,),
}

ALCOHOL_NUTRIENT_ID = 1018

NUTRIENT_COLUMNS: tuple[str, ...] = tuple(NUTRIENT_MAP.keys())
ALL_WATCHED_IDS: frozenset[int] = frozenset(
    nid for ids in NUTRIENT_MAP.values() for nid in ids
) | {ALCOHOL_NUTRIENT_ID}


@dataclass(frozen=True)
class RawFood:
    fdc_id: int
    description: str
    category: str
    source: str
    nutrients: dict[str, float | None]
    alcohol_g: float | None


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp")
    with urllib.request.urlopen(url, timeout=120) as resp, tmp.open("wb") as out:
        while chunk := resp.read(65536):
            out.write(chunk)
    tmp.replace(dest)


def ensure_archives(cache_dir: Path, force: bool = False) -> tuple[Path, Path]:
    foundation_path = cache_dir / FOUNDATION_FILE
    sr_path = cache_dir / SR_LEGACY_FILE
    if force or not foundation_path.exists():
        _download(FOUNDATION_URL, foundation_path)
    if force or not sr_path.exists():
        _download(SR_LEGACY_URL, sr_path)
    return foundation_path, sr_path


def _extract_nutrients(raw_map: dict[int, float]) -> tuple[dict[str, float | None], float | None]:
    extracted: dict[str, float | None] = {}
    for col, ids in NUTRIENT_MAP.items():
        val: float | None = None
        for nid in ids:
            if nid in raw_map:
                val = raw_map[nid]
                break
        extracted[col] = val
    return extracted, raw_map.get(ALCOHOL_NUTRIENT_ID)


def load_foundation(zip_path: Path) -> list[RawFood]:
    foods: list[RawFood] = []
    with zipfile.ZipFile(zip_path) as zf:
        json_name = next(n for n in zf.namelist() if n.endswith(".json"))
        payload = json.load(zf.open(json_name))
    for item in payload.get("FoundationFoods", []):
        raw_map: dict[int, float] = {}
        for fn in item.get("foodNutrients", []):
            amount = fn.get("amount")
            if amount is None:
                continue
            nid = int(fn["nutrient"]["id"])
            if nid in ALL_WATCHED_IDS:
                raw_map[nid] = float(amount)
        nutrients, alcohol = _extract_nutrients(raw_map)
        category = (item.get("foodCategory") or {}).get("description", "")
        foods.append(
            RawFood(
                fdc_id=int(item["fdcId"]),
                description=str(item["description"]).strip(),
                category=category,
                source=FOUNDATION_SOURCE,
                nutrients=nutrients,
                alcohol_g=alcohol,
            )
        )
    return foods


def load_sr_legacy(zip_path: Path) -> list[RawFood]:
    with zipfile.ZipFile(zip_path) as zf:
        prefix = next(n for n in zf.namelist() if n.endswith("/food.csv")).rsplit("/", 1)[0]

        categories: dict[str, str] = {}
        with zf.open(f"{prefix}/food_category.csv") as fh:
            for row in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8")):
                categories[row["id"]] = row["description"].strip()

        raw_nutrients: dict[int, dict[int, float]] = {}
        with zf.open(f"{prefix}/food_nutrient.csv") as fh:
            for row in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8")):
                amt = row["amount"].strip()
                if not amt:
                    continue
                nid = int(row["nutrient_id"])
                if nid not in ALL_WATCHED_IDS:
                    continue
                fid = int(row["fdc_id"])
                raw_nutrients.setdefault(fid, {})[nid] = float(amt)

        foods: list[RawFood] = []
        with zf.open(f"{prefix}/food.csv") as fh:
            for row in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8")):
                fid = int(row["fdc_id"])
                nutrients, alcohol = _extract_nutrients(raw_nutrients.get(fid, {}))
                foods.append(
                    RawFood(
                        fdc_id=fid,
                        description=row["description"].strip(),
                        category=categories.get(row["food_category_id"], ""),
                        source=SR_LEGACY_SOURCE,
                        nutrients=nutrients,
                        alcohol_g=alcohol,
                    )
                )
    return foods


def load_all_raw_by_id(cache_dir: Path) -> dict[int, RawFood]:
    """Load both archives indexed by fdc_id for verification."""
    foundation_path = cache_dir / FOUNDATION_FILE
    sr_path = cache_dir / SR_LEGACY_FILE
    out: dict[int, RawFood] = {}
    if sr_path.exists():
        for food in load_sr_legacy(sr_path):
            out[food.fdc_id] = food
    if foundation_path.exists():
        for food in load_foundation(foundation_path):
            out[food.fdc_id] = food
    return out
