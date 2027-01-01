"""Accounts, guards, lists, sending again, photos, the trash, the bundle."""

from __future__ import annotations

import io
import threading
import uuid

import pytest
from PIL import Image

from .conftest import DAL, EMAIL, MAN, PASSWORD, ROTI, jpeg


def test_one_account_and_scopes(make):
    s = make(register=False)
    st = s.get("/auth/state")
    assert st["needs_owner"] is True and st["registration_open"] is True
    assert "10 characters" in s.post("/auth/register", {"email": EMAIL, "password": "short"}, status=400)["detail"]
    s.post("/auth/register", {"email": EMAIL, "password": PASSWORD, "client": "phone"})
    second = s.post("/auth/register", {"email": "b@example.com", "password": PASSWORD})
    assert second["user"]["admin"] is False and second["user"]["features"] == []
    s.c.cookies.clear()
    s.get("/day", status=401)
    s.post("/auth/login", {"email": EMAIL, "password": PASSWORD})
    del s.c.headers["X-Katori"]
    assert "X-Katori" in s.post("/meals", {"items": [ROTI]}, status=403)["detail"]
    s.c.headers["X-Katori"] = "1"
    read, analyse, full = s.key("read"), s.key("analyse"), s.key("full")
    me = s.get("/auth/me", headers=read)
    assert me == {"user": None, "scope": "read", "name": "Claude", "instance_id": s.core.instance_id}
    assert s.get("/auth/me")["user"]["email"] == EMAIL
    for path, body, needs in (("/suggestions", {"text": "Hi"}, 1), ("/meals", {"items": [ROTI]}, 2), ("/keys", {"name": "x", "scope": "read"}, 3)):
        for level, key in enumerate((read, analyse, full)):
            assert (s.c.post("/api/v1" + path, json=body, headers=key).status_code < 300) == (level >= needs), (path, level)
    m = s.meal(ROTI)
    s.ok("DELETE", f"/meals/{m['id']}?forever=1", headers=full, status=403)


def test_login_limit_and_password(s):
    keys = s.key("read")
    old = s.photo()["photo"]["links"]["thumb"]
    s.post("/auth/password", {"current": "wrong", "new": "another-password"}, status=403)
    new = s.post("/auth/password", {"current": PASSWORD, "new": "another-password"})["token"]
    assert s.get("/auth/me", headers={"Authorization": f"Bearer {new}"})["user"] and s.get("/auth/me", headers=keys)["scope"] == "read"
    assert s.c.get(old).status_code == 403
    for _ in range(10):
        assert s.post("/auth/login", {"email": EMAIL, "password": "nope"}, status=401)["detail"] == "Email or password is wrong."
    s.post("/auth/login", {"email": EMAIL, "password": "another-password"}, status=429)
    assert int(s.last.headers["Retry-After"]) > 0
    s.post("/auth/logout-all")
    s.get("/auth/me", headers=keys, status=401)


def test_t28_sending_again(s):
    cid = str(uuid.uuid4())
    first = s.photo("2 roti", client_id=cid)
    assert s.last.status_code == 201
    again = s.photo("2 roti", client_id=cid)
    assert s.last.status_code == 200 and again["id"] == first["id"] and "X-Change-Id" not in s.last.headers
    assert [a["kind"] for a in s.alerts()] == ["katori.meal.created"] and s.core.db.val("SELECT COUNT(*) FROM photos") == 1
    r = s.c.post("/api/v1/meals", json={"words": "3 roti", "client_id": cid})
    assert (r.status_code, r.json()["code"]) == (409, "client_id_reused")
    s.ok("DELETE", f"/meals/{first['id']}")
    r = s.c.post("/api/v1/meals", data={"words": "2 roti", "client_id": cid}, files={"photo": jpeg()})
    assert (r.status_code, r.json()["code"]) == (409, "deleted")
    for path, body, other in (("/water", {"ml": 250}, {"ml": 300}), ("/weights", {"kg": 70}, {"kg": 71})):
        cid = str(uuid.uuid4())
        ids = [s.post(path, body | {"client_id": cid})["id"] for _ in range(3)]
        assert len(set(ids)) == 1 and s.post(path, other | {"client_id": cid}, status=409)["code"] == "client_id_reused"
        s.ok("DELETE", f"{path}/{ids[0]}")
        assert s.post(path, body | {"client_id": cid}, status=409)["code"] == "deleted"


def test_the_same_meal_twice_at_the_same_moment(s):
    cid, got, gate = str(uuid.uuid4()), [], threading.Barrier(6)

    def go():
        gate.wait()
        from katori.who import Who
        got.append(s.core.entry.create(Who("me", "phone", "phone"), {"words": "2 roti", "client_id": cid}, jpeg()))

    threads = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len({g[0] for g in got}) == 1 and sum(g[1] for g in got) == 1
    assert len(list(s.core.photos.folder.glob("*.jpg"))) == 3 and len(s.alerts()) == 1


def test_t29_sent_the_morning_after(s):
    s.now.set("2026-12-26T08:00:00")
    m = s.photo(eaten_at="2026-12-25T23:50:00+05:30")
    assert m["day"] == "2026-12-25" and m["slot"] == "dinner" and m["analysis"]["asked_at"] == "2026-12-26T08:00:00+05:30"
    s.post("/meals", {"items": [ROTI], "eaten_at": "2026-12-26T09:00:00"}, status=400)


def test_photos_lose_their_metadata_and_stand_upright(s):
    exif = Image.Exif()
    exif[0x0112] = 6                                        # turned by 90 degrees
    exif.get_ifd(0x8769)[0x9003] = "2026:12:24 20:15:00"
    exif.get_ifd(0x8825)[1] = "N"
    m = s.ok("POST", "/meals", files={"photo": jpeg((3000, 2000), exif=exif)})
    assert (m["photo"]["width"], m["photo"]["height"]) == (1365, 2048) and m["eaten_at"] == "2026-12-24T20:15:00+05:30"
    for size, side in (("full", 2048), ("card", 800), ("thumb", 240)):
        r = s.c.get(m["photo"]["links"][size])
        im = Image.open(io.BytesIO(r.content))
        assert max(im.size) == side and im.format == "JPEG" and not im.getexif() and "immutable" in r.headers["cache-control"]
    assert m["photo"]["expires_at"] == "2026-12-25T14:30:00+05:30"
    bad = m["photo"]["links"]["full"].replace("sig=", "sig=0")
    assert s.c.get(bad).json()["detail"] == "This link has expired."
    s.now.forward(2 * 3600)
    assert s.c.get(m["photo"]["links"]["full"]).status_code == 403
    s.c.cookies.clear()
    assert s.c.get("/api/v1/photos/1/full").status_code == 401


def test_photos_that_arent(s):
    gif = io.BytesIO()
    Image.new("RGB", (9, 9)).save(gif, "GIF")
    for raw in (b"hello", gif.getvalue(), jpeg()[:300]):
        r = s.c.post("/api/v1/meals", files={"photo": ("a.jpg", raw, "image/jpeg")})
        assert (r.status_code, r.json()["detail"]) == (415, "Send the photo as JPEG, PNG or WebP.")
    r = s.c.post("/api/v1/meals", files={"photo": jpeg((8000, 5001), kind="PNG")})
    assert (r.status_code, r.json()["detail"]) == (413, "This photo is over 40 megapixels.")
    r = s.c.post("/api/v1/meals", files={"photo": b"x" * (16 << 20)})
    assert r.status_code == 413 and not list(s.core.photos.folder.glob("*"))
    frames = io.BytesIO()
    Image.new("RGBA", (40, 30), (255, 0, 0, 0)).save(frames, "WEBP", save_all=True, append_images=[Image.new("RGBA", (40, 30), "blue")])
    assert s.ok("POST", "/meals", files={"photo": frames.getvalue()})["photo"]["width"] == 40


def test_exactly_one_source_and_strict_fields(s):
    for body in ({}, {"words": "2 roti", "items": [ROTI]}):
        s.post("/meals", body, status=400)
    for body in ({"words": "2 roti", "kcal": 5}, {"items": [ROTI | {"protein_g": 5}]}):
        assert s.post("/meals", body, status=422)["detail"] == "Nutrient numbers aren't accepted. Send food and grams."
    assert s.post("/meals", {"words": "2 roti", "colour": 5}, status=422)["detail"] == "Unknown field: colour."


def test_sixty_meals_an_hour(s):
    for _ in range(60):
        s.meal(ROTI)
    s.post("/meals", {"items": [ROTI]}, status=429)
    assert s.last.headers["Retry-After"]
    s.post("/meals", {"items": [ROTI]}, headers=s.key("full"))
    s.now.forward(3601)
    s.meal(ROTI)


def test_lists_ranges_and_cursors(s):
    for n in range(20, 26):
        s.meal(ROTI if n % 2 else DAL, eaten_at=f"2026-12-{n}T08:00:00")
    ids, cursor = [], ""
    while cursor is not None:
        page = s.get(f"/meals?limit=4{'&cursor=' + cursor if cursor else ''}")
        ids += [m["id"] for m in page["meals"]]
        cursor = page["next_cursor"]
    assert ids == [6, 5, 4, 3, 2, 1]
    count = lambda q: len(s.get(f"/meals?{q}")["meals"])        # noqa: E731
    assert (count("from=yesterday"), count("from=last 7 days"), count("from=this week"), count("from=2026-12-22&to=2026-12-23"),
            count("from=today&by=created"), count("q=dal"), count("from=this month&slot=lunch")) == (1, 6, 5, 2, 6, 3, 0)
    s.get("/meals?from=2026-12-24&to=2026-12-20", status=400)
    s.get("/meals?from=someday", status=400)
    changes = s.get("/changes?kinds=meal.created&limit=2")
    assert len(changes["changes"]) == 2 and changes["next_cursor"] and changes["changes"][0]["actor"]["via"] == "web"
    assert s.get("/changes?actor=agent")["changes"] == []


def test_trash_and_delete_forever(s):
    m = s.photo("my secret words")
    s.ok("DELETE", f"/meals/{m['id']}")
    assert s.get("/meals?deleted=1")["meals"][0]["id"] == m["id"]
    s.post(f"/meals/{m['id']}/restore")
    s.ok("DELETE", f"/meals/{m['id']}?forever=1")
    s.get(f"/meals/{m['id']}", status=404)
    assert not list(s.core.photos.folder.glob("*")) and s.get("/changes")["changes"][0]["kind"] == "katori.meal.deleted"
    assert not s.core.db.q("SELECT 1 FROM activity WHERE before LIKE '%secret%' OR after LIKE '%secret%'")


def test_the_trash_empties_after_30_days(s):
    from katori.worker import Workers
    m = s.photo()
    s.ok("DELETE", f"/meals/{m['id']}")
    s.now.forward(29 * 86400)
    Workers(s.core).clean()
    s.get(f"/meals/{m['id']}")
    s.now.forward(2 * 86400)
    Workers(s.core).clean()
    s.get(f"/meals/{m['id']}", status=404)
    assert s.get("/changes?kinds=meal.deleted")["changes"][0]["object"] == f"meal:{m['id']}"
    s.now.forward(31 * 86400)
    Workers(s.core).clean()
    assert s.get("/changes")["changes"] == []


def test_bundle_and_etag(s):
    s.patch("/profile", MAN)
    s.meal(ROTI)
    b = s.get("/bundle")
    tag = s.last.headers["ETag"]
    assert len(b["days"]) == 14 and b["days"][0]["day"] == "2026-12-25" and b["foods"][0]["id"] == "dish:roti"
    assert b["instance_id"] == s.get("/auth/me")["instance_id"]
    assert s.c.get("/api/v1/bundle", headers={"If-None-Match": tag}).status_code == 304
    s.now.forward(3600)
    assert s.c.get("/api/v1/bundle", headers={"If-None-Match": tag}).status_code == 304
    s.now.forward(12 * 3600)
    r = s.c.get("/api/v1/bundle", headers={"If-None-Match": tag})
    assert r.status_code == 200
    tag = r.headers["ETag"]
    s.post("/water", {"ml": 250})
    assert s.c.get("/api/v1/bundle", headers={"If-None-Match": tag}).status_code == 200


def test_settings(s):
    got = s.patch("/settings", {"nudges": {"lunch": {"on": True, "at": "14:30"}}, "note_seen": True})
    assert got["nudges"] == {"lunch": {"on": True, "at": "14:30"}, "evening": {"on": False, "at": "21:30"}} and got["note_seen"]
    assert got["works_now"]["alerts"] and not got["works_now"]["agent_hook"]
    s.patch("/settings", {"nudges": {"lunch": {"at": "25:00"}}}, status=422)


def test_pages_and_health(s):
    assert s.get("/health") == {"app": "katori", "version": "0.2.0", "ok": True}
    assert s.c.get("/app/").status_code == 200 and s.c.get("/").status_code == 200 and s.c.get("/api/docs").status_code == 200


@pytest.mark.parametrize("path", ["/day", "/range", "/bundle", "/changes", "/profile", "/foods", "/keys", "/settings", "/stream", "/meals/pending"])
def test_nothing_without_signing_in(make, path):
    make(register=False).get(path, status=401)
