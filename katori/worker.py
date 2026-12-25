"""What Katori does by itself: the clock of waiting meals, the agent hook, the local model, the trash.

Threads only pick up what the database says is due, so a restart loses nothing.
"""

from __future__ import annotations

import logging
import threading
from typing import TYPE_CHECKING, Callable
from urllib.parse import urlsplit

import httpx

from .db import AppError
from .flow import LOCAL_NAME
from .local import BadAnswer, ModelDown
from .objects import PLAIN
from .times import DAY
from .who import Who, app_itself

if TYPE_CHECKING:
    from .core import Core

log = logging.getLogger("katori")
FAKE = [{"name": "roti", "count": 2, "unit": "piece", "confidence": "high"},
        {"name": "dal tadka", "count": 1, "unit": "katori", "confidence": "medium"},
        {"name": "rice", "count": 1, "unit": "katori", "confidence": "low"}]


class Workers:
    def __init__(self, core: Core) -> None:
        self.core, self.stop_now = core, threading.Event()
        self.threads: list[threading.Thread] = []

    def start(self) -> None:
        self.core.flow.recover()
        s = self.core.settings
        jobs: list[tuple[str, Callable[[], None], float]] = [("clock", self.core.flow.tick, 1), ("trash", self.clean, 3600)]
        if s.fake:
            jobs.append(("fake", self.fake, 0.5))
        else:
            jobs += [("hook", self.hooks, 0.5), ("local", self.local, 0.5), ("check", self.core.local.check, 60)]
        for name, job, pause in jobs:
            t = threading.Thread(target=self._loop, args=(name, job, pause), name=f"katori-{name}", daemon=True)
            t.start()
            self.threads.append(t)
        self.core.notifier.start()

    def stop(self) -> None:
        self.stop_now.set()
        self.core.notifier.stop(2)
        for t in self.threads:
            t.join(2)

    def _loop(self, name: str, job: Callable[[], None], pause: float) -> None:
        while not self.stop_now.is_set():
            try:
                job()
            except Exception:  # noqa: BLE001  (one bad meal must not stop every later one)
                log.exception("The %s worker had a problem", name)
            self.stop_now.wait(pause)

    # -------------------------------------------------------------- the hook

    def hooks(self) -> None:
        for m in self.core.flow.due_hooks():
            if self.core.mode == "local":
                return
            self.core.flow.hook_done(m["id"], m["tries"], self.call_hook(m["id"], m["eaten_at"]))

    def call_hook(self, mid: int, eaten_at: float) -> bool:
        """Ids and times only: the agent reads the rest with take_meal. The address may hold a token, so it is never logged."""
        s, iso = self.core.settings, self.core.clock.iso
        inside = "{token}" in s.hook_url
        url = s.hook_url.replace("{token}", s.hook_token)
        headers = {"Authorization": f"Bearer {s.hook_token}"} if s.hook_token and not inside else {}
        body = {"app": "katori", "event": "meal.created", "at": iso(self.core.clock.now()), "meal": {"id": mid, "eaten_at": iso(eaten_at)},
                "tool": "take_meal", "arguments": {"id": mid}}
        for wait in (3, 0):
            try:
                code = httpx.post(url, json=body, headers=headers, timeout=5, follow_redirects=False).status_code
            except (httpx.HTTPError, httpx.InvalidURL, ValueError):
                code = 0
            if 200 <= code < 300:
                return True
            parts = urlsplit(s.hook_url)
            log.warning("The agent hook at %s://%s answered %s", parts.scheme, parts.netloc.rpartition("@")[2], code or "nothing")
            if code and code != 429 and code < 500:
                return False
            if wait and self.stop_now.wait(wait):
                return False
        return False

    # -------------------------------------------------------------- the local model

    def local(self) -> None:
        while not self.stop_now.is_set():
            got = self.core.flow.next_local()
            if got is None:
                return
            self.analyse(got[0]["id"], got[1], got[0]["words"], got[0]["photo_id"])

    def analyse(self, mid: int, claim: str, words: str, photo_id: int | None) -> None:
        core, who = self.core, Who("app", LOCAL_NAME, "system")
        for _ in range(2):
            if not core.flow.local_renew(claim):
                return                      # deleted, or the person filled it in
            try:
                photo = core.photos.read(photo_id, "card") if photo_id else None
                items, problem, note = core.local.ask(words, photo)
                core.flow.answer(who, mid, claim, items, note, problem, local=True)
                return
            except ModelDown as e:
                log.warning("Local model: %s", e)
                core.flow.local_failed(mid, claim, "local_unavailable")
                return
            except (BadAnswer, AppError) as e:
                log.warning("Local model, meal %s: %s", mid, e)
            except Exception:  # noqa: BLE001  (a full disk, say: the meal must not wait for ever)
                log.exception("Local model, meal %s", mid)
        core.flow.local_failed(mid, claim, "local_failed")

    # -------------------------------------------------------------- the demo's analyser

    def fake(self) -> None:
        """Answers every meal after four seconds; words in brackets make the other states."""
        core = self.core
        for m in core.db.q("SELECT * FROM meals WHERE status='analysing' AND plan='fake' AND step='waiting' AND deleted_at IS NULL"):
            at_home = core.mode == "local"
            if "[wait]" in m["words"] or core.clock.now() < m["asked_at"] + (30 if "[slow]" in m["words"] else 4):
                continue
            who = Who("app" if at_home else "agent", LOCAL_NAME if at_home else "Claude", "system" if at_home else "mcp")
            with core.db.tx():
                claim = core.flow.claims.give(m, who.name, core.clock.now() + 30, local=at_home)
            if "[offline]" in m["words"]:
                core.flow.local_failed(m["id"], claim, "local_unavailable")
            else:
                fail = "[fail]" in m["words"]
                core.flow.answer(who, m["id"], claim, [] if fail else FAKE, problem="not_food" if fail else None, local=at_home)

    # -------------------------------------------------------------- the trash

    def clean(self) -> None:
        core = self.core
        old = core.clock.now() - 30 * DAY
        for m in core.db.q("SELECT id FROM meals WHERE deleted_at<?", (old,)):
            core.meals.delete_forever(app_itself(), m["id"])
        with core.db.tx():
            for kind in ("weight", "water", "favourite", "suggestion", "portion"):
                for r in core.db.q(f"DELETE FROM {PLAIN[kind][0]} WHERE deleted_at<? RETURNING id", (old,)):
                    core.log.forget(f"{kind}:{r['id']}", kind.capitalize())
            core.log.purge(core.clock.now())
        core.photos.sweep()
