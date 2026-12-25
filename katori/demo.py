"""`katori demo`: a throwaway server with four made-up weeks, for trying it out and for screenshots. Nothing is kept."""

from __future__ import annotations

import io
import tempfile
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .config import Settings
from .core import Core
from .who import Who

EMAIL, PASSWORD = "demo@example.com", "demo-password-1"
PHOTOS = Path(__file__).resolve().parent.parent / "demo" / "photos"
ME, CLAUDE = Who("me", "phone", "phone"), "Claude"
PROFILE = {"sex": "female", "birth_year": 1994, "height_cm": 165, "activity": "light", "goal": "lose", "rate_kg_week": 0.25, "diet": "egg"}
Food = tuple[str, float, str]       # name, count, unit

BREAKFASTS: list[list[Food]] = [[("poha", 1, "plate"), ("chai", 1, "cup")], [("boiled egg", 2, "piece"), ("bread", 2, "slice"), ("chai", 1, "cup")],
                                [("aloo paratha", 1, "piece"), ("dahi", 1, "katori")], [("idli", 3, "piece"), ("sambar", 1, "katori")]]
LUNCHES: list[list[Food]] = [[("roti", 2, "piece"), ("Home dal", 1, "katori"), ("aloo gobi", 1, "katori")],
                             [("rajma", 1, "bowl"), ("rice", 1, "plate")], [("roti", 3, "piece"), ("palak paneer", 1, "katori"), ("dahi", 1, "katori")],
                             [("khichdi", 1, "plate"), ("raita", 1, "katori")]]
SNACKS: list[list[Food]] = [[("banana", 1, "piece")], [("milk", 1, "glass"), ("almonds", 10, "piece")], [("chai", 1, "cup"), ("peanuts", 1, "serving")]]
DINNERS: list[list[Food]] = [[("roti", 2, "piece"), ("dal tadka", 1, "bowl"), ("salad", 1, "katori")], [("paneer", 1, "serving"), ("roti", 2, "piece")],
                             [("masala omelette", 1, "piece"), ("roti", 2, "piece")], [("jeera rice", 1, "plate"), ("dal tadka", 1, "bowl"), ("dahi", 1, "katori")]]
WITH_PHOTO: dict[tuple[int, str], tuple[str, str, list[Food]]] = {
    (1, "lunch"): ("home-thali", "", [("rice", 1, "katori"), ("puri", 4, "piece"), ("dal tadka", 1, "katori"), ("aloo jeera", 1, "katori")]),
    (1, "dinner"): ("paneer-naan", "", [("naan", 1, "piece"), ("paneer butter masala", 1, "katori")]),
    (2, "lunch"): ("dosa", "one plain dosa", [("plain dosa", 1, "piece"), ("coconut chutney", 1, "tbsp"), ("sambar", 1, "katori")]),
    (4, "lunch"): ("dal-rice", "", [("rice", 1, "plate"), ("dal tadka", 1, "bowl")]),
}


def picture(name: str) -> bytes:
    """A demo photo, or a drawn plate where the photos aren't installed."""
    file = PHOTOS / f"{name}.jpg"
    if file.is_file():
        return file.read_bytes()
    im = Image.new("RGB", (1200, 900), "#4a5150")
    d = ImageDraw.Draw(im)
    d.ellipse((250, 100, 950, 800), fill="#dde3e2", outline="#aab4b3", width=14)
    shade = sum(name.encode()) % 60
    d.ellipse((330, 260, 620, 560), fill=(200 - shade, 150, 70))
    d.ellipse((610, 330, 860, 600), fill=(190, 160 - shade, 60))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=85)
    return out.getvalue()


class Filler:
    def __init__(self, core: Core, agent: int) -> None:
        self.core, self.agent = core, agent

    def at(self, on: date, clock: str) -> None:
        """Pretend that it is this moment, so that every row gets a believable time."""
        t = datetime.fromisoformat(f"{on.isoformat()}T{clock}:00").replace(tzinfo=self.core.clock.tz).timestamp()
        self.core.clock.now = lambda: t

    def claude(self) -> Who:
        return Who("agent", CLAUDE, "mcp", "analyse", self.agent)

    def me(self) -> Who:
        return Who(ME.type, ME.name, ME.via)

    def foods(self, foods: list[Food], sure: str = "high") -> list[dict[str, Any]]:
        out = []
        for name, count, unit in foods:
            food = self.core.foods.find(name)
            known = food and self.core.foods.portion(food["id"], unit)
            out.append({"name": name, "confidence": sure} | ({"count": count, "unit": unit} if known else {"grams": 100 * count}))
        return out

    def typed(self, slot: str, foods: list[Food]) -> int:
        items = [{k: v for k, v in i.items() if k != "confidence"} for i in self.foods(foods)]
        return self.core.entry.create(self.me(), {"slot": slot, "items": items})[0]

    def shot(self, slot: str, photo: str, words: str, items: list[dict[str, Any]], confirm: bool, note: str = "") -> int:
        mid, _ = self.core.entry.create(self.me(), {"slot": slot, "words": words or None}, picture(photo))
        _, claim, _ = self.core.flow.take(self.claude(), mid)
        self.core.flow.answer(self.claude(), mid, claim, items, note, None if items else "not_food")
        if confirm:
            self.core.meals.patch(self.me(), mid, confirmed=True)
        return mid

    def fill(self, today: date) -> None:
        core, first = self.core, today - timedelta(days=27)
        self.at(first, "07:30")
        core.profile.patch(self.me(), PROFILE | {"weight_kg": 62.4})
        roti, dal = core.foods.find("roti"), core.foods.find("dal tadka")
        if roti:
            core.my_foods.set_portion(self.me(), roti["id"], "piece", 40)
        if dal:
            core.my_foods.create(self.me(), {"name": "Home dal", "based_on": dal["id"], "strength": 0.8})
        for n in range(1, 28):
            self.day(first + timedelta(days=n - 1), n, 28 - n)
        self.today(today)
        core.change_settings(note_seen=True)

    def day(self, on: date, n: int, ago: int) -> None:
        core = self.core
        if n > 1 and n % 3 == 1:
            self.at(on, "07:35")
            core.journal.add_weight(self.me(), {"kg": round(62.4 - 1.4 * (n - 1) / 27 + (0.2 if n % 2 else -0.1), 1)})
        if n in (9, 17):
            return
        plan = [("breakfast", "08:50", BREAKFASTS), ("lunch", "13:15", LUNCHES), ("snack", "17:20", SNACKS), ("dinner", "20:40", DINNERS)]
        for k, (slot, clock, menu) in enumerate(plan):
            if slot == "snack" and ago <= 4:                    # a few good days in a row
                menu = [[("boiled egg", 2, "piece"), ("milk", 1, "glass")]]
            elif slot == "snack" and n % 3 == 0:
                continue
            self.at(on, clock)
            shot = WITH_PHOTO.get((ago, slot))
            if shot:
                self.shot(slot, shot[0], shot[1], self.foods(shot[2], "medium"), confirm=ago != 1 or slot != "dinner")
            else:
                mid = self.typed(slot, menu[(n * 3 + k) % len(menu)])
                if slot == "breakfast" and n == 2:
                    core.journal.add_favourite(self.me(), mid, "Usual breakfast")
        for clock in ("11:00", "16:00", "19:00", "21:30")[:n % 4 + 1] if n % 5 else ():
            self.at(on, clock)
            core.journal.add_water(self.me(), {"ml": 250})

    def today(self, on: date) -> None:
        core = self.core
        self.at(on, "07:40")
        core.journal.add_weight(self.me(), {"kg": 61.0})
        self.at(on, "09:10")
        self.shot("breakfast", "poha-chai", "", self.foods([("poha", 1, "plate"), ("chai", 1, "cup")]), confirm=True)
        self.at(on, "11:00")
        core.journal.add_water(self.me(), {"ml": 250})
        self.at(on, "11:20")
        self.shot("snack", "seaweed", "", [], confirm=False)     # a photo without food, under the lunch
        self.at(on, "13:05")
        lunch = self.foods([("roti", 2, "piece"), ("sambar", 1, "katori")]) + [
            {"name": "mixed vegetable sabzi", "count": 1, "unit": "katori", "confidence": "low"}] + self.foods([("dahi", 1, "katori")])
        self.shot("lunch", "thali", "left the rice", lunch, confirm=False, note="Couldn't tell the two curries on the left apart")
        self.at(on, "14:00")
        foods = [f for f in (core.foods.find("palak paneer"),) if f]
        core.journal.suggest(self.claude(), "No green vegetables yet today.", [{"food": f["id"], "grams": 120.0} for f in foods], None)


def run_demo(host: str, port: int, settings: Settings) -> int:
    import uvicorn

    from .app import create_app

    with tempfile.TemporaryDirectory(prefix="katori-demo-") as d:
        app = create_app(Settings(data=Path(d), food_dir=settings.food_dir, port=port, tz="Asia/Kolkata", fake=True, off_url=settings.off_url))
        core, auth = app.state.core, app.state.auth
        user = auth.register(EMAIL, PASSWORD, "Maya")
        (analyse, row), (full, _) = auth.issue(user["id"], "analyse", CLAUDE), auth.issue(user["id"], "full", "Codex")
        today = core.clock.today()
        Filler(core, row["id"]).fill(today)
        afternoon = core.clock.start_of(today) + 14.5 * 3600     # before that, today's lunch would lie in the future
        ahead = max(0.0, afternoon - time.time())
        core.clock.now = lambda: time.time() + ahead
        print(f"Katori demo: http://{host}:{port}/app/  ({EMAIL} / {PASSWORD})\nAnalyse key: {analyse}\nFull key: {full}", flush=True)
        uvicorn.run(app, host=host, port=port, log_level="warning")
    return 0
