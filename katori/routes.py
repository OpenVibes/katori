"""Foods, days, targets, weights, water, changes, and what keeps the apps up to date."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import timedelta
from typing import Annotated, Any, AsyncIterator, Literal

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from .deps import raw_token
from .routes_meals import Analyser, C, Full, Reader
from .shapes import Diet, FavouriteIn, FoodIn, PortionIn, ProfileIn, SuggestionIn, WaterIn, WeightIn, plain

router = APIRouter(prefix="/api/v1")
From = Annotated[str | None, Query(alias="from")]
BEAT_S = 25


@router.get("/foods")
def foods(_: Reader, core: C, q: str = "", kind: Literal["table", "dish", "mine", "packet"] | None = None, diet: Diet | None = None,
          start: From = None, to: str | None = None, limit: int = 50, cursor: str | None = None) -> dict[str, Any]:
    return core.foods.search(q, kind, diet, start, to, limit, cursor)


@router.get("/foods/{fid}")
def food(fid: str, _: Reader, core: C) -> dict[str, Any]:
    return core.foods.out(core.foods.get(fid))


@router.post("/foods", status_code=201)
def make_food(body: FoodIn, who: Full, core: C, response: Response, dry: bool = False) -> dict[str, Any]:
    response.status_code = 200 if dry else 201
    return core.my_foods.create(who, plain(body), dry)


@router.patch("/foods/{fid}")
def patch_food(fid: str, body: FoodIn, who: Full, core: C) -> dict[str, Any]:
    return core.my_foods.patch(who, fid, plain(body))


@router.delete("/foods/{fid}")
def delete_food(fid: str, who: Full, core: C) -> dict[str, Any]:
    core.my_foods.delete(who, fid)
    return {"ok": True}


@router.get("/barcode/{digits}")
def barcode(digits: str, _: Reader, core: C) -> dict[str, Any]:
    return core.foods.out(core.packets.lookup(digits))


@router.get("/portions")
def portions(_: Reader, core: C) -> dict[str, Any]:
    return {"portions": core.my_foods.portions()}


@router.put("/portions")
def set_portion(body: PortionIn, who: Full, core: C) -> dict[str, Any]:
    return core.my_foods.set_portion(who, body.food, body.unit, body.grams)[0]


@router.delete("/portions/{pid}")
def forget_portion(pid: int, who: Full, core: C) -> dict[str, Any]:
    core.my_foods.forget_portion(who, pid)
    return {"ok": True}


@router.get("/favourites")
def favourites(_: Reader, core: C) -> dict[str, Any]:
    return {"favourites": core.journal.favourites()}


@router.post("/favourites", status_code=201)
def add_favourite(body: FavouriteIn, who: Full, core: C) -> dict[str, Any]:
    return core.journal.add_favourite(who, body.meal_id, body.name)


@router.get("/day")
def day(who: Reader, core: C, date: str = "today") -> dict[str, Any]:
    return core.days.day(core.clock.day(date), who)


@router.get("/range")
def range_(_: Reader, core: C, start: From = None, to: str | None = None) -> dict[str, Any]:
    return core.days.range(*core.clock.days(start, to))


@router.get("/profile")
def profile(_: Reader, core: C) -> dict[str, Any]:
    return core.profile.out()


@router.patch("/profile")
def patch_profile(body: ProfileIn, who: Full, core: C, dry: bool = False) -> dict[str, Any]:
    return core.profile.patch(who, body.sent(), dry)


@router.get("/weights")
def weights(_: Reader, core: C, start: From = None, to: str | None = None, by: str = "eaten", limit: int = 50,
            cursor: str | None = None) -> dict[str, Any]:
    return core.journal.weights(start, to, by, limit, cursor)


@router.post("/weights", status_code=201)
def add_weight(body: WeightIn, who: Full, core: C, response: Response) -> dict[str, Any]:
    got, new = core.journal.add_weight(who, plain(body))
    response.status_code = 201 if new else 200
    return got


@router.post("/water", status_code=201)
def add_water(body: WaterIn, who: Full, core: C, response: Response) -> dict[str, Any]:
    got, new = core.journal.add_water(who, plain(body))
    response.status_code = 201 if new else 200
    return got


@router.post("/suggestions", status_code=201)
def suggest(body: SuggestionIn, who: Analyser, core: C) -> dict[str, Any]:
    return core.journal.suggest(who, body.text, [f.model_dump() for f in body.foods], body.day)


@router.delete("/weights/{rid}")
def delete_weight(rid: int, who: Full, core: C) -> dict[str, Any]:
    core.journal.delete(who, "weight", rid)
    return {"ok": True}


@router.delete("/water/{rid}")
def delete_water(rid: int, who: Full, core: C) -> dict[str, Any]:
    core.journal.delete(who, "water", rid)
    return {"ok": True}


@router.delete("/favourites/{rid}")
def delete_favourite(rid: int, who: Full, core: C) -> dict[str, Any]:
    core.journal.delete(who, "favourite", rid)
    return {"ok": True}


@router.delete("/suggestions/{rid}")
def delete_suggestion(rid: int, who: Full, core: C) -> dict[str, Any]:
    core.journal.delete(who, "suggestion", rid)
    return {"ok": True}


@router.get("/changes")
def changes(_: Reader, core: C, start: From = None, to: str | None = None, kinds: str | None = None, actor: str | None = None,
            limit: int = 50, cursor: str | None = None) -> dict[str, Any]:
    return core.log.list(start, to, kinds, actor, limit, cursor)


@router.post("/changes/{cid}/undo")
def undo(cid: int, who: Analyser, core: C) -> dict[str, Any]:
    return {"change": core.log.undo(who, cid)}


@router.get("/bundle")
def bundle(request: Request, response: Response, who: Reader, core: C) -> Any:
    """All the phone keeps. Unchanged since the ETag it sends: 304."""
    today, settings = core.clock.today(), core.settings_out()
    text = json.dumps([core.instance_id, core.seq(), today.isoformat(), settings, who.me])
    tag = f'"{hashlib.sha256(text.encode()).hexdigest()[:24]}"'
    if tag in [t.strip().removeprefix("W/") for t in request.headers.get("if-none-match", "").split(",")]:
        return Response(status_code=304, headers={"ETag": tag})
    response.headers["ETag"] = tag
    mine = core.foods.search(kind="mine", limit=200)["foods"]
    have = {f["id"] for f in mine}
    often = [core.foods.out(f) for f in core.foods.most_eaten(50) if f["id"] not in have]
    p = core.profile.out()
    return {"instance_id": core.instance_id, "seq": core.seq(), "now": core.clock.iso(core.clock.now()), "profile": p["profile"],
            "targets": p["targets"], "settings": settings, "days": [core.days.day(today - timedelta(days=n), who) for n in range(14)],
            "favourites": core.journal.favourites(), "foods": mine + often}


@router.get("/stream")
async def stream(request: Request, _: Reader, core: C) -> StreamingResponse:
    auth, token = request.app.state.auth, raw_token(request)

    async def events() -> AsyncIterator[str]:
        q = core.bus.subscribe()
        try:
            seq = await run_in_threadpool(core.seq)
            yield f"data: {json.dumps({'type': 'hello', 'id': None, 'day': None, 'seq': seq})}\n\n"
            while True:
                try:
                    e = await asyncio.wait_for(q.get(), BEAT_S)
                    text = f"data: {json.dumps(e)}\n\n"
                except asyncio.TimeoutError:
                    text = ": still here\n\n"
                if not await run_in_threadpool(auth.valid, token):      # signed out, or the key is deleted
                    return
                yield text
        finally:
            core.bus.unsubscribe(q)

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
