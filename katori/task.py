"""What an analyser gets when it takes a meal (contract section 13)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .nutrients import tidy
from .tables import UNITS
from .times import DAY
from .who import Who

if TYPE_CHECKING:
    from .core import Core

LINK_S = 900


def my_foods(core: Core, limit: int = 40) -> list[dict[str, Any]]:
    """Foods with my own portion first, then what I ate most in the last 60 days."""
    own: dict[str, dict[str, Any]] = {}
    for p in core.my_foods.portions():
        own.setdefault(p["food"], {})[p["unit"]] = p["grams"]
    names = {r["id"]: r["name"] for r in core.db.q("SELECT id, name FROM foods WHERE deleted_at IS NULL AND gone=0 AND (kind='mine' OR id IN "
                                                   "(SELECT food_id FROM my_portions))")}
    ids = [i for i in own if i in names] + [f["id"] for f in core.foods.most_eaten(limit, core.clock.now() - 60 * DAY)] + list(names)
    out = []
    for fid in list(dict.fromkeys(ids))[:limit]:
        usual = core.foods.usual(fid)
        out.append({"id": fid, "name": names.get(fid) or core.foods.get(fid)["name"], "portions": own.get(fid, {}),
                    "usual": f"{tidy(usual['count'], 2)} {usual['unit']}" if usual else None})
    return out


def task_for(core: Core, who: Who, mid: int, base: str) -> dict[str, Any]:
    m, claim, until = core.flow.take(who, mid)
    iso = core.clock.iso
    task = {"meal": {"id": mid, "words": m["words"], "eaten_at": iso(m["eaten_at"]), "slot": m["slot"]}, "claim": claim, "until": iso(until),
            "my_foods": my_foods(core), "often_wrong": core.plate.often_wrong(), "units": list(UNITS)}
    if m["photo_id"]:
        task["photo_url"] = base + core.photos.link(m["photo_id"], "full", int(core.clock.now()) + LINK_S)
    return task
