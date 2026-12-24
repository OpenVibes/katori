"""The rules for food: every worked example of contract section 8, against the small table of section 15."""

from __future__ import annotations

import pytest

from katori import words
from katori.foods import words_of
from katori.nutrients import mentions_amount, tidy

from .conftest import DAL, MAN, ROTI


def answer(s, meal, *items, key=None, status=200):
    key = key or s.key()
    claim = s.post(f"/meals/{meal['id']}/take", headers=key)["claim"]
    return s.post(f"/meals/{meal['id']}/answer", {"claim": claim, "items": [{"confidence": "high", **i} for i in items]}, headers=key, status=status)


def test_t1_t2_grams_to_nutrients_and_unknown(s):
    m = s.meal(ROTI, DAL)
    assert {k: m["totals"][k] for k in ("kcal", "protein_g", "carbs_g", "fat_g")} == {"kcal": 435, "protein_g": 18, "carbs_g": 75, "fat_g": 8.1}
    assert m["totals"]["iron_mg"] == 2.7 and m["totals"]["vitd_ug"] is None and m["totals"]["b12_ug"] == 0
    assert m["unknown"] == {"iron_mg": 1, "vitd_ug": 2} and m["title"] == "Roti, Dal tadka" and m["slot"] == "lunch"
    assert m["items"][0]["nutrients"]["water_g"] == 27 and m["items"][1]["unknown"] == ["iron_mg", "vitd_ug"]


def test_t3_dish_from_ingredients(s):
    f = s.get("/foods/dish:thin-dal")
    assert (f["per100"]["kcal"], f["per100"]["protein_g"], f["per100"]["water_g"], f["per100"]["iron_mg"]) == (88, 4.8, 80, None)
    assert "iron_mg" in f["partial"]


def test_t4_t5_my_portion_beats_the_analysers_grams(s):
    roti = {"name": "roti", "count": 2, "unit": "piece", "grams": 84}
    i = answer(s, s.photo(), roti)["items"][0]
    assert (i["grams"], i["grams_from"], i["unit_grams"]) == (84, "seen", 42)
    s.ok("PUT", "/portions", json={"food": "dish:roti", "unit": "piece", "grams": 40})
    i = answer(s, s.photo(), roti)["items"][0]
    assert (i["grams"], i["grams_from"], i["nutrients"]["kcal"]) == (80, "mine", 240)
    i = answer(s, s.photo(), {"name": "roti", "grams": 120})["items"][0]
    assert (i["grams"], i["count"], i["unit"], i["unit_grams"]) == (120, None, None, None)


def test_t6_t7_t8_corrections(s):
    m = answer(s, s.photo(), {"food": "dish:roti", "count": 3, "unit": "piece"})
    path = f"/meals/{m['id']}/items/{m['items'][0]['id']}"
    assert m["totals"]["kcal"] == 405
    r = s.patch(path, {"count": 2})
    i = r["meal"]["items"][0]
    assert (i["grams"], i["nutrients"]["kcal"], r["learned"], i["checked"], i["confidence"]) == (90, 270, None, True, None)
    r = s.patch(path, {"grams": 80})
    assert r["meal"]["totals"]["kcal"] == 240 and r["learned"]["portion"]["grams"] == 40 and r["learned"]["was"] is None
    assert r["meal"]["items"][0]["grams_from"] == "person"
    assert s.meal({"food": "dish:roti", "count": 3, "unit": "piece"})["items"][0]["grams"] == 120
    r = s.patch(path, {"grams": 100})
    assert r["learned"]["portion"]["grams"] == 50 and r["learned"]["was"] == 40
    s.undo(r["learned"]["change_id"])
    assert s.get("/portions")["portions"][0]["grams"] == 40 and s.get(f"/meals/{m['id']}")["items"][0]["grams"] == 100
    assert s.patch(path, {"grams": 60, "learn": False})["learned"] is None
    assert s.get("/portions")["portions"][0]["grams"] == 40


def test_t9_my_version_of_a_dish(s):
    dry = s.post("/foods?dry=1", {"name": "Home dal", "based_on": "dish:dal-tadka", "strength": 0.8}, status=200)
    assert s.get("/foods?kind=mine")["foods"] == []
    f = s.post("/foods", {"name": "Home dal", "based_on": "dish:dal-tadka", "strength": 0.8})
    for got in (dry, f):
        assert (got["per100"]["kcal"], got["per100"]["protein_g"], got["per100"]["water_g"]) == (88, 4.8, 81)
    assert tidy(100 - 0.8 * 24) == 80.8 and f["portions"][0]["grams"] == 150
    m = s.meal({"food": f["id"], "count": 1, "unit": "katori"})
    s.patch(f"/foods/{f['id']}", {"strength": 1.2})
    assert s.get(f"/meals/{m['id']}")["totals"]["kcal"] == 132          # keeps the values it was saved with
    s.ok("DELETE", f"/foods/{f['id']}")
    assert s.get(f"/meals/{m['id']}")["totals"]["kcal"] == 132


def test_t10_a_food_the_tables_dont_have(s):
    m = answer(s, s.photo(), {"name": "Jackfruit curry", "grams": 150}, ROTI)
    assert m["items"][0]["food"] is None and m["items"][0]["nutrients"]["kcal"] is None
    assert m["unknown"]["kcal"] == 1 and m["totals"]["kcal"] == 270


def test_t11_typed_words(s):
    m = s.post("/meals", {"words": "2 roti, 1 katori dal"})
    assert [i["grams"] for i in m["items"]] == [90, 150] and m["totals"]["kcal"] == 435
    assert (m["status"], m["analysis"]["path"], m["analysis"]["step"]) == ("estimate", "words", "done")
    s.patch("/settings", {"analysis": "agent"})
    m = s.post("/meals", {"words": "2 roti and some of mum's curry"})
    assert m["status"] == "analysing" and m["items"] == [] and m["totals"]["kcal"] is None
    m = s.post("/meals", {"words": "2 eggs and a glass of milk + 1/2 katori dal, 30g paneer"})
    assert [(i["name"], i["grams"], i["confidence"]) for i in m["items"]] == [
        ("Egg, boiled", 100, "high"), ("Milk", 250, "high"), ("Dal tadka", 75, "high"), ("Paneer", 30, "high")]
    assert s.post("/meals", {"words": "dal"})["items"][0]["confidence"] == "medium"


@pytest.mark.parametrize("text,want", [
    ("2 roti", ("roti", 2, None, None)), ("half a katori dal", ("dal", .5, "katori", None)), ("1½ cups of milk", ("milk", 1.5, "cup", None)),
    ("do roti", ("roti", 2, None, None)), ("1 small bowl dahi", ("dahi", 1, "katori", None)), ("200 ml milk", ("milk", None, None, 200)),
    ("0.5 kg paneer", ("paneer", None, None, 500)), ("2 chammach ghee", ("ghee", 2, "tsp", None)), ("1 1/2 plate poha", ("poha", 1.5, "plate", None)),
    ("a banana", ("banana", 1, None, None)), ("dal", ("dal", None, None, None)), ("1/0 roti", None), ("12", None)])
def test_reading_one_part(text, want):
    got = words.read(text)
    assert (got and (got.food, got.count, got.unit, got.grams)) == want


def test_t12_same_as_yesterdays(s):
    s.meal(ROTI, slot="breakfast", eaten_at="2026-12-24T08:00:00")
    m = s.post("/meals", {"words": "same as yesterday's breakfast"})
    assert m["items"][0]["grams"] == 90 and m["status"] == "confirmed" and m["source"] == "copy"
    assert s.post("/meals", {"words": "same as yesterday's dinner"}, status=400)["detail"] == "No dinner yesterday to copy."


def test_t13_confirming(s):
    m = answer(s, s.photo(), ROTI, DAL)
    assert m["status"] == "estimate"
    a, b = (i["id"] for i in m["items"])
    assert s.patch(f"/meals/{m['id']}/items/{a}", {"count": 1})["meal"]["status"] == "estimate"
    assert s.patch(f"/meals/{m['id']}/items/{b}", {"count": 2})["meal"]["status"] == "confirmed"
    assert s.patch(f"/meals/{m['id']}", {"confirmed": False})["status"] == "estimate"
    assert s.patch(f"/meals/{m['id']}", {"confirmed": True})["status"] == "confirmed"


def test_t27_fill_the_gap(s):
    s.patch("/profile", MAN | {"own": {"protein_g": 38, "kcal": 900}, "protein_per_kg": 0.6})
    chana, eggs = {"food": "dish:chana", "count": 1, "unit": "katori"}, {"food": "usda:2", "count": 2, "unit": "piece"}
    for n in (1, 2, 3):
        s.meal({"food": "usda:1", "grams": 150}, chana, eggs, eaten_at=f"2026-12-2{n}T13:00:00")
    gap = s.get("/day")["gap"]
    assert [(o["name"], o["protein_g"], o["kcal"]) for o in gap["options"]] == [("Paneer", 27, 450), ("Chana", 14, 260), ("Egg, boiled", 12.6, 155)]
    assert gap["left"] == 38 and gap["text"] == "38 g protein left" and not gap["at_most"]
    s.patch("/profile", {"diet": "veg"})
    assert "Egg, boiled" not in [o["name"] for o in s.get("/day")["gap"]["options"]]


def test_gap_when_little_or_much_is_unknown(s):
    s.patch("/profile", MAN)
    base = s.post("/foods", {"name": "Mystery", "per100": {"kcal": 100}})
    s.meal({"food": "dish:chana", "grams": 1000}, {"food": base["id"], "grams": 100})
    d = s.get("/day")
    assert d["left"]["protein_g"] is None and d["gap"]["at_most"] and d["gap"]["text"] == "At most 14 g protein left"
    s.meal({"food": base["id"], "grams": 100})
    assert s.get("/day")["gap"] is None


def test_t30_undo_of_a_correction_and_what_it_taught(s):
    lunch, dinner = s.meal(ROTI), s.meal(ROTI, slot="dinner")
    s.patch(f"/meals/{lunch['id']}/items/{lunch['items'][0]['id']}", {"grams": 80})
    first = s.change()
    s.patch(f"/meals/{dinner['id']}/items/{dinner['items'][0]['id']}", {"grams": 100})
    second = s.change()
    r = s.undo(first, status=409)
    assert r["detail"] == "Your portion for Roti was changed again since then. Undo that first."
    assert s.get(f"/meals/{lunch['id']}")["items"][0]["grams"] == 80
    s.undo(second)
    assert s.get("/portions")["portions"][0]["grams"] == 40
    again = s.undo(first)["change"]
    assert s.get("/portions")["portions"] == [] and s.get(f"/meals/{lunch['id']}")["items"][0]["grams"] == 90
    s.undo(again["id"])                                                  # an undo can be undone too
    assert s.get("/portions")["portions"][0]["grams"] == 40 and s.get(f"/meals/{lunch['id']}")["items"][0]["grams"] == 80


def test_t31_a_weight_without_a_unit(s):
    m = answer(s, s.photo(), {"name": "dal tadka", "grams": 84})
    path = f"/meals/{m['id']}/items/{m['items'][0]['id']}"
    assert s.patch(path, {"count": 2}, status=400)["detail"] == "Choose a unit first."
    r = s.patch(path, {"grams": 80})
    assert (r["learned"]["portion"]["unit"], r["learned"]["portion"]["grams"]) == ("serving", 80)
    i = s.patch(path, {"unit": "katori", "count": 2})["meal"]["items"][0]
    assert (i["grams"], i["unit_grams"], i["count"]) == (300, 150, 2)


def test_t32_left_is_unknown_when_a_food_is(s):
    s.patch("/profile", MAN)
    s.post("/foods", {"name": "Mystery", "per100": {"kcal": 100}})
    s.meal(ROTI, DAL, {"name": "Mystery", "grams": 100})
    d = s.get("/day")
    assert (d["totals"]["protein_g"], d["unknown"]["protein_g"], d["left"]["protein_g"], d["left"]["kcal"]) == (18, 1, None, 2021)
    empty = s.get("/day?date=2026-12-20")
    assert empty["totals"]["protein_g"] == 0 and empty["left"]["protein_g"] == 84


def test_swapping_a_food_teaches_what_was_mixed_up(s):
    key = s.key()
    m = answer(s, s.photo(), {"name": "dal", "grams": 150}, key=key)
    i = s.patch(f"/meals/{m['id']}/items/{m['items'][0]['id']}", {"food": "dish:chana"})["meal"]["items"][0]
    assert (i["name"], i["grams"], i["nutrients"]["kcal"]) == ("Chana", 150, 195)
    task = s.post(f"/meals/{s.photo()['id']}/take", headers=key)
    assert task["often_wrong"] == [{"said": "dal", "was": "Chana", "times": 1}]


def test_favourites_and_copies(s):
    m = s.meal(ROTI, DAL)
    f = s.post("/favourites", {"meal_id": m["id"], "name": "Usual"})
    assert (f["kcal"], f["protein_g"]) == (435, 18)
    for body in ({"favourite_id": f["id"]}, {"copy_of": m["id"]}):
        got = s.post("/meals", body)
        assert got["totals"]["kcal"] == 435 and got["status"] == "confirmed"
    s.ok("DELETE", f"/favourites/{f['id']}")
    assert s.get("/favourites")["favourites"] == []


def test_search_and_bounds(s):
    s.meal({"food": "usda:3", "count": 1, "unit": "glass"})
    assert [f["name"] for f in s.get("/foods")["foods"]] == ["Milk"]
    assert s.get("/foods?q=dal")["foods"][0]["name"] == "Dal tadka"
    assert s.get("/foods?q=boiled egg")["foods"][0]["usual"] == {"count": 1, "unit": "piece", "grams": 50}
    assert s.get("/foods?q=chicken&diet=veg")["foods"] == []
    assert s.get("/foods?from=yesterday")["foods"] == []
    assert s.post("/meals", {"items": [{"food": "dish:roti", "count": 0, "unit": "piece"}]}, status=400)["detail"] == "Delete the food instead."
    assert "Send grams" in s.post("/meals", {"items": [{"food": "dish:roti", "count": 1, "unit": "plate"}]}, status=400)["detail"]
    assert s.post("/meals", {"items": [{"food": "usda:77", "grams": 10}]}, status=400)["detail"].startswith("There is no food")


def test_a_food_called_exactly_that_comes_first(s):
    foods = s.core.foods
    for f in list(foods._all()[0].values()):
        for name in [f["name"], *f["aliases"]]:
            first = foods.search(name, limit=1)["foods"][0]
            assert "".join(words_of(name)) in ["".join(words_of(n)) for n in [first["name"], *first["aliases"]]], (name, first["name"])


def test_labels_are_only_for_the_person(s):
    label = {"name": "Granola", "per100": {"kcal": 450, "protein_g": 9}}
    assert s.post("/foods", label, headers=s.key("full"), status=403)["code"] == "session_only"
    assert s.post("/foods", {"name": "X", "per100": {"protein_g": 9}}, status=400)["detail"] == "Calories per 100 g are needed."
    f = s.post("/foods", label)
    assert f["per100"]["carbs_g"] is None and "carbs_g" in f["partial"]
    s.patch("/foods/dish:roti", {"name": "Mine"}, status=409)


def test_nutrient_amounts_in_text():
    for bad in ("about 300 kcal", "27 g of protein", "20g fat", "5 mg iron"):
        assert mentions_amount(bad)
    for good in ("150 g paneer", "2 eggs", "Low fat milk 200 ml", "No vegetables yet today."):
        assert not mentions_amount(good)


def test_the_closest_food_for_the_local_model(s):
    assert s.core.foods.within("creamy paneer cubes")["id"] == "usda:1"
    assert s.core.foods.within("paneer curry") is None and s.core.foods.within("sliced banana")["name"] == "Banana"
    assert s.core.foods.within("thin yellow dal tadka")["id"] == "dish:dal-tadka"


def test_a_dry_food_on_a_plate_is_the_cooked_one(s):
    assert s.post("/meals", {"words": "1 katori masoor"})["totals"]["kcal"] == 174
    assert s.core.foods.find("lentils dry")["id"] == "usda:5"
