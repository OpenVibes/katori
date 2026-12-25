"""From a person's numbers to a day's targets. Plain formulas, shown as text next to every value."""

from __future__ import annotations

from typing import Any

from .nutrients import DECIMALS, tidy

ACTIVITY = {"sitting": 1.2, "light": 1.375, "moderate": 1.55, "active": 1.725, "very_active": 1.9}
SEX = {"male": 5, "female": -161, "other": -78}
BODY = ("sex", "birth_year", "height_cm", "weight_kg", "activity")
DEFAULTS: dict[str, Any] = {"sex": None, "birth_year": None, "height_cm": None, "weight_kg": None, "activity": None, "goal": "keep",
                            "rate_kg_week": 0.5, "diet": "non-veg", "protein_per_kg": 1.2, "carbs_share": 60, "own": {}}
ADULT = 18
NOT_ADULT = "The energy formula is for adults, so there is no calorie target under 18. You can set your own number."
NO_REST = "These numbers don't make a resting energy above 0, so there is no calorie target."
ORDER = ("kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "water_g", "sodium_mg", "sugar_g", "iron_mg", "calcium_mg", "b12_ug", "vitd_ug")


def complete(p: dict[str, Any]) -> bool:
    return all(p.get(k) is not None for k in BODY)


def _target(nutrient: str, value: float, how: str, kind: str = "aim", source: str = "formula") -> dict[str, Any]:
    decimals = DECIMALS.get(nutrient, 1) if source == "mine" or nutrient == "protein_g" else 0
    value = tidy(value, decimals)  # type: ignore[assignment]
    return {"nutrient": nutrient, "value": value, "kind": kind, "from": source, "how": how}


def work_out(profile: dict[str, Any], year: int) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """(targets, the sums as text, warnings) for a day in `year`."""
    p = DEFAULTS | profile
    own: dict[str, float] = p["own"]
    got: dict[str, dict[str, Any]] = {"sodium_mg": _target("sodium_mg", 2000, "the usual upper limit", "max")}
    text: list[str] = []
    warnings: list[str] = []
    if complete(p):
        age, kg, cm, add = year - p["birth_year"], p["weight_kg"], p["height_cm"], SEX[p["sex"]]
        rest = 10 * kg + 6.25 * cm - 5 * age + add
        kcal: float | None = None
        if age >= ADULT and rest > 0:
            used = rest * ACTIVITY[p["activity"]]
            text = [f"10 × {kg:g} + 6.25 × {cm:g} − 5 × {age} {'+' if add > 0 else '−'} {abs(add)} = {tidy(rest, 0)} kcal at rest",
                    f"× {ACTIVITY[p['activity']]:g} ({p['activity'].replace('_', ' ')}) = {tidy(used, 0)} kcal"]
            change = {"lose": -1, "keep": 0, "gain": 1}[p["goal"]] * 1100 * p["rate_kg_week"]
            kcal, how = used + change, f"{tidy(rest, 0)} kcal at rest × {ACTIVITY[p['activity']]:g}"
            if change:
                sign = "−" if change < 0 else "+"
                how += f" {sign} {abs(change):g}"
                text.append(f"{sign} {abs(change):g} to {p['goal']} {p['rate_kg_week']:g} kg a week = {tidy(kcal, 0)} kcal")
            if kcal < rest:
                kcal, how = rest, "kept at your resting energy"
                text.append(f"Never below rest: {tidy(rest, 0)} kcal")
            got["kcal"] = _target("kcal", kcal, how)
        elif "kcal" not in own:
            warnings.append(NOT_ADULT if age < ADULT else NO_REST)
        kcal = own.get("kcal", kcal)
        protein = p["protein_per_kg"] * kg
        got["protein_g"] = _target("protein_g", protein, f"{p['protein_per_kg']:g} g × {kg:g} kg")
        text.append(f"Protein {p['protein_per_kg']:g} g × {kg:g} kg = {tidy(protein)} g = {tidy(4 * protein, 0)} kcal")
        if kcal is not None:
            left, share = kcal - 4 * protein, p["carbs_share"]
            if left >= 0:
                got["carbs_g"] = _target("carbs_g", left * share / 100 / 4, f"{share} % of the {tidy(left, 0)} kcal after protein, ÷ 4")
                got["fat_g"] = _target("fat_g", left * (100 - share) / 100 / 9, f"{100 - share} % of the {tidy(left, 0)} kcal after protein, ÷ 9")
                text.append(f"The other {tidy(left, 0)} kcal: {share} % carbs (÷ 4), {100 - share} % fat (÷ 9)")
            elif not ("carbs_g" in own and "fat_g" in own):
                warnings.append(f"{tidy(kcal, 0)} kcal can't hold {tidy(protein)} g protein, so carbs and fat have no target.")
            got["fibre_g"] = _target("fibre_g", 14 * kcal / 1000, "14 g per 1000 kcal")
        got["water_g"] = _target("water_g", 2000 if p["sex"] == "female" else 2500, "a common daily amount, water in food included")
    for n, value in own.items():
        got[n] = _target(n, value, "your own number", "max" if n == "sodium_mg" else "aim", "mine")
    return [got[n] for n in ORDER if n in got], text, warnings

