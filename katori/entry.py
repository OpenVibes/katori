"""Logging a meal, from a photo, words, a barcode, another meal, a favourite or a list of foods."""

from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from . import objects, words
from .db import DB, Conflict, Invalid, TooMany, jdump, jload
from .photos import Saved
from .plate import Item
from .times import DAY, slot_for
from .who import Who

if TYPE_CHECKING:
    from .core import Core

SOURCES = ("photo", "words", "barcode", "copy_of", "favourite_id", "items")
MEALS_AN_HOUR = 60


def client_hash(data: dict[str, Any], photo: bytes | None = None) -> str:
    kept = {k: v for k, v in data.items() if v is not None and k != "client_id"}
    return hashlib.sha256(jdump(sorted(kept.items())).encode() + hashlib.sha256(photo or b"").digest()).hexdigest()


def replay(db: DB, table: str, data: dict[str, Any], digest: str) -> int | None:
    """The id of what this client_id already made. Other content, or a deleted one, is a 409."""
    row = db.one(f"SELECT id, client_hash, deleted_at FROM {table} WHERE client_id=?", (data["client_id"],)) \
        if data.get("client_id") else None
    if row is None:
        return None
    if row["deleted_at"] is not None:
        raise Conflict("This was already saved and then deleted.", "deleted")
    if row["client_hash"] != digest:
        raise Conflict("Something else was already saved with this client_id.", "client_id_reused")
    return row["id"]


class Entry:
    def __init__(self, core: Core) -> None:
        self.core, self.db = core, core.db

    def _throttle(self, who: Who) -> None:
        since = self.core.clock.now() - 3600
        times = [r["at"] for r in self.db.q("SELECT at FROM activity WHERE kind='katori.meal.created' AND token_id IS ? AND at>? "
                                            "ORDER BY at", (who.token_id, since))]
        if len(times) >= MEALS_AN_HOUR:
            raise TooMany("That's 60 meals in an hour. Try again later.", retry_after=int(times[0] - since) + 1)

    def create(self, who: Who, data: dict[str, Any], photo: bytes | None = None) -> tuple[int, bool]:
        """(meal id, whether it is new)"""
        given = [s for s in SOURCES if data.get(s) not in (None, "") or (s == "photo" and photo)]
        if photo and "words" in given:
            given.remove("words")
        if len(given) != 1:
            raise Invalid("Send exactly one of: a photo, words, a barcode, copy_of, favourite_id or items.")
        source, digest = given[0], client_hash(data, photo)
        old = replay(self.db, "meals", data, digest)
        if old is not None:
            return old, False
        self._throttle(who)
        saved = self.core.photos.save(photo) if photo else None
        packet = self.core.packets.try_lookup(data["barcode"]) if source == "barcode" else None
        try:
            with self.db.tx():
                old = replay(self.db, "meals", data, digest)
                if old is not None:
                    if saved:
                        self.core.photos.discard(saved.file)
                    return old, False
                return self._save(who, data, source, saved, packet, digest), True
        except BaseException:
            if saved:
                self.core.photos.discard(saved.file)
            raise

    def eaten_at(self, data: dict[str, Any], saved: Saved | None) -> float:
        now = self.core.clock.now()
        if data.get("eaten_at"):
            at = self.core.clock.parse(data["eaten_at"])
            if at > now + 600:
                raise Invalid("The time of a meal can't be in the future.")
            return at
        taken = saved.taken_at if saved else None
        return taken if taken and now - 7 * DAY <= taken <= now else now

    def _save(self, who: Who, data: dict[str, Any], source: str, saved: Saved | None,
              packet: tuple[dict[str, Any] | None, str | None] | None, digest: str) -> int:
        clock, now = self.core.clock, self.core.clock.now()
        at = self.eaten_at(data, saved)
        slot = data.get("slot") or slot_for(clock.local(at))
        origin, reason, path, analyse = "person" if who.me else "agent", None, None, source == "photo"
        items: list[Item] = []
        if source == "words":
            copied = self._same_as(data["words"], at)
            read = None if copied is not None else self._read_words(data["words"])
            items, analyse = copied if copied is not None else read or [], copied is None and read is None
            source, path = ("copy", None) if copied is not None else ("words", "words" if read else None)
        elif source == "barcode":
            path, (food, reason) = "barcode", packet or (None, None)
            if food:
                items = [self._packet_item(food, data, who)]
        elif source == "copy_of":
            source = "copy"
            items = self.core.plate.copy(self.core.meals.items(self.core.flow.row(data["copy_of"])["id"]))
            if not items:
                raise Invalid("That meal has no foods to copy.")
        elif source == "favourite_id":
            source = "favourite"
            items = self.core.plate.copy(self.core.journal.favourite(data["favourite_id"]))
        elif source == "items":
            source = "hand"
            items = [self.core.plate.build(a, origin)[0] | {"answered": None} for a in data["items"]]
        if source in ("copy", "favourite") and not who.me:
            items = [i | {"checked": 0} for i in items]
        amount = {k: data[k] for k in ("count", "unit", "grams") if data.get(k) is not None}
        status = "failed" if reason else "analysing" if analyse else "confirmed" if items and all(i["checked"] for i in items) else "estimate"
        mid = self.db.x(
            """INSERT INTO meals(client_id,client_hash,source,words,barcode,amount,slot,day,eaten_at,photo_id,status,step,path,reason,settled,
               key_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (data.get("client_id"), digest, source, (data.get("words") or "").strip(), data.get("barcode"), jdump(amount) if amount else None,
             slot, clock.day_of(at), at, self.core.photos.add(saved) if saved else None, status,
             None if source in ("copy", "favourite", "hand") else "failed" if reason else "done", path, reason,
             "" if analyse or reason else "person", None if who.me else who.token_id, now, now)).lastrowid
        for n, i in enumerate(items):
            self.core.plate.insert(mid, i, n)
        if analyse:
            self.core.flow.start(mid, who, first=True)
        m, title = self.core.flow.row(mid), self.core.meals.title(mid)
        after = objects.read(self.db, f"meal:{mid}")
        agent = who.me and self.core.flow.wants_agent(mid)
        self.core.log.record(who, "meal.created", f"meal:{mid}", title, f"New {self.core.meals.headline(m)}" if analyse or not items else title,
                             before=after and after | {"deleted": True}, after=after, needs="agent" if agent else "info",
                             priority="normal" if agent else "low", day=m["day"])
        return mid

    def _read_words(self, text: str) -> list[Item] | None:
        """Foods from typed words, or None when one part isn't clear."""
        items = []
        for part in words.split(text):
            pieces = [part] if self.core.foods.find(part) else words.split_and(part)
            for piece in pieces:
                # "2% milk" or "half fry" is a food's own name, not an amount.
                got = words.Part(piece) if self.core.foods.find(piece) else words.read(piece)
                food = self.core.foods.find(got.food) if got else None
                if got is None or food is None:
                    return None
                unit = got.unit
                if got.count is not None and unit is None and self.core.foods.last_unit(food["id"]) is None:
                    have = {p["unit"] for p in self.core.foods.portions_of(food["id"])}
                    unit = next((u for u in ("piece", "slice") if u in have), None)
                sure = "high" if got.count is not None or got.grams is not None else "medium"
                try:
                    amount = {"count": got.count if got.count is not None or got.grams is not None else 1.0, "unit": unit, "grams": got.grams}
                    items.append(self.core.plate.build({"food": food["id"], "confidence": sure, **amount}, "agent")[0] | {"answered": None})
                except Invalid:
                    return None
        return items or None

    def _same_as(self, text: str, at: float) -> list[Item] | None:
        m = words.SAME.match(text)
        if m is None:
            return None
        when, slot = m[1].lower(), m[2].lower()
        day = self.core.clock.local(at).date() - timedelta(days=1 if when == "yesterday" else 0)
        sql, args = ("eaten_at<?", at) if when == "last" else ("day=?", day.isoformat())
        row = self.db.one(f"SELECT id FROM meals WHERE slot=? AND {sql} AND deleted_at IS NULL AND EXISTS "
                          "(SELECT 1 FROM items WHERE meal_id=meals.id) ORDER BY eaten_at DESC LIMIT 1", (slot, args))
        if row is None:
            raise Invalid(f"No {slot} {when if when != 'last' else 'yet'} to copy.")
        return self.core.plate.copy(self.core.meals.items(row["id"]))

    def _packet_item(self, food: dict[str, Any], amount: dict[str, Any], who: Who) -> Item:
        given = {k: amount[k] for k in ("count", "unit", "grams") if amount.get(k) is not None}
        if given:
            return self.core.plate.build({"food": food["id"], "confidence": "high", **given}, "person" if who.me else "agent")[0] | {"answered": None}
        serving = self.core.foods.portion(food["id"], "serving")
        guess = {"count": 1.0, "unit": "serving"} if serving else {"grams": 100.0}
        return self.core.plate.build({"food": food["id"], "confidence": "low", **guess}, "agent")[0] | {"answered": None}

    def scan_again(self, who: Who, mid: int) -> None:
        """`/analyse` for a packet: look the digits up again, with the amount that was sent."""
        m = self.core.flow.row(mid)
        food, reason = self.core.packets.try_lookup(m["barcode"])
        with self.db.tx():
            if self.core.flow.row(mid)["updated_at"] != m["updated_at"] or m["deleted_at"] is not None:
                raise Conflict("This meal was changed meanwhile.")
            if any(i["checked"] for i in self.core.meals.items(mid)) and not who.me:
                raise Conflict("The person has checked this meal. Ask them to change it.", "edited")
            before = objects.read(self.db, f"meal:{mid}")
            if food:
                self.db.x("DELETE FROM items WHERE meal_id=?", (mid,))
                item = self._packet_item(food, jload(m["amount"], {}), who)
                self.core.plate.insert(mid, item, 0)
                self.db.x("UPDATE meals SET status=?, step='done', reason=NULL, settled='person', tries=tries+1, updated_at=? WHERE id=?",
                          ("confirmed" if item["checked"] else "estimate", self.core.clock.now(), mid))
            elif m["status"] == "failed":
                self.db.x("UPDATE meals SET reason=?, tries=tries+1 WHERE id=?", (reason, mid))
            self.core.meals.log(who, mid, before, self.core.meals.title(mid) if food else "The packet still can't be found")
