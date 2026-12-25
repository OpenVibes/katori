"""The path of a meal from "saved" to "analysed" (contract section 9).

Every step is one transaction on the meal's row, so after a crash the server goes on from the saved times.
`tick` does what is due by the clock; the workers only call it, the model and the hook.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import objects
from .claims import Claims
from .db import Conflict, Forbidden, Invalid, NotFound, jdump, jload
from .nutrients import mentions_amount
from .times import DAY
from .who import Who, app_itself

if TYPE_CHECKING:
    from .core import Core

RESCUE = ("no_answer", "local_unavailable", "local_failed")
LOCAL_NAME = "Your server"
Meal = dict[str, Any]


class Flow:
    def __init__(self, core: Core) -> None:
        self.core, self.db, self.claims = core, core.db, Claims(core.db)

    def row(self, mid: int) -> Meal:
        m = self.db.one("SELECT * FROM meals WHERE id=?", (mid,))
        if m is None:
            raise NotFound("There is no such meal.")
        return m

    def _set(self, mid: int, **cols: Any) -> None:
        cols["updated_at"] = self.core.clock.now()
        self.db.x(f"UPDATE meals SET {','.join(k + '=?' for k in cols)} WHERE id=?", (*cols.values(), mid))

    def _tell(self, m: Meal) -> None:
        self.core.log.publish("meal", m["id"], m["day"])

    # -------------------------------------------------------------- starting

    def start(self, mid: int, who: Who, path: str | None = None, first: bool = False) -> None:
        """Ask for an analysis, on the path the settings, the person and the kind of caller allow."""
        s, now, mode = self.core.settings, self.core.clock.now(), self.core.mode
        self.claims.end(mid, "passed")
        self._set(mid, status="analysing", step="waiting", path=None, by="", reason=None, prev_reason=None, settled="", asked_at=now,
                  local_at=None, failed_at=None, hook="", waiting_sent=0, tries=self.row(mid)["tries"] + 1)
        if s.fake:
            self._set(mid, plan="fake")
        elif mode == "local" or path == "local":
            self._to_local(mid)
        elif not who.me:
            if mode == "agent_then_local" and self.core.local.configured:
                self._to_local(mid)
            else:
                self._fail(mid, "no_answer")
        elif path is None and mode == "agent_then_local" and not s.hook_url and not self.core.notifier.enabled:
            self._to_local(mid)
        else:
            plan = "agent" if path == "agent" or mode == "agent" else "agent_then_local"
            self._set(mid, plan=plan, hook="pending" if s.hook_url else "",
                      local_at=now + s.agent_wait_s if plan == "agent_then_local" else None)
            if not first and not s.hook_url:
                self._ask_agents(mid)
        self._tell(self.row(mid))

    def wants_agent(self, mid: int) -> bool:
        """Whether the alert of a new meal has to find an agent, because no hook does."""
        m = self.row(mid)
        return m["status"] == "analysing" and m["step"] == "waiting" and m["plan"] in ("agent", "agent_then_local") \
            and not self.core.settings.hook_url

    def again(self, who: Who, mid: int, path: str | None) -> None:
        """`/analyse`: only the person can ask an agent or give up checked foods."""
        if path not in (None, "agent", "local"):
            raise Invalid("path must be agent or local.")
        with self.db.tx():
            m, mode = self.row(mid), self.core.mode
            if m["deleted_at"] is not None:
                raise Conflict("This meal is in the trash.", "deleted")
            if not m["photo_id"] and not m["words"]:
                raise Conflict("There is no photo or text to analyse.")
            if mode == "local" and path == "agent":
                raise Conflict("Only your server may look at your photos. Change that in the settings first.", "local_only")
            if not who.me:
                if path == "agent" or mode == "agent" or not self.core.local.configured:
                    raise Conflict("Only the person can ask for an agent. Take the meal yourself if it is pending.", "session_only")
                if self.db.val("SELECT COUNT(*) FROM items WHERE meal_id=? AND checked=1", (mid,)):
                    raise Conflict("The person has checked this meal. Ask them to change it.", "edited")
            self._refuse_if_taken(m)
            self.start(mid, who, path)

    def _refuse_if_taken(self, m: Meal) -> None:
        if m["status"] != "analysing" or m["step"] == "waiting":
            return
        c = self.claims.current(m["id"])
        if m["step"] == "local_queue" or m["step"] == "local":
            if m["step"] == "local":
                raise Conflict("The model on your server is on it.", "taken")
        elif c and c["until"] > self.core.clock.now():
            raise Conflict(f"{c['holder']} is on it until {self.core.clock.local(c['until']):%H:%M:%S}.", "taken")

    def resume(self, mid: int, who: Who) -> None:
        """A meal deleted while it was analysed comes back: ask again."""
        if self.row(mid)["status"] == "analysing":
            self.start(mid, who)

    # -------------------------------------------------------------- taking and answering

    def open_to(self, m: Meal, who: Who) -> bool:
        """Whether this caller could take the meal now."""
        try:
            self._may_take(m, who)
        except (Conflict, Forbidden):
            return False
        return True

    def _may_take(self, m: Meal, who: Who) -> None:
        if self.core.mode == "local":
            raise Conflict("The photos stay on this server. Its own model looks at them.", "local_only")
        if m["deleted_at"] is not None:
            raise Conflict("This meal was deleted.", "deleted")
        if m["key_id"] is not None and m["key_id"] != who.token_id:
            raise Conflict("Another agent logged this meal and finishes it.", "taken")
        if m["status"] == "analysing":
            if m["step"] == "local_queue":
                raise Conflict("The model on your server is on it.", "taken")
            self._refuse_if_taken(m)
        elif m["settled"] == "person":
            raise Conflict("The person has filled this in.", "edited")
        elif m["status"] != "failed" or m["failed_at"] is None or self.core.clock.now() > m["failed_at"] + DAY:
            raise Conflict("Already analysed.", "done")

    def take(self, who: Who, mid: int) -> tuple[Meal, str, float]:
        """Reserve a meal: (meal, claim, until)."""
        with self.db.tx():
            m, now = self.row(mid), self.core.clock.now()
            self._may_take(m, who)
            if m["status"] == "failed":
                self._set(mid, status="analysing", plan="rescue", prev_reason=m["reason"], reason=None)
            until = now + self.core.settings.claim_s
            claim = self.claims.give(m, who.name, until, token_id=who.token_id)
            self._set(mid, step="taken", path="agent", by=who.name)
            self._tell(m)
            return self.row(mid), claim, until

    def pending(self, who: Who) -> list[Meal]:
        rows = self.db.q("SELECT * FROM meals WHERE deleted_at IS NULL AND (status='analysing' OR (status='failed' AND failed_at>?)) "
                         "ORDER BY asked_at, id", (self.core.clock.now() - DAY,))
        return [m for m in rows if self.open_to(m, who)]

    def answer(self, who: Who, mid: int, claim: str | None, items: list[dict[str, Any]], note: str = "",
               problem: str | None = None, local: bool = False) -> list[dict[str, Any]]:
        """Save what the analyser saw. Returns the foods the tables don't have, with close ones."""
        if mentions_amount(note) or any(mentions_amount(i.get("name") or "") for i in items):
            raise Invalid("Leave the nutrient numbers out: Katori works them out from food and grams.")
        with self.db.tx():
            m = self.row(mid)
            if claim:
                self.claims.check(m, claim, who.token_id)
            else:
                self._may_fix(m, who, mid)
            if problem:
                self.claims.end(mid, "answered")
                self._set(mid, by=who.name, note=note[:200])
                self._fail(mid, problem, by=who)
                return []
            before = objects.read(self.db, f"meal:{mid}")
            unmatched = self.core.plate.put_items(mid, items, "local" if local else "agent")
            self.claims.end(mid, "answered")
            self._set(mid, status="estimate", step="done", path="local" if local else "agent", by=who.name, reason=None, prev_reason=None,
                      local_at=None, failed_at=None, hook="", settled="answer", note=note.strip()[:200])
            title = self.core.meals.title(mid)
            kcal = self.core.meals.totals(mid)[0]["kcal"]
            self.core.log.record(who, "meal.analysed", f"meal:{mid}", title,
                                 title if kcal is None else f"{title}: {round(kcal)} kcal", before=before,
                                 after=objects.read(self.db, f"meal:{mid}"), day=m["day"])
            return unmatched

    def _may_fix(self, m: Meal, who: Who, mid: int) -> None:
        """Without a claim: a full key that corrects a meal in a chat with the person."""
        if who.scope == "analyse":
            raise Forbidden("Take the meal first: call take_meal, then send the claim you get.")
        if m["deleted_at"] is not None:
            raise Conflict("This meal was deleted.", "deleted")
        if m["status"] == "analysing":
            raise Conflict("This meal is being analysed. Take it first.", "taken")
        if m["status"] == "confirmed" or self.db.val("SELECT COUNT(*) FROM items WHERE meal_id=? AND checked=1", (mid,)):
            raise Conflict("The person has checked this meal. Ask them to change it.", "edited")

    def settle(self, mid: int) -> None:
        """The person changed the foods or confirmed: whatever was going on is over."""
        m = self.row(mid)
        if m["status"] in ("analysing", "failed"):
            self.claims.end(mid, "edited")
            self._set(mid, step="done", reason=None, prev_reason=None, local_at=None, failed_at=None, hook="", settled="person")
        n, checked = self.db.conn().execute("SELECT COUNT(*), COALESCE(SUM(checked),0) FROM items WHERE meal_id=?", (mid,)).fetchone()
        self._set(mid, status="confirmed" if n and n == checked else "estimate")

    # -------------------------------------------------------------- going wrong

    def _fail(self, mid: int, reason: str, by: Who | None = None) -> None:
        m, now = self.row(mid), self.core.clock.now()
        rescue = reason in RESCUE and self.core.mode != "local"
        self.claims.end(mid, "expired")
        self._set(mid, status="failed", step="failed", reason=reason, prev_reason=None, local_at=None, hook="",
                  failed_at=now if rescue else None)
        title = self.core.meals.title(mid)
        self.core.log.record(by or app_itself(), "meal.failed", f"meal:{mid}", title, f"Couldn't analyse: {title}", day=m["day"])
        if reason in ("local_unavailable", "local_failed"):
            self._ask_agents(mid)

    def _ask_agents(self, mid: int) -> None:
        """Alert `meal.waiting`: once per try, only for the person's own meals, never while photos stay at home."""
        m = self.row(mid)
        if m["waiting_sent"] or m["key_id"] is not None or self.core.mode == "local" or not self.core.notifier.enabled:
            return
        self._set(mid, waiting_sent=1)
        a = self.db.one("SELECT * FROM activity WHERE object=? AND kind='katori.meal.created'", (f"meal:{mid}",))
        who = Who("me", a["name"] if a else "web", a["via"] if a else "web")
        self.core.log.record(who, "meal.waiting", f"meal:{mid}", self.core.meals.title(mid),
                             f"Still waiting to be analysed: {self.core.meals.headline(m)}", needs="agent", priority="normal", day=m["day"])

    # -------------------------------------------------------------- the local model

    def _to_local(self, mid: int) -> None:
        self.claims.end(mid, "passed")
        self._set(mid, status="analysing", step="local_queue", plan="local", path="local", by="", local_at=None, hook="")
        if not self.core.local.configured:
            self._fail(mid, "local_unavailable")
        self._tell(self.row(mid))

    def next_local(self) -> tuple[Meal, str] | None:
        """The oldest meal in the queue, claimed for the local model."""
        with self.db.tx():
            m = self.db.one("SELECT * FROM meals WHERE status='analysing' AND step='local_queue' AND deleted_at IS NULL "
                            "ORDER BY asked_at, id LIMIT 1")
            if m is None:
                return None
            claim = self.claims.give(m, LOCAL_NAME, self.core.clock.now() + self.core.settings.local_timeout_s + 30, local=True)
            self._set(m["id"], step="local", by=LOCAL_NAME)
            self._tell(m)
            return self.row(m["id"]), claim

    def local_renew(self, claim: str) -> bool:
        return self.claims.renew(claim, self.core.clock.now() + self.core.settings.local_timeout_s + 30)

    def local_failed(self, mid: int, claim: str, reason: str) -> None:
        with self.db.tx():
            try:
                self.claims.check(self.row(mid), claim)
            except Conflict:
                return
            self._fail(mid, reason)

    def recover(self) -> None:
        """After a restart: nobody works on what the local model held."""
        with self.db.tx():
            for m in self.db.q("SELECT id FROM meals WHERE status='analysing' AND step='local'"):
                self._requeue(m["id"])

    def _requeue(self, mid: int) -> None:
        self.claims.end(mid, "passed")
        self._set(mid, step="local_queue", by="")

    # -------------------------------------------------------------- the hook

    def due_hooks(self) -> list[Meal]:
        return self.db.q("SELECT * FROM meals WHERE hook='pending' AND status='analysing' AND deleted_at IS NULL ORDER BY id")

    def hook_done(self, mid: int, tries: int, accepted: bool) -> None:
        with self.db.tx():
            m = self.row(mid)
            if m["tries"] != tries or m["hook"] != "pending":
                return
            self._set(mid, hook="sent")
            if accepted or m["status"] != "analysing" or m["step"] != "waiting" or m["deleted_at"] is not None:
                return
            if m["plan"] == "agent_then_local":
                self._to_local(mid)
            else:
                self._ask_agents(mid)

    # -------------------------------------------------------------- by the clock

    def tick(self) -> None:
        for m in self.db.q("SELECT id FROM meals WHERE status='analysing' AND step IN ('waiting','taken','local') AND deleted_at IS NULL"):
            with self.db.tx():
                self._tick_one(self.row(m["id"]))

    def _tick_one(self, m: Meal) -> None:
        if m["status"] != "analysing" or m["step"] not in ("waiting", "taken", "local"):
            return
        s, now, c = self.core.settings, self.core.clock.now(), self.claims.current(m["id"])
        busy_until = c["until"] if c else 0.0
        if now < busy_until:
            return
        if m["step"] == "local":            # its worker is long done, but couldn't save that
            self._requeue(m["id"])
            self._tell(m)
        elif m["plan"] == "rescue":
            back = m["prev_reason"] or "no_answer"
            self.claims.end(m["id"], "expired")
            self._set(m["id"], status="failed", step="failed", reason=back, prev_reason=None)
            self._tell(m)
        elif m["plan"] == "agent_then_local" and now >= (m["local_at"] or 0):
            self._to_local(m["id"])
        elif m["plan"] == "agent":
            if now >= m["asked_at"] + s.give_up_s:
                self._fail(m["id"], "no_answer")
            elif now >= m["asked_at"] + s.agent_wait_s:
                self._ask_agents(m["id"])

    def keep_at_home(self) -> None:
        """`local` mode was switched on: agents lose their claims, links and hooks at once."""
        self.core.new_links()
        self.db.x("UPDATE claims SET ended='local_only' WHERE ended IS NULL AND local=0")
        self.db.x("UPDATE meals SET hook='' WHERE hook='pending'")
        self.db.x("UPDATE meals SET failed_at=NULL")
        for r in self.db.q("SELECT id, payload FROM notify_outbox WHERE status='pending'"):
            body = jload(r["payload"], {})
            if body.get("needs") == "agent":
                self.db.x("UPDATE notify_outbox SET payload=? WHERE id=?", (jdump(body | {"needs": "info", "priority": "low"}), r["id"]))
        for m in self.db.q("SELECT * FROM meals WHERE status='analysing' AND step IN ('waiting','taken') AND plan<>'fake'"):
            if m["plan"] == "rescue":
                self._set(m["id"], status="failed", step="failed", reason=m["prev_reason"], prev_reason=None)
            else:
                self._to_local(m["id"])
