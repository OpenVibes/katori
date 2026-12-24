from __future__ import annotations

import io
import socket
import threading
import time
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from katori.app import create_app
from katori.config import Settings

EMAIL, PASSWORD = "owner@example.com", "correct-horse-battery"
FOODS = Path(__file__).parent / "foods"


def settings(tmp: Path, **kw) -> Settings:
    base = dict(data=tmp / "data", food_dir=FOODS, tz="Asia/Kolkata", run_background=False, ollama_url="http://127.0.0.1:9",
                off_url="http://127.0.0.1:9", notify_url="http://127.0.0.1:9", notify_key="k")
    return Settings(**(base | kw))


class FakeTime:
    """13:05 on 25 December 2026, until a test moves it."""

    def __init__(self) -> None:
        self.set("2026-12-25T13:05:00")

    def set(self, text: str) -> None:
        self.t = datetime.fromisoformat(text + "+05:30").timestamp()

    def forward(self, seconds: float) -> None:
        self.t += seconds

    def __call__(self) -> float:
        return self.t


class Server:
    """The app, the person signed in, and helpers that read like the contract."""

    def __init__(self, client: TestClient, app, now: FakeTime) -> None:
        self.c, self.app, self.core, self.now = client, app, app.state.core, now

    def ok(self, method: str, path: str, status: int | tuple = (200, 201), **kw):
        r = self.c.request(method, "/api/v1" + path, **kw)
        assert r.status_code in (status if isinstance(status, tuple) else (status,)), f"{method} {path}: {r.status_code} {r.text}"
        self.last = r
        return r.json()

    def get(self, path: str, **kw):
        return self.ok("GET", path, **kw)

    def post(self, path: str, json=None, **kw):
        return self.ok("POST", path, json=json, **kw)

    def patch(self, path: str, json, **kw):
        return self.ok("PATCH", path, json=json, **kw)

    def meal(self, *items, **kw):
        return self.post("/meals", {"items": list(items), **kw})

    def photo(self, words: str = "", **kw):
        data = {k: v for k, v in {"words": words, **kw}.items() if v}
        return self.ok("POST", "/meals", data=data, files={"photo": ("plate.jpg", jpeg(), "image/jpeg")})

    def key(self, scope: str = "analyse", name: str = "Claude") -> dict[str, str]:
        return {"Authorization": "Bearer " + self.post("/keys", {"name": name, "scope": scope})["token"]}

    def change(self) -> int:
        return int(self.last.headers["X-Change-Id"])

    def undo(self, change: int, **kw):
        return self.post(f"/changes/{change}/undo", **kw)

    def tick(self, seconds: float = 0) -> None:
        self.now.forward(seconds)
        self.core.flow.tick()

    def alerts(self) -> list[dict]:
        import json
        return [json.loads(r["payload"]) for r in self.core.db.q("SELECT payload FROM notify_outbox ORDER BY id")]


def jpeg(size=(640, 480), color=(180, 120, 60), exif=None, kind="JPEG") -> bytes:
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, kind, **({"exif": exif} if exif else {}))
    return b.getvalue()


@pytest.fixture()
def make(tmp_path):
    """Start a server with extra settings; the last one made is closed at the end."""
    opened = []

    def start(folder: str = "a", register: bool = True, **kw) -> Server:
        app = create_app(settings(tmp_path / folder, **kw))
        now = app.state.core.clock.now = FakeTime()
        client = TestClient(app)
        client.__enter__()
        opened.append(client)
        s = Server(client, app, now)
        client.headers["X-Katori"] = "1"
        if register:
            s.post("/auth/register", {"email": EMAIL, "password": PASSWORD, "name": "Maya"})
        return s

    yield start
    for c in opened:
        c.__exit__(None, None, None)


@pytest.fixture()
def s(make) -> Server:
    return make()


ROTI, DAL = {"food": "dish:roti", "count": 2, "unit": "piece"}, {"food": "dish:dal-tadka", "count": 1, "unit": "katori"}
MAN = {"sex": "male", "birth_year": 1996, "height_cm": 175, "weight_kg": 70, "activity": "moderate", "goal": "keep", "diet": "egg"}


def free_port() -> int:
    with socket.socket() as x:
        x.bind(("127.0.0.1", 0))
        return x.getsockname()[1]


class Live:
    """A real server on a real port, for MCP and for work in the background."""

    def __init__(self, tmp: Path, **kw) -> None:
        import uvicorn

        self.port = free_port()
        self.app = create_app(settings(tmp, port=self.port, **({"run_background": True} | kw)))
        self.core, self.url = self.app.state.core, f"http://127.0.0.1:{self.port}"
        self.server = uvicorn.Server(uvicorn.Config(self.app, host="127.0.0.1", port=self.port, log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        wait_for(lambda: self.server.started)
        auth = self.app.state.auth
        self.uid = auth.register(EMAIL, PASSWORD, "Maya")["id"] if not auth.has_users() else 1
        self.session = {"Authorization": "Bearer " + auth.issue(self.uid, "session")[0]}

    def key(self, scope: str) -> str:
        return self.app.state.auth.issue(self.uid, scope, "Claude")[0]

    def stop(self) -> None:
        self.server.should_exit = True
        self.thread.join(10)


def wait_for(check, seconds: float = 8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        got = check()
        if got:
            return got
        time.sleep(0.03)
    raise AssertionError("waited too long")


@pytest.fixture()
def live(tmp_path):
    opened = []

    def start(**kw) -> Live:
        opened.append(Live(tmp_path / "live", **kw))
        return opened[-1]

    yield start
    for x in opened:
        x.stop()
