"""SQLite storage: one file in the data volume, WAL mode, a connection per thread, a schema version row.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any, Callable, Iterator

from .notify import OUTBOX_SCHEMA

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_version(version INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL, name TEXT NOT NULL DEFAULT '', password TEXT, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS tokens(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,                             -- session | key
  name TEXT NOT NULL DEFAULT '', prefix TEXT NOT NULL, hash TEXT UNIQUE NOT NULL,
  scope TEXT NOT NULL,                            -- session | read | analyse | full
  client TEXT NOT NULL DEFAULT 'web',             -- web | phone, for sessions
  created_at REAL NOT NULL, last_used_at REAL, expires_at REAL
);

CREATE TABLE IF NOT EXISTS foods(
  id TEXT PRIMARY KEY,                            -- usda:1 | dish:roti | mine:3 | off:890…
  kind TEXT NOT NULL,                             -- table | dish | mine | packet
  name TEXT NOT NULL, aliases TEXT NOT NULL DEFAULT '[]', grp TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT '',
  diet TEXT NOT NULL DEFAULT 'veg',
  per100 TEXT NOT NULL, partial TEXT NOT NULL DEFAULT '[]',
  based_on TEXT, strength REAL, serving_g REAL,
  source TEXT NOT NULL DEFAULT '', basis TEXT NOT NULL DEFAULT '',
  position INTEGER NOT NULL DEFAULT 0,
  gone INTEGER NOT NULL DEFAULT 0,                -- no longer in the food files
  created_at REAL NOT NULL, updated_at REAL NOT NULL, deleted_at REAL
);
CREATE TABLE IF NOT EXISTS food_portions(
  food_id TEXT NOT NULL,                          -- '*' = the unit in general
  unit TEXT NOT NULL, grams REAL NOT NULL, position INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(food_id, unit)
);
CREATE TABLE IF NOT EXISTS my_portions(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  food_id TEXT NOT NULL, unit TEXT NOT NULL, grams REAL NOT NULL, times INTEGER NOT NULL DEFAULT 1,
  created_at REAL NOT NULL, updated_at REAL NOT NULL, deleted_at REAL,
  UNIQUE(food_id, unit)
);
CREATE TABLE IF NOT EXISTS photos(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  file TEXT NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS meals(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_id TEXT UNIQUE, client_hash TEXT,
  source TEXT NOT NULL, words TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
  barcode TEXT, amount TEXT,                      -- a packet's requested {count,unit,grams}
  slot TEXT NOT NULL, day TEXT NOT NULL, eaten_at REAL NOT NULL,
  photo_id INTEGER REFERENCES photos(id),
  status TEXT NOT NULL,                           -- analysing | estimate | confirmed | failed
  step TEXT, path TEXT, by TEXT NOT NULL DEFAULT '', reason TEXT,
  tries INTEGER NOT NULL DEFAULT 0,
  plan TEXT NOT NULL DEFAULT '',                  -- agent_then_local | agent | local | rescue | fake
  asked_at REAL, local_at REAL, failed_at REAL,   -- failed_at only while the meal is open to a rescue
  prev_reason TEXT,                               -- what a rescue falls back to
  hook TEXT NOT NULL DEFAULT '',                  -- '' | pending | sent
  waiting_sent INTEGER NOT NULL DEFAULT 0,        -- meal.waiting went out for this try
  settled TEXT NOT NULL DEFAULT '',               -- '' | answer | person
  key_id INTEGER,                                 -- the key that logged it, null = the person
  created_at REAL NOT NULL, updated_at REAL NOT NULL, deleted_at REAL
);
CREATE INDEX IF NOT EXISTS meals_day ON meals(day);
CREATE INDEX IF NOT EXISTS meals_eaten ON meals(eaten_at, id);
CREATE INDEX IF NOT EXISTS meals_open ON meals(status, step);
CREATE TABLE IF NOT EXISTS items(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  meal_id INTEGER NOT NULL REFERENCES meals(id) ON DELETE CASCADE,
  position INTEGER NOT NULL, food TEXT, name TEXT NOT NULL,
  count REAL, unit TEXT, unit_grams REAL, grams REAL NOT NULL, grams_from TEXT NOT NULL,
  confidence TEXT, checked INTEGER NOT NULL DEFAULT 0,
  answered TEXT,                                  -- the name as the analyser gave it
  swapped INTEGER NOT NULL DEFAULT 0,             -- the person chose another food: "you said A, it was B"
  per100 TEXT NOT NULL, partial TEXT NOT NULL     -- the food's values when this was saved
);
CREATE INDEX IF NOT EXISTS items_meal ON items(meal_id, position);
CREATE INDEX IF NOT EXISTS items_food ON items(food);
CREATE TABLE IF NOT EXISTS claims(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  meal_id INTEGER NOT NULL REFERENCES meals(id) ON DELETE CASCADE,
  hash TEXT NOT NULL, holder TEXT NOT NULL, token_id INTEGER, local INTEGER NOT NULL DEFAULT 0,
  try INTEGER NOT NULL, until REAL NOT NULL,
  ended TEXT                                      -- answered | edited | deleted | local_only | passed | expired
);
CREATE UNIQUE INDEX IF NOT EXISTS claims_one ON claims(meal_id) WHERE ended IS NULL;
CREATE INDEX IF NOT EXISTS claims_hash ON claims(hash);

CREATE TABLE IF NOT EXISTS favourites(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, items TEXT NOT NULL,
  created_at REAL NOT NULL, updated_at REAL NOT NULL, deleted_at REAL
);
CREATE TABLE IF NOT EXISTS weights(
  id INTEGER PRIMARY KEY AUTOINCREMENT, client_id TEXT UNIQUE, client_hash TEXT, kg REAL NOT NULL, at REAL NOT NULL,
  created_at REAL NOT NULL, updated_at REAL NOT NULL, deleted_at REAL
);
CREATE TABLE IF NOT EXISTS water(
  id INTEGER PRIMARY KEY AUTOINCREMENT, client_id TEXT UNIQUE, client_hash TEXT, ml INTEGER NOT NULL,
  at REAL NOT NULL, day TEXT NOT NULL,
  created_at REAL NOT NULL, updated_at REAL NOT NULL, deleted_at REAL
);
CREATE INDEX IF NOT EXISTS water_day ON water(day);
CREATE TABLE IF NOT EXISTS suggestions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, text TEXT NOT NULL, foods TEXT NOT NULL DEFAULT '[]',
  by TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL, deleted_at REAL
);
CREATE TABLE IF NOT EXISTS profile_versions(      -- targets belong to days: each version counts from its day on
  from_day TEXT PRIMARY KEY, data TEXT NOT NULL, updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS activity(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at REAL NOT NULL, kind TEXT NOT NULL, object TEXT NOT NULL, title TEXT NOT NULL DEFAULT '', summary TEXT NOT NULL DEFAULT '',
  type TEXT NOT NULL, name TEXT NOT NULL, via TEXT NOT NULL, token_id INTEGER,
  parent_id INTEGER,                              -- the action this change belongs to
  before TEXT, after TEXT,                        -- states for undo, null = can't be undone
  undoes INTEGER, undone_by INTEGER
);
CREATE INDEX IF NOT EXISTS activity_object ON activity(object, id);
CREATE INDEX IF NOT EXISTS activity_parent ON activity(parent_id);
CREATE INDEX IF NOT EXISTS activity_at ON activity(at, id);
"""


class AppError(Exception):
    status = 400

    def __init__(self, detail: str, code: str = "", retry_after: int | None = None):
        super().__init__(detail)
        self.detail, self.code, self.retry_after = detail, code, retry_after


class Invalid(AppError):
    status = 400


class Unauthorized(AppError):
    status = 401


class Forbidden(AppError):
    status = 403


class NotFound(AppError):
    status = 404


class Conflict(AppError):
    status = 409


class TooLarge(AppError):
    status = 413


class WrongType(AppError):
    status = 415


class TooMany(AppError):
    status = 429


class Unavailable(AppError):
    status = 503


def jload(v: Any, default: Any = None) -> Any:
    if v is None or v == "":
        return default
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return default


def jdump(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


class DB:
    def __init__(self, path: Path | str):
        self.path = str(path)
        self._local = threading.local()
        self.rollbacks = 0                          # a cache keyed by the change counter must also watch this
        c = sqlite3.connect(self.path, timeout=30)
        with suppress(OSError):                     # some mounts know no owners
            os.chmod(self.path, 0o600)              # it holds password hashes; the files beside it copy this
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        c.executescript(OUTBOX_SCHEMA)
        if c.execute("SELECT version FROM schema_version").fetchone() is None:
            c.execute("INSERT INTO schema_version(version) VALUES(?)", (SCHEMA_VERSION,))
        c.commit()
        c.close()

    def conn(self) -> sqlite3.Connection:
        c = getattr(self._local, "c", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=30, isolation_level=None, check_same_thread=False)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA synchronous=NORMAL")
            c.execute("PRAGMA busy_timeout=30000")
            self._local.c = c
        return c

    def q(self, sql: str, args: tuple | list | dict = ()) -> list[dict[str, Any]]:
        return [dict(r) for r in self.conn().execute(sql, args).fetchall()]

    def one(self, sql: str, args: tuple | list | dict = ()) -> dict[str, Any] | None:
        r = self.conn().execute(sql, args).fetchone()
        return dict(r) if r else None

    def val(self, sql: str, args: tuple | list | dict = (), default: Any = None) -> Any:
        r = self.conn().execute(sql, args).fetchone()
        return r[0] if r and r[0] is not None else default

    def x(self, sql: str, args: tuple | list | dict = ()) -> sqlite3.Cursor:
        return self.conn().execute(sql, args)

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        c = self.conn()
        if c.in_transaction:
            yield c
            return
        c.execute("BEGIN IMMEDIATE")
        self._local.after = []
        try:
            yield c
            c.execute("COMMIT")
        except BaseException:
            c.execute("ROLLBACK")
            self.rollbacks += 1
            self._local.after = []
            raise
        todo, self._local.after = self._local.after, []
        for fn in todo:
            fn()

    def after(self, fn: Callable[[], None]) -> None:
        """Run `fn` once the current transaction is saved, or now when there is none."""
        if self.conn().in_transaction:
            self._local.after.append(fn)
        else:
            fn()

    def next_seq(self) -> int:
        """The change counter clients sync from. Call inside a transaction."""
        return self.x("INSERT INTO meta(key,value) VALUES('seq','1') "
                      "ON CONFLICT(key) DO UPDATE SET value=CAST(value AS INTEGER)+1 RETURNING CAST(value AS INTEGER)").fetchone()[0]

    def meta(self, key: str, default: Any = None) -> Any:
        return jload(self.val("SELECT value FROM meta WHERE key=?", (key,)), default)

    def set_meta(self, key: str, value: Any) -> None:
        self.x("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               (key, jdump(value)))
