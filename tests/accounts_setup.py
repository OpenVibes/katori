"""How Katori works, for test_accounts_kit.py."""

from __future__ import annotations

from conftest import settings
from katori import access
from katori.app import create_app
from katori.sso import SsoSettings

HEADER, SCHEME, RULES = "X-Katori", "com.openvibes.katori", access.RULES
PEOPLE, ACCOUNT = "/app/#/settings/people", "/app/#/settings/account"
KEY = {"name": "agent", "scope": "full"}
V = "/api/v1"
PROBES = {
    "see": [
        ("GET", f"{V}/day", None),
        ("GET", f"{V}/range", None),
        ("GET", f"{V}/meals", None),
        ("GET", f"{V}/meals/pending", None),
        ("GET", f"{V}/foods", None),
        ("GET", f"{V}/portions", None),
        ("GET", f"{V}/favourites", None),
        ("GET", f"{V}/profile", None),
        ("GET", f"{V}/weights", None),
        ("GET", f"{V}/changes", None),
        ("GET", f"{V}/settings", None),
        ("GET", f"{V}/bundle", None),
        ("GET", f"{V}/photos/1/card", None),
    ],
    "log": [
        ("POST", f"{V}/meals", {"words": "2 roti"}),
        ("POST", f"{V}/foods", {"name": "Test food", "per100": {"kcal": 100}}),
        ("POST", f"{V}/weights", {"kg": 70}),
        ("POST", f"{V}/water", {"ml": 250}),
        ("PATCH", f"{V}/profile", {"diet": "veg"}),
        ("POST", f"{V}/suggestions", {"text": "Add dal"}),
    ],
    "agents": [
        ("GET", f"{V}/keys", None),
    ],
}
TOOLS = {
    "see": [
        ("day", {}),
        ("list_meals", {}),
        ("lookup_food", {"query": "roti"}),
        ("profile", {}),
        ("changes", {}),
    ],
    "log": [
        ("log_meal", {"words": "1 banana"}),
        ("log_weight", {"kg": 70}),
    ],
}

PUBLIC = (
    "* ", "* /app", "GET /app",         # the web app, landing page and icons, the same for everybody
    "GET /docs/oauth2-redirect",        # an empty page of the API docs
)


def make(tmp_path, sso_url):
    return create_app(settings(tmp_path, sso=SsoSettings(sso_url, "katori")))
