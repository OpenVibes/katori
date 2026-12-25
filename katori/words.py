"""Typed words, such as "2 roti, 1 katori dal", without any model. One part that isn't clear makes the whole text unclear."""

from __future__ import annotations

import re
from dataclasses import dataclass

NUMBERS = {"half": .5, "aadha": .5, "adha": .5, "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
           "seven": 7, "eight": 8, "nine": 9, "ten": 10, "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5}
FRACTIONS = {"½": .5, "¼": .25, "¾": .75}
UNIT_WORDS = {"small bowl": "katori", "big spoon": "tbsp", "small bowls": "katori", "big spoons": "tbsp",
              "piece": "piece", "pc": "piece", "pcs": "piece", "slice": "slice", "katori": "katori", "bowl": "bowl", "glass": "glass",
              "cup": "cup", "plate": "plate", "tbsp": "tbsp", "tablespoon": "tbsp", "tsp": "tsp", "teaspoon": "tsp", "spoon": "tsp",
              "chammach": "tsp", "serving": "serving"}
UNIT_WORDS |= {w + "s": u for w, u in list(UNIT_WORDS.items()) if " " not in w and w not in ("pcs", "glass")} | {"glasses": "glass"}
GRAMS = {"g": 1, "gm": 1, "gms": 1, "gram": 1, "grams": 1, "kg": 1000, "ml": 1, "l": 1000, "litre": 1000, "liter": 1000}
_STYLE = re.compile(r"half[\s-]+(?:fried|fry|boiled|cooked)\b")        # a way of cooking, not an amount
_NUMBER = re.compile(r"(\d+)\s+(\d+)\s*/\s*(\d+)|(\d+)\s*/\s*(\d+)|(\d+(?:\.\d+)?)\s*([½¼¾])?|([½¼¾])")
SAME = re.compile(r"^\s*(?:the\s+)?same\s+as\s+(yesterday|today|last)(?:['’]?s)?\s+(breakfast|lunch|snack|dinner)\s*\.?\s*$", re.I)


@dataclass(frozen=True)
class Part:
    food: str
    count: float | None = None
    unit: str | None = None
    grams: float | None = None


def split(text: str) -> list[str]:
    """Parts between commas, plus signs, semicolons and lines. `and` is left inside, for `parts`."""
    return [p for p in (x.strip(" .") for x in re.split(r"[,+;\n]+", text)) if p]


def split_and(part: str) -> list[str]:
    return [p for p in (x.strip(" .") for x in re.split(r"\s+(?:and|&)\s+|\s*&\s*|^and\s+", part, flags=re.I)) if p]


def read(part: str) -> Part | None:
    """`[how many] [unit] [of] food`"""
    rest, count = part.strip().lower(), None
    m = _NUMBER.match(rest)
    if _STYLE.match(rest) or (m and rest[m.end():].lstrip().startswith("%")):
        return _named(rest)
    if m:
        whole, top, low, t2, l2, n, frac, alone = m.groups()
        if (low and not int(low)) or (l2 and not int(l2)):
            return None
        count = (int(whole) + int(top) / int(low) if whole else int(t2) / int(l2) if t2
                 else float(n) + FRACTIONS.get(frac or "", 0) if n else FRACTIONS[alone])
        rest = rest[m.end():].lstrip(" x×")
    else:
        first, _, tail = rest.partition(" ")
        if first in NUMBERS and tail:
            count, rest = NUMBERS[first], tail.strip()
    first, _, tail = rest.partition(" ")
    if first in ("a", "an") and tail:       # "half a katori dal"
        first, _, tail = (rest := tail.strip()).partition(" ")
    if first in GRAMS and count is not None and tail:
        return _named(tail, grams=count * GRAMS[first])
    for size in (2, 1):
        words = rest.split()
        unit = UNIT_WORDS.get(" ".join(words[:size])) if len(words) > size else None
        if unit:
            return _named(" ".join(words[size:]), count=count, unit=unit)
    return _named(rest, count=count)


def _named(food: str, **kw) -> Part | None:  # type: ignore[no-untyped-def]
    food = re.sub(r"^of\s+", "", food.strip()).strip()
    return Part(food, **kw) if re.search(r"[^\W\d_]", food) else None
