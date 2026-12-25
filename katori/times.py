"""Times: stored as UTC seconds, spoken as ISO 8601 in the server's zone, and phrases such as `last 7 days`."""

from __future__ import annotations

import re
import time
from datetime import date, datetime, timedelta
from typing import Callable
from zoneinfo import ZoneInfo

from .db import Invalid

DAY = 86400
PHRASES = "today, yesterday, last 7 days, this week, this month"


class Clock:
    """The server's idea of now. Tests replace `now`."""

    def __init__(self, tz: str, now: Callable[[], float] = time.time) -> None:
        self.tz, self.now = ZoneInfo(tz), now

    def local(self, ts: float) -> datetime:
        return datetime.fromtimestamp(ts, self.tz)

    def iso(self, ts: float | None) -> str | None:
        return None if ts is None else self.local(ts).isoformat(timespec="seconds")

    def day_of(self, ts: float) -> str:
        return self.local(ts).date().isoformat()

    def today(self) -> date:
        return self.local(self.now()).date()

    def start_of(self, d: date) -> float:
        return datetime(d.year, d.month, d.day, tzinfo=self.tz).timestamp()

    @staticmethod
    def _likely(got: date) -> None:
        """Dates at the ends of the calendar can't be moved to another zone or counted on from."""
        if not 1900 <= got.year <= 2200:
            raise ValueError("year")

    def parse(self, value: str) -> float:
        """A moment. Without an offset it is in the server's zone."""
        try:
            got = datetime.fromisoformat(value.strip())
            self._likely(got)
        except (ValueError, AttributeError):
            raise Invalid(f"'{value}' isn't a time like 2026-12-25T13:05:00+05:30.") from None
        return (got if got.tzinfo else got.replace(tzinfo=self.tz)).timestamp()

    def day(self, value: str | None) -> date:
        v = (value or "today").strip().lower()
        if v == "today":
            return self.today()
        if v == "yesterday":
            return self.today() - timedelta(days=1)
        try:
            got = date.fromisoformat(v)
            self._likely(got)
            return got
        except ValueError:
            raise Invalid(f"'{value}' isn't a date like 2026-12-25.") from None

    def _phrase(self, value: str) -> tuple[date, date] | None:
        t, v = self.today(), re.sub(r"[\s_]+", " ", value.strip().lower())
        return {"today": (t, t), "yesterday": (t - timedelta(days=1),) * 2, "last 7 days": (t - timedelta(days=6), t),
                "this week": (t - timedelta(days=t.weekday()), t), "this month": (t.replace(day=1), t)}.get(v)

    def span(self, start: str | None, end: str | None) -> tuple[float | None, float | None]:
        """`from` and `to` as UTC seconds, the end not included. A phrase in `from` alone sets both ends."""
        a = b = None
        if start:
            p = self._phrase(start)
            a = self.start_of(p[0]) if p else self._edge(start, False)
            if p and not end:
                b = self.start_of(p[1] + timedelta(days=1))
        if end:
            p = self._phrase(end)
            b = self.start_of(p[1] + timedelta(days=1)) if p else self._edge(end, True)
        if a is not None and b is not None and a > b:
            raise Invalid("`from` is after `to`.")
        return a, b

    def _edge(self, value: str, end: bool) -> float:
        try:
            d = date.fromisoformat(value.strip())
            self._likely(d)
            return self.start_of(d + timedelta(days=1)) if end else self.start_of(d)
        except ValueError:
            pass
        try:
            return self.parse(value) + (1 if end else 0)
        except Invalid:
            raise Invalid(f"'{value}' isn't a date, a time or one of: {PHRASES}.") from None

    def days(self, start: str | None, end: str | None, longest: int = 366) -> tuple[date, date]:
        """Whole days, both included; nothing given = the last 7 days."""
        a, b = self.span(start or (None if end else "last 7 days"), end)
        last = self.local(b - 1).date() if b is not None else self.today()
        first = self.local(a).date() if a is not None else last - timedelta(days=6)
        if first > last:
            raise Invalid("`from` is after `to`.")
        if (last - first).days >= longest:
            raise Invalid(f"At most {longest} days at a time.")
        return first, last


def slot_for(at: datetime) -> str:
    return "breakfast" if 4 <= at.hour < 11 else "lunch" if 11 <= at.hour < 16 else "snack" if 16 <= at.hour < 19 else "dinner"
