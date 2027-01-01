"""What can be switched on for a person in Katori, and which address needs what (gate.py reads the table).

One shared diary: everybody who is let in sees the same meals, foods, weight, water, profile, targets and photos.
Because it is health data, newcomers start with nothing until an admin switches features on.
"""

from .gate import ADMIN, ANY, OPEN
from .people import Feature

FEATURES = (
    Feature("see", "See the diary", "Meals, foods, weight, water, profile, targets, history and photos"),
    Feature("log", "Write in the diary", "Add and change meals, foods, portions, favourites, weight, water, profile and targets", needs="see"),
    Feature("agents", "Agent keys", "Give agents a key to this diary", needs="see"),
)
NEWCOMERS = ()
RULES = (
    ("GET", "/api/v1/health", OPEN),
    ("GET", "/api/docs/**", OPEN),
    ("GET", "/api/openapi.json", OPEN),
    ("GET", "/api/v1/auth/state", OPEN),
    ("POST", "/api/v1/auth/login", OPEN),
    ("POST", "/api/v1/auth/register", OPEN),
    ("GET", "/api/v1/auth/sso/*", OPEN),
    ("POST", "/api/v1/auth/sso/*", OPEN),
    ("*", "/api/v1/auth/**", ANY),
    ("*", "/api/v1/users/**", ADMIN),
    ("PUT", "/api/v1/signup", ADMIN),
    ("*", "/api/v1/keys/**", "agents"),
    ("GET", "/api/v1/settings", "see"),
    ("WRITE", "/api/v1/settings", ADMIN),
    ("GET", "/api/v1/photos/*/*", OPEN),     # signed links check themselves; without a link the route needs `see`
    ("GET", "/api/v1/foods", "see"),
    ("GET", "/api/v1/foods/*", "see"),
    ("WRITE", "/api/v1/foods", "log"),
    ("WRITE", "/api/v1/foods/*", "log"),
    ("GET", "/api/v1/barcode/*", "see"),
    ("GET", "/api/v1/portions", "see"),
    ("WRITE", "/api/v1/portions", "log"),
    ("WRITE", "/api/v1/portions/*", "log"),
    ("GET", "/api/v1/favourites", "see"),
    ("WRITE", "/api/v1/favourites", "log"),
    ("WRITE", "/api/v1/favourites/*", "log"),
    ("GET", "/api/v1/day", "see"),
    ("GET", "/api/v1/range", "see"),
    ("GET", "/api/v1/profile", "see"),
    ("WRITE", "/api/v1/profile", "log"),
    ("GET", "/api/v1/weights", "see"),
    ("WRITE", "/api/v1/weights", "log"),
    ("WRITE", "/api/v1/weights/*", "log"),
    ("WRITE", "/api/v1/water", "log"),
    ("WRITE", "/api/v1/water/*", "log"),
    ("WRITE", "/api/v1/suggestions", "log"),
    ("WRITE", "/api/v1/suggestions/*", "log"),
    ("GET", "/api/v1/changes", "see"),
    ("WRITE", "/api/v1/changes/*/undo", "log"),
    ("GET", "/api/v1/bundle", "see"),
    ("GET", "/api/v1/stream", "see"),
    ("GET", "/api/v1/meals/**", "see"),
    ("WRITE", "/api/v1/meals/**", "log"),
)
STREAMS = ("/api/v1/stream",)
TOOLS = {
    **dict.fromkeys(("pending_meals", "get_meal", "lookup_food", "day", "range_summary", "list_meals", "profile", "changes"), "see"),
    **dict.fromkeys(("take_meal", "set_meal_items", "suggest", "log_meal", "log_weight", "set_profile", "undo"), "log"),
}
