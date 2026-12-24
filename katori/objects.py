"""Every undoable object as a small state that can be read, compared and put back.

A change is undone by putting its `before` state back, and only while the object still is in its `after` state.
So a newer change blocks the undo, and a change that was itself undone doesn't.
"""

from __future__ import annotations

from typing import Any

from .db import DB, jdump, jload

State = dict[str, Any]
PLAIN = {
    "weight": ("weights", ("kg", "at")),
    "water": ("water", ("ml", "at", "day")),
    "favourite": ("favourites", ("name", "items")),
    "suggestion": ("suggestions", ("day", "text", "foods", "by")),
    "portion": ("my_portions", ("grams", "times")),
    "food": ("foods", ("name", "aliases", "per100", "partial", "based_on", "strength", "diet", "grp", "basis")),
}
MEAL = ("slot", "eaten_at", "day", "words", "note")
ANALYSIS = ("status", "path", "by", "reason", "settled")
ITEM = ("id", "position", "food", "name", "count", "unit", "unit_grams", "grams", "grams_from", "confidence", "checked",
        "answered", "swapped", "per100", "partial")


def split(obj: str) -> tuple[str, Any]:
    kind, _, rest = obj.partition(":")
    return kind, rest if kind == "food" else int(rest) if rest else None


def read(db: DB, obj: str) -> State | None:
    kind, oid = split(obj)
    if kind == "meal":
        m = db.one("SELECT * FROM meals WHERE id=?", (oid,))
        if m is None:
            return None
        if m["status"] == "analysing":      # a running analysis is never brought back
            m |= {"status": "failed", "reason": "no_answer", "settled": ""}
        return {k: m[k] for k in MEAL + ANALYSIS} | {
            "deleted": m["deleted_at"] is not None,
            "items": db.q(f"SELECT {','.join(ITEM)} FROM items WHERE meal_id=? ORDER BY position, id", (oid,))}
    if kind == "profile":
        row = db.one("SELECT * FROM profile_versions ORDER BY from_day DESC LIMIT 1")
        data = jload(row["data"], {}) if row else {}
        data.pop("weight_kg", None)         # follows the weighings, not the profile
        return {"from_day": row["from_day"] if row else None, "data": data}
    if kind not in PLAIN:
        return None
    table, cols = PLAIN[kind]
    r = db.one(f"SELECT * FROM {table} WHERE id=?", (oid,))
    return None if r is None else {c: r[c] for c in cols} | {"deleted": r["deleted_at"] is not None}


def write(db: DB, obj: str, s: State, now: float) -> None:
    kind, oid = split(obj)
    if kind == "meal":
        _write_meal(db, oid, s, now)
    elif kind == "profile":
        _write_profile(db, s, now)
    else:
        table, cols = PLAIN[kind]
        db.x(f"UPDATE {table} SET {','.join(c + '=?' for c in cols)}, updated_at=?, deleted_at=? WHERE id=?",
             (*(s[c] for c in cols), now, now if s["deleted"] else None, oid))


def _write_meal(db: DB, mid: int, s: State, now: float) -> None:
    cur = read(db, f"meal:{mid}")
    assert cur is not None
    db.x(f"UPDATE meals SET {','.join(c + '=?' for c in MEAL)}, updated_at=? WHERE id=?", (*(s[c] for c in MEAL), now, mid))
    if s["deleted"] != cur["deleted"]:
        db.x("UPDATE meals SET deleted_at=? WHERE id=?", (now if s["deleted"] else None, mid))
    same = all(s[k] == cur[k] for k in ANALYSIS) and s["items"] == cur["items"]
    if not same or s["deleted"]:
        db.x("UPDATE claims SET ended=? WHERE meal_id=? AND ended IS NULL", ("deleted" if s["deleted"] else "edited", mid))
        db.x(f"""UPDATE meals SET {','.join(c + '=?' for c in ANALYSIS)}, step=?, hook='', local_at=NULL, failed_at=NULL
                 WHERE id=?""", (*(s[c] for c in ANALYSIS), "failed" if s["status"] == "failed" else "done", mid))
    if s["items"] != cur["items"]:
        db.x("DELETE FROM items WHERE meal_id=?", (mid,))
        for it in s["items"]:
            db.x(f"INSERT INTO items(meal_id,{','.join(ITEM)}) VALUES(?{',?' * len(ITEM)})", (mid, *(it[c] for c in ITEM)))


def _write_profile(db: DB, s: State, now: float) -> None:
    latest = db.one("SELECT * FROM profile_versions ORDER BY from_day DESC LIMIT 1")
    weight = (jload(latest["data"], {}) if latest else {}).get("weight_kg")
    if latest and s["from_day"] != latest["from_day"]:
        db.x("DELETE FROM profile_versions WHERE from_day=?", (latest["from_day"],))
    if s["from_day"]:
        db.x("INSERT OR REPLACE INTO profile_versions(from_day,data,updated_at) VALUES(?,?,?)",
             (s["from_day"], jdump(s["data"] | {"weight_kg": weight}), now))
