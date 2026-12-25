"""The twelve nutrients, and the one place where they are scaled, summed and rounded.

Unknown is never zero: a value nobody knows is None, and every sum says how many foods were unknown.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable

NUTRIENTS = ("kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg", "iron_mg", "calcium_mg",
             "b12_ug", "vitd_ug", "water_g")
DECIMALS = {"kcal": 0, "sodium_mg": 0, "calcium_mg": 0, "water_g": 0, "b12_ug": 2, "vitd_ug": 2}
WORDS = {"kcal": "kcal", "protein_g": "protein", "carbs_g": "carbs", "fat_g": "fat", "fibre_g": "fibre", "sugar_g": "sugar",
         "sodium_mg": "sodium", "iron_mg": "iron", "calcium_mg": "calcium", "b12_ug": "B12", "vitd_ug": "vitamin D",
         "water_g": "water"}
Values = dict[str, float | None]
_NAME = r"(?:proteins?|carbs?|carbohydrates?|fats?|fib(?:re|er)|sugars?|sodium|salt|iron|calcium|vitamin\s?d|b\s?-?12)"
_ENERGY = r"(?:kilo|k)?calories|k?cals?|kcals?|kj|energy"
_PLAIN = "".join(rf"(?<!\b{w}[\s-])" for w in ("low", "no", "high", "less", "zero", "full", "reduced"))       # "low fat 200 g curd"
_IS = r"[\s(]*(?:[:=~≈–—-]|\b(?:is|was|are|of|about|around|approx|approximately|roughly|nearly)\b)[\s.~≈]*(?:about\s+|around\s+)?"
_GRAMS = r"\d[\d.,]*\s*(?:g|gm|gms|grams?|mg|µg|μg|ug|mcg)\b"
_AMOUNT = re.compile(
    rf"\b{_NAME}\b{_IS}{_GRAMS}|{_PLAIN}\b{_NAME}[\s(]+{_GRAMS}"           # "protein: 40 g", "protein 40 g"
    rf"|\b{_NAME}\s*[:=]\s*\d[\d.,]*(?!\s*\w)"                             # "protein: 40"
    rf"|\b(?:{_ENERGY})\b{_IS}\d\d|{_PLAIN}\b(?:{_ENERGY})[\s(]+\d\d"      # "calories: 650", "calories 650"
    r"|\d[\d.,]*\s*(k?cals?\b|(?:kilo|k)?calories?\b|kj\b"
    r"|(g|gm|gms|grams?|mg|µg|μg|ug|mcg)\s*(of\s+|more\s+|less\s+)*(protein|carb|fat\b|fats\b|fib(re|er)|sugar|sodium|salt\b"
    r"|iron|calcium|b\s?-?12|vit))", re.I)


def tidy(value: float | None, decimals: int = 1) -> float | int | None:
    """Rounded half up; whole numbers without `.0`."""
    if value is None:
        return None
    got = Decimal(repr(round(value, 9))).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    return int(got) if got == got.to_integral_value() else float(got)


def rounded(values: Values) -> Values:
    return {n: tidy(values.get(n), DECIMALS.get(n, 1)) for n in NUTRIENTS}


def scaled(per100: Values, grams: float) -> Values:
    return {n: None if per100.get(n) is None else per100[n] * grams / 100 for n in NUTRIENTS}  # type: ignore[operator]


def total(parts: Iterable[tuple[Values, Iterable[str]]]) -> tuple[Values, dict[str, int]]:
    """The sum of what is known, and per nutrient how many foods are unknown or only partly known.
    None when nothing is known, or when the known part is 0 while something is unknown."""
    sums: dict[str, float] = {}
    unknown: dict[str, int] = {}
    for values, partial in parts:
        missing = set(partial)
        for n in NUTRIENTS:
            v = values.get(n)
            if v is not None:
                sums[n] = sums.get(n, 0.0) + v
            if v is None or n in missing:
                unknown[n] = unknown.get(n, 0) + 1
    return ({n: None if n not in sums or (unknown.get(n) and not sums[n]) else sums[n] for n in NUTRIENTS},
            {n: unknown[n] for n in NUTRIENTS if n in unknown})


def mentions_amount(text: str) -> bool:
    """Whether a text states a nutrient amount, which only the server may do."""
    return bool(_AMOUNT.search(text or ""))


def dish(ingredients: list[tuple[Values, list[str], float]], cooked: float) -> tuple[Values, list[str]]:
    """Per 100 g of a cooked dish. Weight lost or gained in cooking is water."""
    sums, unknown = total((scaled(v, g), p) for v, p, g in ingredients)
    if sums["water_g"] is not None:
        sums["water_g"] = max(0.0, sums["water_g"] + cooked - sum(g for _, _, g in ingredients))
    return {n: None if sums[n] is None else sums[n] * 100 / cooked for n in NUTRIENTS}, list(unknown)  # type: ignore[operator]


def version(per100: Values, strength: float) -> Values:
    """A thinner or richer version: more or less of everything but water."""
    out = {n: None if per100.get(n) is None else per100[n] * strength for n in NUTRIENTS}  # type: ignore[operator]
    if per100.get("water_g") is not None:
        out["water_g"] = max(0.0, 100 - strength * (100 - per100["water_g"]))  # type: ignore[operator]
    return out


def clean(values: dict[str, Any]) -> Values:
    return {n: values.get(n) for n in NUTRIENTS}
