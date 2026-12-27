"""What changed: one row per change, with undo, the live stream and the alerts to the notification center.

`record` runs inside the transaction of the change itself, so a change, its row and its alert are saved together.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import objects
from .db import Conflict, Forbidden, NotFound, jdump, jload
from .times import DAY
from .who import Who

if TYPE_CHECKING:
    from .core import Core

KEEP = 30 * DAY
STREAM = {"meal": "meal", "weight": "day", "water": "day", "suggestion": "day", "portion": "foods", "food": "foods",
          "favourite": "foods", "profile": "profile"}
THING = {"meal": "This meal", "portion": "Your portion", "food": "This food", "favourite": "This favourite", "weight": "This weight",
         "water": "This drink", "suggestion": "This suggestion", "profile": "Your profile"}


class Log:
    def __init__(self, core: Core) -> None:
        self.core, self.db = core, core.db

    def publish(self, type_: str, id_: Any = None, day: str | None = None) -> int:
        """Bump the change counter; open apps hear about it once the transaction is saved."""
        seq = self.db.next_seq()
        self.db.after(lambda: self.core.bus.publish({"type": type_, "id": id_, "day": day, "seq": seq}))
        return seq

    def record(self, who: Who, event: str, obj: str, title: str, summary: str, *, before: objects.State | None = None,
               after: objects.State | None = None, parent: int | None = None, needs: str = "info", priority: str = "low",
               day: str | None = None, undoes: int | None = None) -> int:
        kind, oid = objects.split(obj)
        c = self.core
        cid = self.db.x(
            "INSERT INTO activity(at,kind,object,title,summary,type,name,via,token_id,parent_id,before,after,undoes) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (c.clock.now(), f"katori.{event}", obj, title[:120], summary[:300], who.type, who.name, who.via, who.token_id, parent,
             jdump(before) if before is not None else None, jdump(after) if after is not None else None, undoes)).lastrowid
        if parent is None and who.change_id is None and before is not None:
            who.change_id = cid
        if kind != "water":
            c.notifier.enqueue(self.db.conn(), kind=event, object=obj, summary=summary or title,
                               actor={"type": who.type, "name": who.name, "via": who.via}, needs=needs, priority=priority,
                               fetch=self._fetch(kind, oid, title, day), at=c.clock.iso(c.clock.now()))
            self.db.after(c.notifier.wake)
        self.publish(STREAM[kind], oid, day)
        return cid

    @staticmethod
    def _fetch(kind: str, oid: Any, title: str, day: str | None) -> dict[str, Any]:
        if kind == "meal":
            return {"tool": "get_meal", "arguments": {"id": oid}}
        if kind in ("food", "portion", "favourite"):
            return {"tool": "lookup_food", "arguments": {"query": title}}
        if kind == "suggestion":
            return {"tool": "day", "arguments": {"date": day}}
        return {"tool": "profile", "arguments": {}}

    # -------------------------------------------------------------- reading

    def out(self, a: dict[str, Any]) -> dict[str, Any]:
        return {"id": a["id"], "at": self.core.clock.iso(a["at"]), "kind": a["kind"], "object": a["object"], "title": a["title"],
                "actor": {"type": a["type"], "name": a["name"], "via": a["via"]}, "summary": a["summary"],
                "can_undo": self._blocked(self._members(a)) is None, "undone": a["undone_by"] is not None}

    def list(self, start: str | None = None, end: str | None = None, kinds: str | list[str] | None = None, actor: str | None = None,
             limit: int = 50, cursor: str | None = None) -> dict[str, Any]:
        a, b = self.core.clock.span(start, end)
        sql, args = "SELECT * FROM activity WHERE 1=1", []
        if a is not None:
            sql, args = sql + " AND at>=?", args + [a]
        if b is not None:
            sql, args = sql + " AND at<?", args + [b]
        if kinds:
            raw = kinds.split(",") if isinstance(kinds, str) else kinds
            names = [k if k.startswith("katori.") else f"katori.{k}" for k in (x.strip() for x in raw) if k]
            if names:
                sql += " AND (" + " OR ".join(["kind=? OR kind LIKE ?"] * len(names)) + ")"
                args += [x for k in names for x in (k, k + ".%")]
        if actor:
            sql, args = sql + " AND (type=? OR name=? COLLATE NOCASE)", args + [actor, actor]
        page = self.core.page(sql, args, "at", limit, cursor)
        return {"changes": [self.out(r) for r in page["rows"]], "next_cursor": page["next_cursor"]}

    # -------------------------------------------------------------- undo

    def _members(self, a: dict[str, Any]) -> list[dict[str, Any]]:
        """The change and what still applies of the changes that belong to it."""
        return [a] + self.db.q("SELECT * FROM activity WHERE parent_id=? AND undone_by IS NULL ORDER BY id", (a["id"],))

    def _blocked(self, members: list[dict[str, Any]]) -> str | None:
        a = members[0]
        if a["undone_by"] is not None:
            return "This was already undone."
        if a["before"] is None or a["after"] is None or self.core.clock.now() - a["at"] > KEEP:
            return "This can't be undone any more."
        for m in members:
            if m["before"] is not None and objects.read(self.db, m["object"]) != jload(m["after"]):
                kind = objects.split(m["object"])[0]
                if m is a:
                    return "Changed again since then. Undo the newer change first."
                name = f"{THING[kind]} for {m['title']}" if kind == "portion" else THING[kind]
                return f"{name} was changed again since then. Undo that first."
        return None

    def undo(self, who: Who, change_id: int) -> dict[str, Any]:
        with self.db.tx():
            a = self.db.one("SELECT * FROM activity WHERE id=?", (change_id,))
            if a is None:
                raise NotFound("No such change.")
            if who.scope == "analyse" and a["token_id"] != who.token_id:
                raise Forbidden("This key can only undo its own changes.")
            members = self._members(a)
            why = self._blocked(members)
            if why:
                raise Conflict(why)
            now, top = self.core.clock.now(), None
            for m in members:
                if m["before"] is None:
                    continue
                objects.write(self.db, m["object"], jload(m["before"]), now)
                kind = objects.split(m["object"])[0]
                if kind in ("weight", "profile"):
                    self.core.profile.follow_weight()
                if kind == "meal" and jload(m["after"])["deleted"] and not jload(m["before"])["deleted"]:
                    self.core.flow.resume(objects.split(m["object"])[1], who)
                event = "deleted" if jload(m["before"]).get("deleted") else "restored" if jload(m["after"]).get("deleted") else "updated"
                cid = self.record(who, f"{kind}.{event}", m["object"], m["title"], f"Undone: {m['summary'] or m['title']}",
                                  before=jload(m["after"]), after=objects.read(self.db, m["object"]), parent=top, undoes=m["id"],
                                  day=jload(m["before"]).get("day"))
                top = top or cid
                self.db.x("UPDATE activity SET undone_by=? WHERE id=?", (cid, m["id"]))
                if m["undoes"]:             # undoing an undo: the first change counts again
                    self.db.x("UPDATE activity SET undone_by=NULL WHERE id=?", (m["undoes"],))
            return self.out(self.db.one("SELECT * FROM activity WHERE id=?", (top,)))  # type: ignore[arg-type]

    def forget(self, obj: str, title: str) -> None:
        """The object is gone for good: its changes stay listed under a plain title, their contents and the person's words go."""
        self.db.x("UPDATE activity SET before=NULL, after=NULL, title=?, summary='Deleted for good' WHERE object=?", (title, obj))
        self.db.x("DELETE FROM notify_outbox WHERE json_extract(payload, '$.object')=?", (obj,))         # alerts not sent yet

    def purge(self, now: float) -> None:
        self.db.x("UPDATE activity SET before=NULL, after=NULL WHERE at<? AND before IS NOT NULL", (now - KEEP,))
        self.db.x("DELETE FROM activity WHERE object LIKE 'meal:%' AND at<? AND CAST(substr(object,6) AS INTEGER) NOT IN "
                  "(SELECT id FROM meals)", (now - KEEP,))
