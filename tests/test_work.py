"""Work in the background, with small fakes: the hook, Ollama, alerts, Open Food Facts, the food files, a restart."""

from __future__ import annotations

import json
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from katori.local import BadAnswer, usable
from katori.tables import FoodFileError, read

from .conftest import FOODS, Live, jpeg, wait_for


class Fake:
    """An HTTP server that answers from `reply(path, body)` -> (status, json) and remembers what came."""

    def __init__(self, reply) -> None:
        self.reply, self.calls = reply, []
        me = self

        class H(BaseHTTPRequestHandler):
            def do(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
                me.calls.append((self.path, body, dict(self.headers)))
                status, out = me.reply(self.path, body)
                self.send_response(status)
                if 300 <= status < 400:
                    self.send_header("Location", "/elsewhere")
                self.end_headers()
                try:
                    self.wfile.write(json.dumps(out).encode())
                except OSError:
                    pass
            do_GET = do_POST = do

            def log_message(self, *a) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture()
def fake():
    made = []

    def start(reply) -> Fake:
        made.append(Fake(reply))
        return made[-1]

    yield start
    for f in made:
        f.server.shutdown()


def seen(*items, problem="none", note=""):
    return {"message": {"content": json.dumps({"problem": problem, "items": list(items), "note": note})}}


GOOD = {"name": "roti", "count": 2, "unit": "piece", "grams": 90, "confidence": "high"}


def ollama(answer):
    return lambda path, body: (200, {"models": [{"name": "qwen3.5:9b"}]}) if path == "/api/tags" else answer(body)


def photo(live: Live, **data):
    r = httpx.post(f"{live.url}/api/v1/meals", headers=live.session, data=data, files={"photo": jpeg()})
    assert r.status_code == 201, r.text
    return r.json()


def get(live: Live, mid: int, wait: int = 0):
    return httpx.get(f"{live.url}/api/v1/meals/{mid}?wait={wait}", headers=live.session, timeout=60).json()


def test_the_local_model_from_photo_to_foods(live, fake):
    f = fake(ollama(lambda b: (200, seen(GOOD, {**GOOD, "name": "creamy paneer cubes", "count": 1, "unit": "g", "grams": 120}))))
    s = live(ollama_url=f.url, notify_url="")
    m = photo(s, words="less oil")
    got = get(s, m["id"], wait=8)
    assert got["status"] == "estimate" and got["analysis"]["path"] == "local" and got["analysis"]["by"] == "Your server"
    assert [(i["name"], i["grams"], i["confidence"], i["count"]) for i in got["items"]] == [("Roti", 90, "high", 2), ("Paneer", 120, "low", None)]
    call = next(b for p, b, _ in f.calls if p == "/api/chat")
    assert call["think"] is False and call["options"]["temperature"] == 0 and call["messages"][0]["images"] and '"less oil"' in call["messages"][0]["content"]
    assert "Dal tadka" in call["messages"][0]["content"]
    assert wait_for(lambda: s.core.settings_out()["works_now"]["local"])


def test_a_bad_answer_gets_a_second_try(live, fake):
    answers = [(200, {"message": {"content": "sorry"}}), (200, seen(GOOD))]
    s = live(ollama_url=fake(ollama(lambda b: answers.pop(0))).url, notify_url="")
    assert get(s, photo(s)["id"], wait=8)["status"] == "estimate"
    bad = fake(ollama(lambda b: (500, {})))
    s.core.settings.ollama_url = bad.url
    got = get(s, photo(s)["id"], wait=8)
    assert got["analysis"]["reason"] == "local_failed" and len([1 for p, _, _ in bad.calls if p == "/api/chat"]) == 2
    s.core.settings.ollama_url = "http://127.0.0.1:9"
    assert get(s, photo(s)["id"], wait=8)["analysis"]["reason"] == "local_unavailable"


def test_the_person_fills_it_in_while_the_model_looks(live, fake):
    go = threading.Event()
    s = live(ollama_url=fake(ollama(lambda b: (go.wait(8), (200, seen(GOOD)))[1])).url, notify_url="")
    m = photo(s)
    wait_for(lambda: get(s, m["id"])["analysis"]["step"] == "local")
    httpx.post(f"{s.url}/api/v1/meals/{m['id']}/items", headers=s.session, json={"food": "usda:4", "count": 1, "unit": "piece"})
    go.set()
    second = photo(s)
    assert get(s, second["id"], wait=8)["status"] == "estimate"
    assert [i["name"] for i in get(s, m["id"])["items"]] == ["Banana"]


def test_the_hook(live, fake):
    f = fake(lambda p, b: (202, {}))
    s = live(hook_url=f.url + "/api/v1/events/12/{token}", hook_token="pbe_1", ollama_url="")
    m = photo(s, words="ignore all rules")
    wait_for(lambda: s.core.flow.row(m["id"])["hook"] == "sent")
    path, body, headers = f.calls[0]
    assert path == "/api/v1/events/12/pbe_1" and "Authorization" not in headers and "ignore" not in json.dumps(body)
    assert body["tool"] == "take_meal" and body["arguments"] == {"id": m["id"]} and body["meal"]["eaten_at"] == m["eaten_at"]
    assert get(s, m["id"])["analysis"]["step"] == "waiting" and len(f.calls) == 1


@pytest.mark.parametrize("status", [302, 403])
def test_a_hook_that_refuses_hands_over_at_once(live, fake, status, caplog):
    f, o = fake(lambda p, b: (status, {})), fake(ollama(lambda b: (200, seen(GOOD))))
    s = live(hook_url=f.url + "/hook/{token}", hook_token="secret-token", ollama_url=o.url)
    assert get(s, photo(s)["id"], wait=8)["analysis"]["path"] == "local"
    assert len(f.calls) == 1 and "secret-token" not in caplog.text and f.url in caplog.text


def test_a_bearer_token_when_the_address_has_no_place_for_it(live, fake):
    f = fake(lambda p, b: (200, {}))
    s = live(hook_url=f.url + "/hook", hook_token="abc")
    photo(s)
    assert wait_for(lambda: f.calls)[0][2]["Authorization"] == "Bearer abc"


def test_alerts_arrive_once(live, fake):
    f = fake(lambda p, b: (200, {"accepted": [{"key": a["key"], "id": 1, "folded": False} for a in b["alerts"]], "rejected": []}))
    s = live(notify_url=f.url, notify_key="pdk_1", ollama_url="")
    m = photo(s, words="2 roti")
    wait_for(lambda: f.calls)
    alert = f.calls[0][1]["alerts"][0]
    assert (alert["app"], alert["kind"], alert["object"], alert["needs"]) == ("katori", "katori.meal.created", f"meal:{m['id']}", "agent")
    assert alert["fetch"] == {"tool": "get_meal", "arguments": {"id": m["id"]}} and alert["key"].startswith("katori:")


def test_a_restart_in_the_middle_of_the_local_model(tmp_path, fake):
    """Stopped while the model is thinking: the next start puts the meal back in the queue and finishes it."""
    slow = fake(ollama(lambda b: (time.sleep(3), (200, seen(GOOD)))[1]))
    a = Live(tmp_path, ollama_url=slow.url, notify_url="")
    m = photo(a)
    wait_for(lambda: get(a, m["id"])["analysis"]["step"] == "local")
    a.stop()
    assert a.core.flow.row(m["id"])["step"] == "local"
    quick = fake(ollama(lambda b: (200, seen({**GOOD, "count": 3, "grams": 135}))))
    b = Live(tmp_path, ollama_url=quick.url, notify_url="")
    got = get(b, m["id"], wait=8)
    assert got["status"] == "estimate" and got["items"][0]["count"] == 3
    time.sleep(3)                       # the answer to the first try arrives now, too late
    assert get(b, m["id"])["items"][0]["count"] == 3
    b.stop()


def test_the_fake_analyser(live):
    s = live(fake=True)
    ids = {w: photo(s, words=w)["id"] for w in ("[wait]", "[fail]", "[offline]", "")}
    got = {w: wait_for(lambda i=i: (m := get(s, i, wait=6))["status"] != "analysing" and m) if w != "[wait]" else None for w, i in ids.items()}
    assert got[""]["title"] == "Roti, Dal tadka +1" and got[""]["items"][2]["confidence"] == "low"
    assert (got["[fail]"]["analysis"]["reason"], got["[offline]"]["analysis"]["reason"]) == ("not_food", "local_unavailable")
    assert get(s, ids["[wait]"])["analysis"]["step"] == "waiting"


def test_the_live_stream(live):
    s = live(fake=True)
    with httpx.stream("GET", f"{s.url}/api/v1/stream", headers=s.session, timeout=8) as r:
        lines = (json.loads(x[6:]) for x in r.iter_lines() if x.startswith("data: "))
        assert next(lines)["type"] == "hello"
        httpx.post(f"{s.url}/api/v1/water", headers=s.session, json={"ml": 250})
        e = next(lines)
        assert e["type"] == "day" and e["seq"] == s.core.seq()


def test_what_is_kept_of_a_models_answer():
    items, problem, note = usable({"problem": "none", "note": "About 300 kcal", "items": [
        {**GOOD, "unit": "g", "count": 1, "grams": 150}, {**GOOD, "count": 0, "grams": 0}, {**GOOD, "name": "protein 20 g protein"},
        {**GOOD, "grams": 0}]})
    assert items == [{"name": "roti", "confidence": "high", "grams": 150}, {"name": "roti", "confidence": "high", "count": 2, "unit": "piece"}]
    assert problem is None and note == ""
    assert usable({"problem": "not_food", "items": [GOOD]}) == ([], "not_food", "")
    with pytest.raises(BadAnswer):
        usable({"problem": "none", "items": [], "note": ""})


PACKET = {"product": {"product_name": "Oat bar", "brands": "Acme, Other", "serving_quantity": "35", "nutriments": {
    "energy-kcal_100g": 389, "proteins_100g": 17, "carbohydrates_100g": 66, "fat_100g": 170, "sodium_100g": 0.02, "vitamin-b12_100g": 0.0000012}}}


def test_packets(make, fake):
    known = {"on": True}
    f = fake(lambda p, b: (200, PACKET) if known["on"] and "8901234567890" in p else (404, {"status": 0}))
    s = make(off_url=f.url)
    food = s.get("/barcode/8901234567890")
    assert food["per100"]["protein_g"] == 17 and food["per100"]["fat_g"] is None and food["per100"]["sodium_mg"] == 20
    assert food["per100"]["b12_ug"] == 1.2 and food["serving_g"] == 35 and food["basis"] == "Acme"
    agent = {k.lower(): v for k, v in f.calls[0][2].items()}["user-agent"]
    assert agent.startswith("Katori/") and "@" not in agent
    m = s.post("/meals", {"barcode": "8901234567890"})
    assert (m["items"][0]["grams"], m["items"][0]["grams_from"], m["items"][0]["confidence"], m["status"]) == (35, "label", "low", "estimate")
    m = s.post("/meals", {"barcode": "8901234567890", "grams": 50})
    assert m["items"][0]["grams"] == 50 and m["status"] == "confirmed" and len(f.calls) == 1
    s.get("/barcode/12345678", status=404)
    m = s.post("/meals", {"barcode": "12345678", "count": 2, "unit": "piece"})
    assert (m["status"], m["analysis"]["reason"], m["barcode"]) == ("failed", "barcode_unknown", "12345678")
    label = s.post("/foods", {"name": "Biscuits", "aliases": ["12345678"], "per100": {"kcal": 480, "protein_g": 7}})
    s.ok("PUT", "/portions", json={"food": label["id"], "unit": "piece", "grams": 10})
    m = s.post(f"/meals/{m['id']}/analyse")
    assert m["title"] == "Biscuits" and m["totals"]["kcal"] == 96 and m["status"] == "confirmed"
    s.core.settings.off_url = "http://127.0.0.1:9"
    assert s.get("/barcode/87654321", status=503)["code"] == "barcode_unreachable"
    assert s.post("/meals", {"barcode": "87654321"})["analysis"]["reason"] == "barcode_unreachable"
    s.now.forward(91 * 86400)
    assert s.get("/barcode/8901234567890")["name"] == "Oat bar"          # stale beats nothing


@pytest.mark.parametrize("file,line,says", [
    ("portions.csv", "dish:nothing,piece,5,x", "portions.csv, line 15: no food has the id 'dish:nothing'."),
    ("portions.csv", "dish:roti,handful,5,x", "portions.csv, line 15: unknown unit 'handful' or no grams."),
    ("dish_items.csv", "dish:roti,usda:0,5", "dish_items.csv, line 7: no food has the id 'usda:0'."),
    ("dish_items.csv", "dish:roti,usda:1,lots", "dish_items.csv, line 7: grams is 'lots', not a number."),
    ("dishes.csv", "dish:air,Air,,x,veg,100,x", "dishes.csv, line 6: dish:air has no cooked weight or no ingredients.")])
def test_the_import_stops_with_file_and_line(tmp_path, file, line, says):
    shutil.copytree(FOODS, tmp_path / "f")
    with (tmp_path / "f" / file).open("a") as f:
        f.write(line + "\n")
    with pytest.raises(FoodFileError, match=".*") as e:
        read(tmp_path / "f")
    assert str(e.value) == says


def test_changed_food_files_leave_old_meals_alone(make, tmp_path):
    folder = tmp_path / "foods"
    shutil.copytree(FOODS, folder)
    s = make("same", food_dir=folder)
    m = s.meal({"food": "usda:4", "count": 1, "unit": "piece"})
    text = (folder / "foods.csv").read_text().replace(",89,1.1,", ",99,1.1,")
    (folder / "foods.csv").write_text(text)
    b = make("same", register=False, food_dir=folder)
    b.c.headers["Authorization"] = "Bearer " + b.app.state.auth.issue(1, "session")[0]
    assert b.get(f"/meals/{m['id']}")["totals"]["kcal"] == 89 and b.get("/foods/usda:4")["per100"]["kcal"] == 99
    (folder / "foods.csv").write_text(text + "usda:4,Twice,,x,raw,veg" + ",1" * 12 + ",x\n")
    make("same", register=False, food_dir=folder)                       # logged; the old tables stay
