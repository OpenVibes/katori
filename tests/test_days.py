"""Targets, days, averages and undo: the worked examples of contract section 10."""

from __future__ import annotations

import pytest

from .conftest import DAL, MAN, ROTI

PEOPLE = {
    "T20": (MAN, 2556, 84, 333, 99),
    "T21": (MAN | {"weight_kg": 72}, 2587, 86.4, 336, 100),
    "T22": (MAN | {"goal": "lose", "rate_kg_week": 0.5}, 2006, 84, 250, 74),
    "T23": ({"sex": "female", "birth_year": 1991, "height_cm": 162, "weight_kg": 60, "activity": "sitting", "goal": "lose",
             "rate_kg_week": 0.5}, 1277, 72, 148, 44),
    "T24": ({"sex": "other", "birth_year": 1986, "height_cm": 180, "weight_kg": 80, "activity": "light", "goal": "gain",
             "rate_kg_week": 0.25}, 2540, 96, 323, 96),
}


def targets(got) -> dict:
    return {t["nutrient"]: t["value"] for t in got["targets"]}


@pytest.mark.parametrize("name", PEOPLE)
def test_t20_to_t24_formulas(s, name):
    person, kcal, protein, carbs, fat = PEOPLE[name]
    dry = s.patch("/profile?dry=1", person)
    assert s.get("/profile")["profile"]["complete"] is False
    got = s.patch("/profile", person)
    for answer in (dry, got):
        assert [targets(answer)[n] for n in ("kcal", "protein_g", "carbs_g", "fat_g")] == [kcal, protein, carbs, fat]
    if name == "T23":
        assert next(t for t in got["targets"] if t["nutrient"] == "kcal")["how"] == "kept at your resting energy"
    if name == "T20":
        assert got["formula"][:2] == ["10 × 70 + 6.25 × 175 − 5 × 30 + 5 = 1649 kcal at rest", "× 1.55 (moderate) = 2556 kcal"]


def test_t25_targets_belong_to_days(s):
    s.now.set("2026-12-24T08:00:00")
    s.patch("/profile", MAN)
    s.now.set("2026-12-25T08:00:00")
    s.post("/weights", {"kg": 72})
    change = s.change()
    protein = lambda day: targets(s.get(f"/day?date={day}"))["protein_g"]           # noqa: E731
    assert (protein("2026-12-25"), protein("2026-12-24"), protein("2026-12-01")) == (86.4, 84, 84)
    s.post("/weights", {"kg": 90, "at": "2026-12-18T08:00:00"})                     # entered late: changes nothing
    assert protein("2026-12-25") == 86.4
    s.undo(change)
    assert protein("2026-12-25") == 84 and [w["kg"] for w in s.get("/weights")["weights"]] == [70, 90]


def test_t26_averages_leave_out_empty_days(s):
    # 21 December 2026 is a Monday
    s.meal({"food": "dish:roti", "grams": 800}, eaten_at="2026-12-21T13:00:00")
    s.meal({"food": "dish:roti", "grams": 1000}, eaten_at="2026-12-23T13:00:00")
    s.meal({"food": "dish:roti", "grams": 10}, eaten_at="2026-12-25T09:00:00")
    r = s.get("/range?from=2026-12-21&to=2026-12-23")
    assert (r["averages"]["protein_g"], r["days_counted"], r["days_in_range"], r["today_left_out"]) == (90, 2, 3, False)
    r = s.get("/range?from=this week")
    assert (r["averages"]["protein_g"], r["today_left_out"], r["days_in_range"]) == (90, True, 5)
    assert s.get("/range?from=today")["averages"]["protein_g"] == 1
    assert r["averages"]["vitd_ug"] is None and r["unknown"]["vitd_ug"] == 2
    assert r["top_foods"][0] == {"food": "dish:roti", "name": "Roti", "times": 3, "grams": 1810}


def test_protein_streak_looks_back_past_the_range(s):
    s.patch("/profile", MAN)
    for day, grams in ((20, 100), (21, 760), (22, 800), (23, 800), (24, 760)):      # 90 % of 84 g is 75.6 g
        s.meal({"food": "dish:roti", "grams": grams}, eaten_at=f"2026-12-{day}T13:00:00")
    assert s.get("/range?from=yesterday")["protein_streak"] == 4
    s.meal({"food": "dish:roti", "grams": 900})
    assert s.get("/range?from=yesterday")["protein_streak"] == 5


def test_no_room_for_the_protein(s):
    s.patch("/profile", MAN)
    for path in ("/profile?dry=1", "/profile"):
        assert s.patch(path, {"own": {"kcal": 300}}, status=400)["detail"] == "300 kcal can't hold 84 g protein."
    s.patch("/profile", {"own": {"kcal": 400}})
    got = s.patch("/profile", {"weight_kg": 120})
    assert got["warnings"] and "carbs_g" not in targets(got) and targets(got)["kcal"] == 400
    got = s.patch("/profile", {"own": {"kcal": None, "iron_mg": 18}})
    assert not got["warnings"] and targets(got)["iron_mg"] == 18 and "kcal" not in got["profile"]["own"]


def test_without_a_profile(s):
    d = s.get("/day")
    assert [t["nutrient"] for t in d["targets"]] == ["sodium_mg"] and d["gap"] is None and d["totals"]["kcal"] == 0


def test_water_counts_food_and_drinks(s):
    s.meal(ROTI, DAL)
    s.post("/water", {"ml": 250})
    d = s.get("/day")
    assert d["totals"]["water_g"] == 391 and d["water"]["drunk_ml"] == 250
    s.undo(s.change()) if "X-Change-Id" in s.last.headers else s.ok("DELETE", f"/water/{d['water']['entries'][0]['id']}")
    assert s.get("/day")["water"]["drunk_ml"] == 0


def test_suggestions(s):
    key = s.key()
    for n in range(4):
        s.post("/suggestions", {"text": f"Idea {n}", "foods": [{"food": "usda:1", "grams": 100}]}, headers=key)
    got = s.get("/day")["suggestions"]
    assert [x["text"] for x in got] == ["Idea 3", "Idea 2", "Idea 1"] and got[0]["foods"][0]["protein_g"] == 18
    assert s.post("/suggestions", {"text": "Eat 27 g protein"}, headers=key, status=400)["detail"].startswith("Leave the numbers out")
    s.post("/suggestions", {"text": "Old", "day": "2026-12-20"}, headers=key, status=400)


def test_undo_of_simple_things(s):
    s.patch("/profile", MAN)
    s.patch("/profile", {"goal": "lose"})
    change = s.change()
    s.patch("/profile", {"diet": "veg"})
    newer = s.change()
    assert s.undo(change, status=409)["detail"] == "Changed again since then. Undo the newer change first."
    s.undo(newer)
    s.undo(change)
    p = s.get("/profile")["profile"]
    assert (p["goal"], p["diet"], p["weight_kg"]) == ("keep", "egg", 70)
    m = s.meal(ROTI)
    s.undo(s.change())
    assert s.get("/meals")["meals"] == [] and s.get(f"/meals/{m['id']}")["deleted_at"]
    s.now.forward(31 * 86400)
    row = s.get("/changes?kinds=katori.meal")["changes"][0]
    assert row["can_undo"] is False and s.undo(row["id"], status=409)["detail"] == "This can't be undone any more."


def test_undo_rights(s):
    mine, theirs = s.key("analyse", "Claude"), s.key("analyse", "Codex")
    s.post("/suggestions", {"text": "Something green"}, headers=mine)
    change = s.change()
    s.undo(change, headers=theirs, status=403)
    assert s.undo(change, headers=mine)["change"]["undone"] is False
    listed = {c["id"]: c for c in s.get("/changes")["changes"]}
    assert listed[change]["undone"] and not listed[change]["can_undo"] and listed[change]["actor"] == {"type": "agent", "name": "Claude", "via": "api"}
