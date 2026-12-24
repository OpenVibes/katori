"""The path of a meal: every worked example of contract section 9, at the times written there."""

from __future__ import annotations

import threading

import pytest

from katori.db import Conflict
from katori.who import Who

HOOK = "http://my-server:8750/api/v1/events/12/{token}"
ITEMS = [{"food": "dish:roti", "count": 2, "unit": "piece", "confidence": "high"}]


def take(s, mid, key, status=200):
    return s.post(f"/meals/{mid}/take", headers=key, status=status)


def answer(s, mid, key, claim, status=200, **kw):
    return s.post(f"/meals/{mid}/answer", {"claim": claim, "items": ITEMS} | kw, headers=key, status=status)


def local_model(s, mid):
    """What the local worker does, without a model."""
    got = s.core.flow.next_local()
    assert got and got[0]["id"] == mid
    return got[1]


def local_answers(s, mid, claim):
    s.core.flow.answer(Who("app", "Your server", "system"), mid, claim, [{"name": "roti", "count": 1, "unit": "piece", "confidence": "high"}], local=True)


def test_t14_only_one_can_take_it(s):
    s.now.set("2026-12-25T13:05:10")
    mid, key, other = s.photo()["id"], s.key(), s.key(name="Codex")
    t = take(s, mid, key)
    assert t["until"] == "2026-12-25T13:08:10+05:30" and t["photo_url"].startswith("http://testserver/api/v1/photos/")
    r = take(s, mid, other, 409)
    assert r == {"detail": "Claude is on it until 13:08:10.", "code": "taken"}
    got = s.get(f"/meals/{mid}")
    assert got["analysis"]["step"] == "taken" and got["analysis"]["by"] == "Claude" and got["analysis"]["until"] == t["until"]


def test_t14_really_at_the_same_moment(s):
    for _ in range(5):
        mid, results, gate = s.photo()["id"], [], threading.Barrier(8)

        def go(n, mid=mid, results=results, gate=gate):
            gate.wait()
            try:
                results.append(s.core.flow.take(Who("agent", f"A{n}", "mcp", "analyse", n), mid)[1])
            except Conflict as e:
                results.append(e.code)

        threads = [threading.Thread(target=go, args=(n,)) for n in range(8)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        assert results.count("taken") == 7 and sum(r.startswith("clm_") for r in results) == 1


def test_a_claim_only_works_for_the_key_that_took_it(s):
    mid, key, other = s.photo()["id"], s.key(), s.key(name="Codex")
    claim = take(s, mid, key)["claim"]
    assert answer(s, mid, other, claim, 409)["code"] == "taken"
    assert answer(s, mid, key, claim)["status"] == "estimate"


def test_two_answers_with_one_claim(s):
    who, mid = Who("agent", "Claude", "mcp", "analyse", 9), s.photo()["id"]
    claim = s.core.flow.take(who, mid)[1]
    codes, gate = [], threading.Barrier(4)

    def go():
        gate.wait()
        try:
            s.core.flow.answer(who, mid, claim, ITEMS)
            codes.append("ok")
        except Conflict as e:
            codes.append(e.code)

    threads = [threading.Thread(target=go) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(codes) == ["done", "done", "done", "ok"] and len(s.get(f"/meals/{mid}")["items"]) == 1


def test_t15_the_agent_goes_quiet(s):
    s.now.set("2026-12-25T13:00:00")
    mid, key = s.photo()["id"], s.key()
    s.now.set("2026-12-25T13:00:05")
    claim = take(s, mid, key)["claim"]
    s.now.set("2026-12-25T13:03:04")
    s.tick()
    assert s.get(f"/meals/{mid}")["analysis"]["step"] == "taken"
    s.now.set("2026-12-25T13:03:05")
    s.tick()
    assert s.get(f"/meals/{mid}")["analysis"]["step"] == "local_queue"
    mine = local_model(s, mid)
    assert answer(s, mid, key, claim, 409)["code"] == "taken" and take(s, mid, key, 409)["code"] == "taken"
    local_answers(s, mid, mine)
    s.now.set("2026-12-25T13:04:00")
    assert answer(s, mid, key, claim, 409) == {"detail": "Already analysed.", "code": "done"}
    got = s.get(f"/meals/{mid}")
    assert got["items"][0]["count"] == 1 and got["analysis"]["path"] == "local" and got["status"] == "estimate"


def test_t16_late_but_nobody_else_came(s):
    s.patch("/settings", {"analysis": "agent"})
    s.now.set("2026-12-25T13:00:00")
    mid, key = s.photo()["id"], s.key()
    claim = take(s, mid, key)["claim"]
    s.tick(210)
    assert answer(s, mid, key, claim)["status"] == "estimate"


@pytest.mark.parametrize("mode,step", [("agent_then_local", "local_queue"), ("agent", "waiting")])
def test_t17_the_hook_is_refused(make, mode, step):
    s = make(hook_url=HOOK, hook_token="pbe_1")
    s.patch("/settings", {"analysis": mode})
    m = s.photo()
    assert [a["needs"] for a in s.alerts() if a["kind"] == "katori.meal.created"] == ["info"]
    s.core.flow.hook_done(m["id"], 1, accepted=False)
    assert s.get(f"/meals/{m['id']}")["analysis"]["step"] == step
    waiting = [a for a in s.alerts() if a["kind"] == "katori.meal.waiting"]
    assert [(a["needs"], a["actor"]["type"], a["fetch"]) for a in waiting] == (
        [] if step == "local_queue" else [("agent", "me", {"tool": "get_meal", "arguments": {"id": m["id"]}})])


def test_90_seconds_without_an_agent(make):
    s = make(hook_url=HOOK)
    m = s.photo()
    assert m["analysis"]["local_at"] == "2026-12-25T13:06:30+05:30"
    s.core.flow.hook_done(m["id"], 1, accepted=True)
    s.tick(89)
    assert s.get(f"/meals/{m['id']}")["analysis"]["step"] == "waiting"
    s.tick(1)
    assert s.get(f"/meals/{m['id']}")["analysis"]["step"] == "local_queue"


def test_t18_the_person_fills_it_in(s):
    mid, key = s.photo()["id"], s.key()
    claim = take(s, mid, key)["claim"]
    m = s.post(f"/meals/{mid}/items", {"food": "usda:1", "grams": 100})
    assert (m["status"], m["analysis"]["step"], m["items"][0]["checked"]) == ("confirmed", "done", True)
    assert answer(s, mid, key, claim, 409) == {"detail": "The person has filled this in.", "code": "edited"}
    assert take(s, mid, key, 409)["code"] == "edited"


def test_a_failed_meal_filled_in_by_hand_is_out_of_reach(s):
    s.patch("/settings", {"analysis": "agent"})
    mid, key = s.photo()["id"], s.key()
    s.tick(1800)
    got = s.get(f"/meals/{mid}")
    assert (got["status"], got["analysis"]["reason"]) == ("failed", "no_answer")
    assert [m["id"] for m in s.get("/meals/pending", headers=key)["meals"]] == [mid]
    s.post(f"/meals/{mid}/items", {"food": "dish:roti", "count": 1, "unit": "piece"})
    assert s.get("/meals/pending", headers=key)["meals"] == [] and take(s, mid, key, 409)["code"] == "edited"


def test_t19_no_nutrient_numbers(s):
    mid, key = s.photo()["id"], s.key()
    claim = take(s, mid, key)["claim"]
    for extra in ("protein_g", "kcal"):
        r = s.post(f"/meals/{mid}/answer", {"claim": claim, "items": [ITEMS[0] | {extra: 5}]}, headers=key, status=422)
        assert r["detail"] == "Nutrient numbers aren't accepted. Send food and grams."
    answer(s, mid, key, claim, 400, note="About 300 kcal")
    s.post(f"/meals/{mid}/answer", {"claim": claim, "items": []}, headers=key, status=422)
    answer(s, mid, key, claim, 422, problem="not_food")
    got = answer(s, mid, key, claim, items=[], problem="not_food")
    assert (got["status"], got["analysis"]["reason"]) == ("failed", "not_food") and take(s, mid, key, 409)["code"] == "done"


def test_t33_local_mode_ends_everything_at_once(make):
    s = make(hook_url=HOOK)
    key, taken, queued = s.key("full"), s.photo()["id"], s.photo("2 roti")["id"]
    t = take(s, taken, key)
    link = t["photo_url"].removeprefix("http://testserver/api/v1")
    s.c.cookies.clear()
    session = {"Authorization": "Bearer " + s.post("/auth/login", {"email": "owner@example.com", "password": "correct-horse-battery"})["token"]}
    s.c.cookies.clear()
    assert s.c.get("/api/v1" + link).status_code == 200
    s.patch("/settings", {"analysis": "local"}, headers=session)
    assert s.c.get("/api/v1" + link).status_code == 403
    assert answer(s, taken, key, t["claim"], 409)["code"] == "local_only"
    assert take(s, queued, key, 409)["code"] == "local_only"
    assert s.core.flow.due_hooks() == [] and s.get("/meals/pending", headers=key)["meals"] == []
    for mid in (taken, queued):
        m = s.get(f"/meals/{mid}", headers=session)
        assert m["analysis"]["step"] == "local_queue"
        assert s.c.get(m["photo"]["links"]["card"]).status_code == 403                     # a link alone isn't enough
        assert s.c.get(m["photo"]["links"]["card"], headers=session).status_code == 200
        hidden = s.get(f"/meals/{mid}", headers=key)["photo"]
        assert hidden["links"] is None and s.c.get(f"/api/v1/photos/{hidden['id']}/card", headers=key).status_code == 403
    assert s.post(f"/meals/{taken}/analyse", {"path": "agent"}, headers=session, status=409)["code"] == "local_only"
    assert not [a for a in s.alerts() if a["needs"] == "agent"]
    s.core.flow.local_failed(taken, local_model(s, taken), "local_failed")
    s.patch("/settings", {"analysis": "agent"}, headers=session)
    assert s.get("/meals/pending", headers=key)["meals"] == []                             # not offered afterwards either


def test_no_hook_the_alert_finds_an_agent_and_waiting_goes_out_once(s):
    s.patch("/settings", {"analysis": "agent"})
    m = s.photo("2 roti")
    made = s.alerts()[-1]
    assert (made["kind"], made["needs"], made["priority"], made["summary"]) == (
        "katori.meal.created", "agent", "normal", "New meal photo at 13:05: 2 roti")
    for _ in range(3):
        s.tick(90)
    assert [a["kind"] for a in s.alerts()].count("katori.meal.waiting") == 1
    s.post(f"/meals/{m['id']}/analyse", {"path": "agent"})
    assert [a["kind"] for a in s.alerts()].count("katori.meal.waiting") == 2
    assert s.get(f"/meals/{m['id']}")["analysis"]["tries"] == 2


def test_a_claim_postpones_giving_up(s):
    s.patch("/settings", {"analysis": "agent"})
    mid, key = s.photo()["id"], s.key()
    s.tick(1799)
    claim = take(s, mid, key)["claim"]
    s.tick(179)
    assert s.get(f"/meals/{mid}")["status"] == "analysing"
    s.tick(1)
    assert s.get(f"/meals/{mid}")["analysis"]["reason"] == "no_answer"
    assert answer(s, mid, key, claim, 409)["code"] == "expired"
    claim = take(s, mid, key)["claim"]                  # a late sweep rescues it
    assert answer(s, mid, key, claim)["status"] == "estimate"


def test_a_rescue_that_goes_quiet_falls_back(s):
    s.patch("/settings", {"analysis": "agent"})
    mid, key = s.photo()["id"], s.key()
    s.tick(1800)
    take(s, mid, key)
    s.tick(180)
    assert s.get(f"/meals/{mid}")["analysis"]["reason"] == "no_answer"
    s.tick(86400)
    assert s.get("/meals/pending", headers=key)["meals"] == []


def test_deleted_meanwhile_also_after_restoring(s):
    mid, key = s.photo()["id"], s.key()
    claim = take(s, mid, key)["claim"]
    s.ok("DELETE", f"/meals/{mid}")
    assert answer(s, mid, key, claim, 409)["code"] == "deleted" and s.core.flow.pending(Who("me", "web", "web")) == []
    m = s.post(f"/meals/{mid}/restore")
    assert m["status"] == "analysing" and m["analysis"]["tries"] == 2
    assert answer(s, mid, key, claim, 409)["code"] == "deleted"


def test_keys_never_wake_agents_or_replace_checked_foods(make):
    s = make(hook_url=HOOK)
    full, other = s.key("full"), s.key(name="Codex")
    m = s.post("/meals", {"words": "a plate of something odd"}, headers=full)
    assert m["analysis"]["step"] == "local_queue"
    s.patch("/settings", {"analysis": "agent"})
    m = s.post("/meals", {"words": "a plate of something odd"}, headers=full)
    assert (m["status"], m["analysis"]["reason"]) == ("failed", "no_answer")
    assert s.core.flow.due_hooks() == [] and not [a for a in s.alerts() if a["needs"] == "agent"]
    assert take(s, m["id"], other, 409)["code"] == "taken" and s.get("/meals/pending", headers=other)["meals"] == []
    claim = take(s, m["id"], full)["claim"]
    assert answer(s, m["id"], full, claim)["status"] == "estimate"
    mine = s.meal({"food": "dish:roti", "count": 1, "unit": "piece"})
    item = f"/meals/{mine['id']}/items/{mine['items'][0]['id']}"
    assert s.patch(item, {"count": 2}, headers=full, status=409)["code"] == "edited"
    assert s.ok("DELETE", item, headers=full, status=409)["code"] == "edited"
    assert answer(s, mine["id"], full, None, 409)["detail"] == "The person has checked this meal. Ask them to change it."
    assert s.patch(f"/meals/{m['id']}", {"confirmed": True}, headers=full, status=403)["code"] == "session_only"
    p = s.photo()
    assert s.post(f"/meals/{p['id']}/analyse", {"path": "agent"}, headers=full, status=409)["code"] == "session_only"


def test_a_full_key_fixes_an_estimate_in_a_chat(s):
    mid, key = s.photo()["id"], s.key()
    answer(s, mid, key, take(s, mid, key)["claim"])
    assert s.post(f"/meals/{mid}/answer", {"items": ITEMS}, headers=key, status=403)["detail"].startswith("Take the meal first")
    m = s.post(f"/meals/{mid}/answer", {"items": [{"name": "Paneer", "grams": 100, "confidence": "high"}]}, headers=s.key("full"))
    assert m["title"] == "Paneer"
    s.undo(s.change())
    assert s.get(f"/meals/{mid}")["title"] == "Roti"


def test_analyse_again_keeps_the_old_foods_until_the_answer(s):
    mid, key = s.photo()["id"], s.key()
    answer(s, mid, key, take(s, mid, key)["claim"])
    m = s.post(f"/meals/{mid}/analyse")
    assert m["status"] == "analysing" and m["totals"]["kcal"] == 270 and s.get("/day")["totals"]["kcal"] == 270
    claim = take(s, mid, key)["claim"]
    assert s.post(f"/meals/{mid}/analyse", status=409)["code"] == "taken"
    answer(s, mid, key, claim, items=[{"name": "dal", "count": 1, "unit": "katori", "confidence": "low"}])
    change = s.change()
    assert s.get(f"/meals/{mid}")["title"] == "Dal tadka"
    s.undo(change)
    m = s.get(f"/meals/{mid}")
    assert m["title"] == "Roti" and m["status"] == "failed" and s.get("/meals/pending", headers=key)["meals"] == []


def test_without_a_local_model(make):
    s = make(ollama_url="")
    m = s.photo()
    s.tick(90)
    got = s.get(f"/meals/{m['id']}")
    assert (got["status"], got["analysis"]["reason"]) == ("failed", "local_unavailable")
    assert [a["kind"] for a in s.alerts()][-1] == "katori.meal.waiting"


def test_a_restart_in_the_middle(make):
    s = make("same")
    waiting, taken, local = (s.photo()["id"] for _ in range(3))
    key = s.key()
    claim = take(s, taken, key)["claim"]
    s.post(f"/meals/{local}/analyse", {"path": "local"})
    local_model(s, local)
    again = make("same", register=False)
    again.core.flow.recover()
    again.c.headers["Authorization"] = key["Authorization"]
    assert again.get(f"/meals/{local}")["analysis"]["step"] == "local_queue"
    assert answer(again, taken, key, claim)["status"] == "estimate"
    again.tick(90)
    assert again.get(f"/meals/{waiting}")["analysis"]["step"] == "local_queue"
