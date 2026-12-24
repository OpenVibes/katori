"""Packets by barcode, from Open Food Facts. Only the digits are sent, and only when a barcode is scanned."""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, Any

import httpx

from . import __version__
from .db import Invalid, NotFound, Unavailable, jdump
from .nutrients import NUTRIENTS, Values
from .times import DAY

if TYPE_CHECKING:
    from .core import Core

log = logging.getLogger("katori")
FRESH = 90 * DAY
# Open Food Facts keeps everything but energy in grams per 100 g.
FIELDS = {"protein_g": ("proteins", 1), "carbs_g": ("carbohydrates", 1), "fat_g": ("fat", 1), "fibre_g": ("fiber", 1),
          "sugar_g": ("sugars", 1), "sodium_mg": ("sodium", 1e3), "iron_mg": ("iron", 1e3), "calcium_mg": ("calcium", 1e3),
          "b12_ug": ("vitamin-b12", 1e6), "vitd_ug": ("vitamin-d", 1e6)}


def _number(value: Any) -> float | None:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if 0 <= n < 1e6 else None


def values(nutriments: dict[str, Any]) -> Values:
    out: Values = {n: None for n in NUTRIENTS}
    kcal, kj = _number(nutriments.get("energy-kcal_100g")), _number(nutriments.get("energy_100g"))
    out["kcal"] = kcal if kcal is not None else kj / 4.184 if kj is not None else None
    if out["kcal"] is not None and out["kcal"] > 900:
        out["kcal"] = None
    for name, (key, factor) in FIELDS.items():
        n = _number(nutriments.get(f"{key}_100g"))
        out[name] = None if n is None or n > 100 else n * factor
    return out


class Packets:
    def __init__(self, core: Core) -> None:
        self.core, self.db = core, core.db

    def lookup(self, digits: str) -> dict[str, Any]:
        """The food behind a barcode: mine first, then what is stored, then Open Food Facts."""
        digits = (digits or "").strip()
        if not re.fullmatch(r"\d{8,14}", digits):
            raise Invalid("A barcode has 8 to 14 digits.")
        mine = self.db.one("SELECT f.* FROM foods f, json_each(f.aliases) a WHERE f.kind='mine' AND f.deleted_at IS NULL AND a.value=?",
                           (digits,))
        if mine:
            return self.core.foods.parse(mine)
        kept = self.db.one("SELECT * FROM foods WHERE id=?", (f"off:{digits}",))
        if kept and self.core.clock.now() - kept["updated_at"] < FRESH:
            return self.core.foods.parse(kept)
        try:
            self._save(digits, self._fetch(digits))
        except (Unavailable, NotFound):
            if not kept:
                raise
        return self.core.foods.get(f"off:{digits}")

    def try_lookup(self, digits: str) -> tuple[dict[str, Any] | None, str | None]:
        """(food, None), or (None, why not): a scanned packet is kept either way."""
        try:
            return self.lookup(digits), None
        except (NotFound, Unavailable) as e:
            return None, e.code

    def _fetch(self, digits: str) -> dict[str, Any]:
        s = self.core.settings
        if not s.barcodes:
            raise Unavailable("Looking up packets is turned off on this server.", "barcode_unreachable")
        try:
            r = httpx.get(f"{s.off_url}/api/v2/product/{digits}.json", timeout=8, follow_redirects=True,
                          headers={"User-Agent": f"Katori/{__version__}"},
                          params={"fields": "product_name,product_name_en,brands,nutriments,serving_quantity"})
            body = r.json() if r.status_code in (200, 404) else None
        except (httpx.HTTPError, ValueError) as e:
            log.info("Open Food Facts didn't answer: %s", type(e).__name__)
            body = None
        if not isinstance(body, dict):
            raise Unavailable("Couldn't reach Open Food Facts. Try again later.", "barcode_unreachable")
        product = body.get("product")
        if not isinstance(product, dict) or not (product.get("product_name_en") or product.get("product_name")):
            raise NotFound("This packet isn't in Open Food Facts.", "barcode_unknown")
        return product

    def _save(self, digits: str, p: dict[str, Any]) -> None:
        fid, now = f"off:{digits}", self.core.clock.now()
        per100 = values(p.get("nutriments") or {})
        name = " ".join(str(p.get("product_name_en") or p["product_name"]).split())[:120]
        brand = str(p.get("brands") or "").split(",")[0].strip()[:60]
        serving = _number(p.get("serving_quantity"))
        serving = serving if serving and 1 <= serving <= 2000 else None
        with self.db.tx():
            self.db.x("""INSERT INTO foods(id,kind,name,aliases,grp,per100,partial,serving_g,source,basis,created_at,updated_at)
                         VALUES(?,'packet',?,'[]','packet',?,?,?,'Open Food Facts',?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,
                         per100=excluded.per100, partial=excluded.partial, serving_g=excluded.serving_g, basis=excluded.basis,
                         updated_at=excluded.updated_at""",
                      (fid, name, jdump(per100), jdump([n for n in NUTRIENTS if per100[n] is None]), serving, brand, now, now))
            self.db.x("DELETE FROM food_portions WHERE food_id=?", (fid,))
            if serving:
                self.db.x("INSERT INTO food_portions(food_id,unit,grams) VALUES(?,'serving',?)", (fid, serving))
            self.core.log.publish("foods", fid)


