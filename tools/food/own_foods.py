"""Own-estimate food rows for Indian staples where USDA lacks a clean match."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OwnFood:
    id: str
    name: str
    aliases: tuple[str, ...]
    group: str
    state: str
    diet: str
    nutrients: dict[str, float | None]
    source: str = "own_estimate"


# Only values supported by published Indian labels are populated.
# Unreported or conflicting nutrients stay None (empty cell, never 0).
OWN_FOODS: tuple[OwnFood, ...] = (
    OwnFood(
        id="own:paneer",
        name="Paneer",
        aliases=("indian cottage cheese", "chenna", "chhena", "malai paneer", "raw paneer"),
        group="dairy",
        state="prepared",
        diet="veg",
        # Supported by Amul (312/20/4/24, Ca 480, Na 24), Mother Dairy (309/18.5/2.5/25, Na 10-66),
        # and Milky Mist (283/16.1/5.1/22, Ca 529, Na 125). Sodium left empty because labels disagree.
        nutrients={
            "kcal": 303.0,
            "protein_g": 18.5,
            "carbs_g": 3.8,
            "fat_g": 23.7,
            "fibre_g": 0.0,
            "sugar_g": 3.8,
            "sodium_mg": None,
            "iron_mg": None,
            "calcium_mg": 490.0,
            "b12_ug": None,
            "vitd_ug": None,
            "water_g": None,
        },
    ),
    OwnFood(
        id="own:instant-noodles-dry",
        name="Instant masala noodles, dry",
        aliases=("dry maggi", "raw maggi", "maggi pack"),
        group="grains",
        state="dry",
        diet="veg",
        # Supported by Nestle India Maggi 2-Minute Masala Noodles back-of-pack label.
        nutrients={
            "kcal": 384.0,
            "protein_g": 8.2,
            "carbs_g": 59.6,
            "fat_g": 12.5,
            "fibre_g": None,
            "sugar_g": 1.8,
            "sodium_mg": 1000.0,
            "iron_mg": None,
            "calcium_mg": None,
            "b12_ug": None,
            "vitd_ug": None,
            "water_g": None,
        },
    ),
    OwnFood(
        id="own:whey-protein",
        name="Whey protein powder",
        aliases=("whey protein", "whey", "protein powder", "whey isolate"),
        group="dairy",
        state="dry",
        diet="veg",
        # Supported by Optimum Nutrition Gold Standard (370-400 kcal, 75-80 g P, 4-8 g C, 3-4 g F)
        # and MuscleBlaze 100% Whey / Biozyme (394 kcal, 72-80 g P, 7.5-12 g C, 3.3-6.3 g F).
        nutrients={
            "kcal": 382.0,
            "protein_g": 76.0,
            "carbs_g": 8.0,
            "fat_g": 5.0,
            "fibre_g": 0.0,
            "sugar_g": None,
            "sodium_mg": None,
            "iron_mg": None,
            "calcium_mg": None,
            "b12_ug": None,
            "vitd_ug": None,
            "water_g": None,
        },
    ),
)

OWN_FOODS_BY_ID: dict[str, OwnFood] = {f.id: f for f in OWN_FOODS}
