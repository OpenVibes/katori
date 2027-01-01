"""Katori-specific account tests: photo access, server settings, closed registration, keys/sessions isolation, CLI."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from katori.cli import main as cli_main
from katori.sso import SsoSettings
from .conftest import EMAIL, PASSWORD, ROTI, jpeg
from .sso_fake import FakeSso


def _browser(app):
    return TestClient(app, headers={"X-Katori": "1"}, follow_redirects=False)


def _register(app, email, name="User"):
    c = _browser(app)
    r = c.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD, "name": name})
    assert r.status_code in (200, 201), r.text
    return c, r.json()["user"]


def test_photos_require_see_without_signed_link_and_honor_local_mode(make):
    s = make()
    meal = s.photo("2 roti")
    pid = meal["photo"]["id"]
    signed = meal["photo"]["links"]["card"]

    member, mu = _register(s.app, "member@example.com", "Member")
    anon = _browser(s.app)

    # Without a signed link
    assert anon.get(f"/api/v1/photos/{pid}/card").status_code == 401
    assert member.get(f"/api/v1/photos/{pid}/card").status_code == 403
    assert s.c.get(f"/api/v1/photos/{pid}/card").status_code == 200

    # Signed link works anonymously outside local mode
    assert anon.get(signed).status_code == 200

    # Grant see -> member can read photo directly
    assert s.c.patch(f"/api/v1/users/{mu['id']}", json={"features": ["see"]}).status_code == 200
    assert member.get(f"/api/v1/photos/{pid}/card").status_code == 200

    # In local mode, signed link alone and member without see are refused
    assert s.c.patch("/api/v1/settings", json={"analysis": "local"}).status_code == 200
    assert anon.get(signed).status_code == 403
    assert member.get(f"/api/v1/photos/{pid}/card").status_code == 200
    assert s.c.patch(f"/api/v1/users/{mu['id']}", json={"features": []}).status_code == 200
    assert member.get(signed).status_code == 403


def test_shared_diary_with_two_people_and_separate_keys_and_settings(make):
    s = make()
    m = s.meal(ROTI)
    member, mu = _register(s.app, "member@example.com", "Member")
    owner_key = s.post("/keys", {"name": "owner-agent", "scope": "full"})["token"]

    # Member starts with nothing (health data)
    assert mu["features"] == []
    assert member.get("/api/v1/meals").status_code == 403
    assert member.patch("/api/v1/settings", json={"analysis": "local"}).status_code == 403

    # With see only, member reads the shared meal but cannot write or change server settings
    assert s.c.patch(f"/api/v1/users/{mu['id']}", json={"features": ["see"]}).status_code == 200
    assert [x["id"] for x in member.get("/api/v1/meals").json()["meals"]] == [m["id"]]
    assert member.post("/api/v1/meals", json={"items": [ROTI]}).status_code == 403
    assert member.patch("/api/v1/settings", json={"analysis": "local"}).status_code == 403
    assert member.get("/api/v1/keys").status_code == 403

    # With log + agents, member manages their own keys only; logout-all doesn't end owner's session/key
    assert s.c.patch(f"/api/v1/users/{mu['id']}", json={"features": ["see", "log", "agents"]}).status_code == 200
    assert member.patch("/api/v1/settings", json={"analysis": "local"}).status_code == 403
    mk = member.post("/api/v1/keys", json={"name": "member-agent", "scope": "read"}).json()
    assert [k["name"] for k in member.get("/api/v1/keys").json()["keys"]] == ["member-agent"]
    assert [k["name"] for k in s.get("/keys")["keys"]] == ["owner-agent"]
    # Member cannot delete owner's key
    owner_key_id = s.get("/keys")["keys"][0]["id"]
    assert member.delete(f"/api/v1/keys/{owner_key_id}").status_code == 404
    # Member logout-all revokes member's key, leaves owner's session & key intact
    assert member.post("/api/v1/auth/logout-all").status_code == 200
    assert _browser(s.app).get("/api/v1/auth/me", headers={"Authorization": f"Bearer {mk['token']}"}).status_code == 401
    assert s.get("/auth/me")["user"]["email"] == EMAIL
    assert s.get("/auth/me", headers={"Authorization": f"Bearer {owner_key}"})["scope"] == "full"


def test_agent_key_cannot_manage_account_or_keys(make):
    s = make()
    full_hdr = s.key("full")
    c = TestClient(s.app, headers=full_hdr, follow_redirects=False)
    assert c.post("/api/v1/auth/password", json={"current": PASSWORD, "new": "new-password-1"}).status_code == 403
    assert c.delete("/api/v1/auth/sso").status_code == 403
    assert c.get("/api/v1/keys").status_code == 403
    assert c.post("/api/v1/keys", json={"name": "nested", "scope": "read"}).status_code == 403
    assert c.post("/api/v1/auth/logout-all").status_code == 403
    assert c.get("/api/v1/users").status_code == 403


def test_closed_registration_blocks_signup_and_sso(make):
    with FakeSso() as sso:
        s = make(registration="closed", sso=SsoSettings(sso.url, "katori"))
        st = _browser(s.app).get("/api/v1/auth/state").json()
        assert st["needs_owner"] is False and st["registration_open"] is False
        assert _browser(s.app).post("/api/v1/auth/register", json={"email": "new@example.com", "password": PASSWORD}).status_code == 403
        c = _browser(s.app)
        start = c.get("/api/v1/auth/sso/start")
        back = sso.come_back(start.headers["location"], {"sub": "sub-new", "email": "new@example.com", "name": "New"})
        assert c.get(back).status_code == 403
        assert c.get("/api/v1/auth/me").status_code == 401


def test_cli_admin_commands(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "data"
    monkeypatch.setenv("KATORI_DATA", str(data_dir))
    monkeypatch.setenv("KATORI_FOOD_DIR", str(tmp_path / "foods"))
    foods = tmp_path / "foods"
    import shutil
    shutil.copytree("tests/foods", foods)

    from katori.app import create_app
    from katori.config import Settings
    app = create_app(Settings(data=data_dir, food_dir=foods, run_background=False))
    _register(app, "owner@example.com", "Owner")
    _register(app, "mira@example.com", "Mira")

    assert cli_main(["admin", "list"]) == 0
    out = capsys.readouterr().out
    assert "owner@example.com" in out and "mira@example.com" in out

    assert cli_main(["admin", "allow", "mira@example.com", "see", "log"]) == 0
    assert "see,log" in app.state.db.val("SELECT features FROM people WHERE user_id=2")

    assert cli_main(["admin", "give", "mira@example.com"]) == 0
    assert app.state.db.val("SELECT role FROM users WHERE email='mira@example.com'") == "owner"
    assert app.state.db.val("SELECT role FROM users WHERE email='owner@example.com'") == "admin"
