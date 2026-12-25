"""What the review of 25 December found, each as a small test."""

from __future__ import annotations

import io
import json
import os
import sqlite3
import stat
import subprocess
import threading
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from katori import cli, routes, words
from katori.config import REPO_DATA
from katori.db import DB
from katori.nutrients import mentions_amount
from katori.tables import read
from katori.worker import Workers

from .conftest import EMAIL, MAN, PASSWORD, ROTI, jpeg, wait_for

DEPLOY = Path(__file__).parent.parent / "server" / "deploy.sh"
SHIPPED = Path("/app/data") if Path("/app/data").is_dir() else REPO_DATA
FAKES = {
    # Like the real one: what follows the host is one line for the shell there, which starts in the home folder.
    "ssh": 'shift; cd "$FAKE_HOME"; HOME="$FAKE_HOME" exec bash -c "$*"',
    "rsync": 'echo "rsync $*" >> "$FAKE_HOME/calls"',
    "docker": 'case "$*" in *inspect*) echo same;; *) echo "1 passed";; esac',
    "curl": 'echo "curl $*" >> "$FAKE_HOME/calls"; echo katori',
}


def typed(s, text):
    return [(i["name"], i["count"], i["grams"]) for i in s.post("/meals", {"words": text})["items"]]


# ---- 1: the settings reach the server

@pytest.mark.skipif(not DEPLOY.exists(), reason="the image has no deploy script")
def test_deploy_sends_the_settings_and_asks_the_right_port(tmp_path):
    here, home, bin_ = tmp_path / "katori", tmp_path / "home", tmp_path / "bin"
    for d in (here / "server", home, bin_):
        d.mkdir(parents=True)
    (here / "server/deploy.sh").write_text(DEPLOY.read_text().replace("/tmp/katori-tests.log", str(tmp_path / "log")))
    for name, body in FAKES.items():
        (bin_ / name).write_text(f"#!/bin/bash\n{body}\n")
        (bin_ / name).chmod(0o755)

    def deploy() -> str:
        env = {"PATH": f"{bin_}:{os.environ['PATH']}", "FAKE_HOME": str(home), "KATORI_DIR": "apps/katori"}
        r = subprocess.run(["bash", str(here / "server/deploy.sh"), "my-server"], env=env, capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stdout + r.stderr
        return r.stdout

    there = home / "apps/katori/server/.env"
    assert "No server/.env: running with the defaults (UTC, no alerts)." in deploy() and not there.exists()
    assert "127.0.0.1:8670/" in (home / "calls").read_text()
    (here / "server/.env").write_text("KATORI_TZ=Asia/Kolkata\nKATORI_PORT=8699\n")
    assert "No server/.env" not in deploy()
    assert there.read_text() == "KATORI_TZ=Asia/Kolkata\nKATORI_PORT=8699\n" and stat.S_IMODE(there.stat().st_mode) == 0o600
    assert "127.0.0.1:8699/" in (home / "calls").read_text()
    (here / "server/.env").unlink()
    assert "No server/.env" not in deploy() and there.exists()          # the server keeps its own


def test_an_unusable_data_folder_is_one_sentence(tmp_path, monkeypatch, capsys):
    (tmp_path / "file").write_text("")
    monkeypatch.setenv("KATORI_DATA", str(tmp_path / "file" / "data"))
    assert cli.main(["serve"]) == 1
    said = capsys.readouterr().err
    assert said.count("\n") == 1 and "KATORI_DATA" in said


# ---- 2: only Katori's own files are swept

def test_the_sweep_leaves_other_pictures_alone(make, tmp_path):
    folder = tmp_path / "Pictures"
    folder.mkdir()
    ours = ["0123456789abcdef01234567-full.jpg", "0123456789abcdef01234567-thumb.jpg"]
    theirs = ["IMG-20231225-WA0001.jpg", "trip-full.jpg", "cat.jpg", "0123456789abcdef01234567-print.jpg"]
    for name in ours + theirs:
        (folder / name).write_bytes(b"x")
        os.utime(folder / name, (time.time() - 90000,) * 2)
    Workers(make(photos=folder).core).clean()
    assert sorted(p.name for p in folder.iterdir()) == sorted(theirs)


# ---- 3, 4, 5: typed words

def test_a_number_in_a_foods_name_is_no_amount(s):
    assert typed(s, "2% milk") == [("Milk, low fat (2%)", 1, 250)] and typed(s, "1 glass 2% milk") == [("Milk, low fat (2%)", 1, 250)]
    assert typed(s, "2% milk and 2 roti") == [("Milk, low fat (2%)", 1, 250), ("Roti", 2, 90)]
    assert typed(s, "1% milk") == [] and typed(s, "3.5 % milk") == []
    assert typed(s, "half fry") == typed(s, "half fried egg") == [("Fried egg", 1, 46)]
    assert typed(s, "2 half fried eggs") == [("Fried egg", 2, 92)] and typed(s, "half boiled egg") == []
    assert typed(s, "half fried egg, half roti") == [("Fried egg", 1, 46), ("Roti", .5, 22.5)]
    s.post("/foods", {"name": "3 bean salad", "per100": {"kcal": 100}})
    s.ok("PUT", "/portions", json={"food": "mine:1", "unit": "serving", "grams": 80})
    assert typed(s, "3 bean salad") == [("3 bean salad", 1, 80)] and typed(s, "2 serving 3 bean salad") == [("3 bean salad", 2, 160)]
    assert words.read("½ boiled egg").count == .5


def test_no_general_sizes_for_light_foods(s):
    assert typed(s, "1 cup popcorn") == [] and typed(s, "1 bowl murmura") == [] and typed(s, "2 tbsp murmura") == [("Puffed rice", 2, 30)]
    assert typed(s, "1 cup murmura") == [("Puffed rice", 1, 14)] and typed(s, "1 bowl dal") == [("Dal tadka", 1, 250)]
    r = s.post("/meals", {"items": [{"name": "popcorn", "count": 1, "unit": "bowl"}]}, headers=s.key("full"), status=400)
    assert r["detail"] == "How many grams is one bowl of Popcorn? Send grams."
    mine = s.post("/foods", {"name": "Light murmura", "based_on": "usda:12", "strength": .9})["id"]
    s.post("/meals", {"items": [{"food": mine, "count": 1, "unit": "plate"}]}, status=400)


def test_shipped_portions_and_milk():
    foods, portions = read(SHIPPED)
    size, names = {(f, u): g for f, u, g, _ in portions}, {a: f for f in foods for a in f["aliases"]}
    for name, unit, low, high in (("popcorn", "cup", 6, 12), ("murmura", "bowl", 10, 30), ("chips", "bowl", 20, 60), ("papad", "plate", 10, 40),
                                  ("makhana", "bowl", 20, 60), ("peanuts", "katori", 70, 110), ("almonds", "cup", 130, 150)):
        assert low <= size[names[name]["id"], unit] <= high, name
    assert names["toned milk"]["per100"]["fat_g"] == pytest.approx(3, abs=.3)
    assert names["double toned milk"]["per100"]["fat_g"] == pytest.approx(1.5, abs=.6)


@pytest.mark.parametrize("mine,other", [("चना", "चीनी"), ("दाल", "दिल"), ("রুটি", "রাটা")])
def test_vowel_signs_count(s, mine, other):
    s.post("/foods", {"name": mine, "per100": {"kcal": 164}})
    assert typed(s, f"100 g {other}") == [] and typed(s, f"100 g {mine}") == [(mine, None, 100)]
    assert typed(s, f"100 g {mine}।") == [(mine, None, 100)] and s.get("/foods", params={"q": mine})["foods"][0]["name"] == mine
    assert s.core.foods.find("Rotí")["id"] == "dish:roti"


# ---- 6: nutrient numbers in text

def test_nutrient_amounts_with_the_name_first(s):
    for bad in ("Protein: 40 g, calories: 650", "Calories 900 today", "kcal: 300", "Shake, protein 40 g", "Protein is about 40g", "protein: 40",
                "fat (12 g)", "vitamin D 5 µg", "B12: 2 ug", "energy ~ 500", "650 kilocalories", "High protein: 40 g", "low calorie, calories 90"):
        assert mentions_amount(bad), bad
    for good in ("high protein", "low calorie", "2 eggs", "High protein, 2 eggs", "Low calorie: 2 roti", "sugar: 2 tsp", "Low fat, 200 ml",
                 "protein shake 300 ml", "High-protein curd 150 g", "salt to taste", "Couldn't see under the rice, 1 katori",
                 "low fat 200 g curd", "No sugar 200 g curd", "Low calories: 2 roti", "zero cal 300 ml cola", "less energy 2 roti"):
        assert not mentions_amount(good), good
    key = s.key()
    s.post("/suggestions", {"text": "Calories 900, protein: 40 g left"}, headers=key, status=400)
    m = s.photo()
    claim = s.post(f"/meals/{m['id']}/take", headers=key)["claim"]
    item = {"food": "dish:roti", "count": 2, "unit": "piece", "confidence": "high"}
    for body in ({"items": [item], "note": "Protein: 40 g"}, {"items": [{"name": "Shake, protein 40 g", "grams": 200, "confidence": "low"}]}):
        s.post(f"/meals/{m['id']}/answer", body | {"claim": claim}, headers=key, status=400)
    assert s.post(f"/meals/{m['id']}/answer", {"items": [item], "note": "Looks high protein", "claim": claim}, headers=key)["note"]


# ---- 7: an error of the database doesn't hold a meal for ever

def broken(*_a, **_k):
    raise sqlite3.OperationalError("database or disk is full")


def test_a_local_answer_that_cant_be_saved(s, monkeypatch):
    s.patch("/settings", {"analysis": "local"})
    m, w = s.photo(), Workers(s.core)
    monkeypatch.setattr(s.core.local, "ask", lambda *_: ([{"name": "roti", "count": 2, "unit": "piece", "confidence": "high"}], None, ""))
    monkeypatch.setattr(s.core.plate, "put_items", broken)
    w.local()
    got = s.get(f"/meals/{m['id']}")
    assert (got["status"], got["analysis"]["reason"]) == ("failed", "local_failed")
    s.post(f"/meals/{m['id']}/analyse")
    with monkeypatch.context() as down:
        down.setattr(s.core.flow, "local_failed", broken)               # not even the failure can be saved
        with pytest.raises(sqlite3.OperationalError):
            w.local()
    assert s.get(f"/meals/{m['id']}")["analysis"]["step"] == "local"
    s.tick(60)
    assert s.get(f"/meals/{m['id']}")["analysis"]["step"] == "local"    # the model may still be at it
    s.tick(600)
    assert s.get(f"/meals/{m['id']}")["analysis"]["step"] == "local_queue"
    monkeypatch.undo()
    monkeypatch.setattr(s.core.local, "ask", lambda *_: ([{"name": "roti", "count": 2, "unit": "piece", "confidence": "high"}], None, ""))
    w.local()
    assert s.get(f"/meals/{m['id']}")["totals"]["kcal"] == 270


# ---- 8: words go with what is deleted for good

def test_nothing_of_a_deleted_meal_is_left_in_the_changes(s):
    m = s.photo("PRIVATE dinner")
    s.patch(f"/meals/{m['id']}", {"words": "PRIVATE too"})
    s.ok("DELETE", f"/meals/{m['id']}?forever=1")
    assert "PRIVATE" not in json.dumps(s.core.db.q("SELECT * FROM activity"))
    rows = s.get("/changes")["changes"]
    assert {r["title"] for r in rows} == {"Lunch"} and rows[0]["kind"] == "katori.meal.deleted" and not rows[0]["can_undo"]


def test_unsent_alerts_lose_the_words_too(make):
    s = make(notify_url="http://127.0.0.1:9", notify_key="test", agent_wait_s=60)
    m, other = s.photo("PRIVATE dinner"), s.photo("still here")
    s.tick(120)
    unsent = lambda: json.dumps(s.core.db.q("SELECT * FROM notify_outbox"))       # noqa: E731
    assert "PRIVATE" in unsent() and "still here" in unsent()
    s.ok("DELETE", f"/meals/{m['id']}?forever=1")
    assert "PRIVATE" not in unsent() and "still here" in unsent() and s.get(f"/meals/{other['id']}")


def test_the_trash_takes_the_words_along(s):
    gone = [s.photo("PRIVATE dinner"), s.meal(ROTI)]
    kept = s.photo("still here")
    f = s.post("/favourites", {"meal_id": gone[1]["id"], "name": "PRIVATE breakfast"})
    g = s.post("/suggestions", {"text": "PRIVATE advice"}, headers=s.key())
    for path in (f"/meals/{gone[0]['id']}", f"/favourites/{f['id']}", f"/suggestions/{g['id']}"):
        s.ok("DELETE", path)
    s.now.forward(31 * 86400)
    Workers(s.core).clean()
    left = json.dumps(s.core.db.q("SELECT * FROM activity"), ensure_ascii=False)
    assert "PRIVATE" not in left and "still here" in left and s.get(f"/meals/{kept['id']}")["words"] == "still here"


# ---- 9: corrections do what they say

def test_another_unit_teaches_nothing_and_none_is_an_error(s):
    m = s.meal(ROTI)
    path = f"/meals/{m['id']}/items/{m['items'][0]['id']}"
    r = s.patch(path, {"unit": "g", "grams": 90})
    assert r["learned"] is None and s.get("/portions")["portions"] == [] and r["meal"]["items"][0]["unit"] is None
    assert s.patch(path, {"unit": "piece", "count": 3})["meal"]["items"][0]["grams"] == 135
    for body in ({"unit": "piece", "count": 0}, {"count": 0}, {"unit": "g", "count": 0}):
        assert s.patch(path, body, status=400)
    assert s.get(f"/meals/{m['id']}")["items"][0]["count"] == 3
    assert s.patch(path, {"grams": 120})["learned"]["portion"]["grams"] == 40


# ---- 10: impossible bodies and foods

def test_no_adult_numbers_for_children_or_the_impossible(s):
    for year in (2027, 2099, 1905):
        assert s.patch("/profile?dry=1", MAN | {"birth_year": year}, status=400)["detail"] == "Check the year of birth."
    child = s.patch("/profile", MAN | {"birth_year": 2014, "height_cm": 150, "weight_kg": 40})
    aims = {t["nutrient"]: t["value"] for t in child["targets"]}
    assert not {"kcal", "carbs_g", "fat_g", "fibre_g"} & set(aims) and aims["protein_g"] == 48
    assert len(child["warnings"]) == 1 and "adults" in child["warnings"][0] and "kcal" not in s.get("/day")["left"]
    own = s.patch("/profile", {"own": {"kcal": 1800}})
    assert own["warnings"] == [] and {t["nutrient"]: t["value"] for t in own["targets"]}["kcal"] == 1800
    s.patch("/profile", {"own": {"kcal": 100}}, status=400)
    assert "kcal" in {t["nutrient"] for t in s.patch("/profile?dry=1", {"birth_year": 2008, "own": {"kcal": None}})["targets"]}
    tiny = s.patch("/profile?dry=1", {"sex": "female", "birth_year": 1910, "height_cm": 80, "weight_kg": 20, "own": {"kcal": None}})
    assert "kcal" not in {t["nutrient"] for t in tiny["targets"]} and len(tiny["warnings"]) == 1


def test_a_version_has_the_limits_of_a_label(s):
    assert "900 kcal" in s.post("/foods?dry=1", {"name": "Rich ghee", "based_on": "usda:6", "strength": 1.5}, status=400)["detail"]
    assert s.post("/foods", {"name": "Same ghee", "based_on": "usda:6", "strength": 1})["per100"]["kcal"] == 900
    assert s.post("/foods", {"name": "Rich dal", "based_on": "dish:dal-tadka", "strength": 1.5})["per100"]["kcal"] == 165


# ---- 11: small holes at the door

def test_only_a_bearer_token_replaces_the_header(s):
    del s.c.headers["X-Katori"]
    for value in ("Basic eDp5", "x"):
        assert "X-Katori" in s.post("/water", {"ml": 250}, headers={"Authorization": value}, status=403)["detail"]


def test_odd_input_is_the_callers_mistake(s):
    pid = s.photo()["photo"]["id"]
    for q in ("exp=²&sig=x", "exp=9999999999&sig=é", f"exp={'9' * 5000}&sig=x"):
        s.get(f"/photos/{pid}/full?{q}", status=403)
    for date in ("0001-01-01", "9999-12-31"):
        s.get("/range", params={"from": date, "to": date}, status=400)
        s.get("/day", params={"date": date}, status=400)
        s.post("/meals", {"words": "2 roti", "eaten_at": date}, status=400)
        s.post("/weights", {"kg": 70, "at": date + "T00:00:00+14:00"}, status=400)
    for body in ('{"email": "\\ud800@example.com", "password": "x"}', '{"email": "%s", "password": "\\ud800"}' % EMAIL):
        r = s.c.post("/api/v1/auth/login", content=body, headers={"Content-Type": "application/json"})
        assert r.status_code in (401, 422)


def test_a_strangers_tries_dont_lock_the_owner_out(s):
    stranger = TestClient(s.app, client=("100.64.0.9", 50000))
    right, wrong = {"email": EMAIL, "password": PASSWORD}, {"email": EMAIL, "password": "nope"}
    assert [stranger.post("/api/v1/auth/login", json=wrong).status_code for _ in range(11)] == [401] * 10 + [429]
    assert stranger.post("/api/v1/auth/login", json=right).status_code == 429
    s.post("/auth/login", right)


# ---- extras: photos with a second picture inside, streams after signing out

def test_the_first_picture_of_two(s):
    b = io.BytesIO()
    Image.new("RGB", (900, 600), (200, 30, 30)).save(b, "MPO", save_all=True, append_images=[Image.new("RGB", (300, 200), (30, 30, 200))])
    assert Image.open(io.BytesIO(b.getvalue())).n_frames == 2
    p = s.ok("POST", "/meals", files={"photo": ("phone.jpg", b.getvalue(), "image/jpeg")})["photo"]
    assert (p["width"], p["height"]) == (900, 600)
    kept = Image.open(io.BytesIO(s.c.get(p["links"]["full"]).content))
    assert kept.format == "JPEG" and kept.getpixel((450, 300))[0] > 150


@pytest.mark.parametrize("how", ["sign out", "delete the key", "quiet"])
def test_a_stream_ends_with_its_token(live, monkeypatch, how):
    s = live(fake=True)
    auth, api = s.app.state.auth, f"{s.url}/api/v1"
    monkeypatch.setattr(routes, "BEAT_S", 0.3 if how == "quiet" else 25)
    mine = {"Authorization": "Bearer " + (s.key("read") if how == "delete the key" else auth.issue(s.uid, "session")[0])}
    got, ended = [], threading.Event()

    def listen() -> None:
        with httpx.stream("GET", f"{api}/stream", headers=mine, timeout=10) as r:
            got.extend(x for x in r.iter_lines() if x.startswith("data: "))
        ended.set()

    threading.Thread(target=listen, daemon=True).start()
    wait_for(lambda: got)
    row = s.core.db.one("SELECT * FROM tokens ORDER BY id DESC LIMIT 1")
    auth._touch.clear()                 # a request would make the session longer now
    time.sleep(0.7)
    assert not ended.is_set() and s.core.db.one("SELECT * FROM tokens WHERE id=?", (row["id"],)) == row
    auth.revoke(row["id"], row["kind"])
    if how != "quiet":
        httpx.post(f"{api}/water", headers=s.session, json={"ml": 250})
    assert ended.wait(5) and len(got) == 1 and "hello" in got[0]


def test_only_the_owner_of_the_folder_can_read_the_database(tmp_path):
    path = tmp_path / "katori.sqlite"
    path.touch(0o644)                   # as the first version left it
    DB(path).x("INSERT INTO meta(key,value) VALUES('x','1')")
    assert {f.stat().st_mode & 0o777 for f in tmp_path.glob("katori.sqlite*")} == {0o600}
