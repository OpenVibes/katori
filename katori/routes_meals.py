"""Meals, their foods, their photos."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from .core import Core
from .db import Forbidden, Invalid, TooLarge, Unauthorized
from .deps import analyser, caller, full, reader
from .guard import PHOTO_CAP
from .shapes import AnalyseIn, Answer, FoodAmount, ItemPatch, MealInput, MealPatch, Slot, plain, sentence
from .task import task_for
from .who import Who

router = APIRouter(prefix="/api/v1")
Reader, Analyser, Full = (Annotated[Who, Depends(d)] for d in (reader, analyser, full))
LISTS = ("items",)


def core_of(request: Request) -> Core:
    return request.app.state.core


C = Annotated[Core, Depends(core_of)]


async def _meal_input(request: Request) -> tuple[MealInput, bytes | None]:
    """JSON, or a form with a `photo` file and lists as JSON text."""
    photo = None
    try:
        if request.headers.get("content-type", "").lower().startswith("multipart/"):
            async with request.form(max_files=1, max_fields=20, max_part_size=256 * 1024) as form:
                data: Any = {}
                for k, v in form.items():
                    if isinstance(v, UploadFile):
                        if k != "photo":
                            raise Invalid("Send the file as `photo`.")
                        photo = await v.read(PHOTO_CAP + 1)
                        if len(photo) > PHOTO_CAP:
                            raise TooLarge("This photo is over 15 MB.")
                    elif v != "":
                        data[k] = json.loads(v) if k in LISTS else v
        else:
            data = await request.json()
        return MealInput.model_validate(data), photo
    except ValueError as e:
        if isinstance(e, ValidationError):
            raise _Shape(sentence(e.errors())) from e
        raise _Shape("This request can't be read.") from e


class _Shape(Invalid):
    status = 422


@router.post("/meals", status_code=201, openapi_extra={"requestBody": {"content": {
    "application/json": {"schema": MealInput.model_json_schema(ref_template="#/components/schemas/{model}")},
    "multipart/form-data": {"schema": {"type": "object", "properties": {"photo": {"type": "string", "format": "binary"}}}}}}})
async def create(request: Request, response: Response, who: Full, core: C) -> dict[str, Any]:
    data, photo = await _meal_input(request)
    mid, new = await run_in_threadpool(core.entry.create, who, plain(data), photo)
    response.status_code = 201 if new else 200
    return await run_in_threadpool(core.meals.get, mid, who)


@router.get("/meals")
def meals(who: Reader, core: C, start: Annotated[str | None, Query(alias="from")] = None, to: str | None = None, by: str = "eaten",
          slot: Slot | None = None, status: str | None = None, q: str = "", deleted: bool = False, limit: int = 50,
          cursor: str | None = None) -> dict[str, Any]:
    return core.meals.list(who, start, to, by, slot, status, q, deleted, limit, cursor)


@router.get("/meals/pending")
def pending(who: Reader, core: C) -> dict[str, Any]:
    return {"meals": [pending_out(core, m) for m in core.flow.pending(who)]}


def pending_out(core: Core, m: dict[str, Any]) -> dict[str, Any]:
    return {"id": m["id"], "words": m["words"], "eaten_at": core.clock.iso(m["eaten_at"]), "asked_at": core.clock.iso(m["asked_at"]),
            "step": m["step"], "reason": m["reason"]}


@router.get("/meals/{mid}")
async def meal(mid: int, who: Reader, core: C, wait: Annotated[float, Query(ge=0, le=55)] = 0) -> dict[str, Any]:
    end = time.monotonic() + wait
    while True:
        version = core.bus.version
        got = await run_in_threadpool(core.meals.get, mid, who)
        rest = end - time.monotonic()
        if got["status"] != "analysing" or rest <= 0:
            return got
        await core.bus.wait(version, min(rest, 5))
        await asyncio.sleep(0)


@router.patch("/meals/{mid}")
def patch(mid: int, body: MealPatch, who: Full, core: C) -> dict[str, Any]:
    core.meals.patch(who, mid, **body.model_dump())
    return core.meals.get(mid, who)


@router.delete("/meals/{mid}")
def delete(mid: int, who: Full, core: C, forever: bool = False) -> dict[str, Any]:
    if forever:
        who.need("session")
        core.meals.delete_forever(who, mid)
    else:
        core.meals.delete(who, mid)
    return {"ok": True}


@router.post("/meals/{mid}/restore")
def restore(mid: int, who: Full, core: C) -> dict[str, Any]:
    core.meals.restore(who, mid)
    return core.meals.get(mid, who)


@router.post("/meals/{mid}/analyse")
def analyse(mid: int, who: Full, core: C, body: AnalyseIn | None = None) -> dict[str, Any]:
    if core.flow.row(mid)["barcode"]:
        core.entry.scan_again(who, mid)
    else:
        core.flow.again(who, mid, body.path if body else None)
    return core.meals.get(mid, who)


@router.post("/meals/{mid}/items")
def add_item(mid: int, body: FoodAmount, who: Full, core: C) -> dict[str, Any]:
    core.meals.add_item(who, mid, plain(body))
    return core.meals.get(mid, who)


@router.patch("/meals/{mid}/items/{item}")
def patch_item(mid: int, item: int, body: ItemPatch, who: Full, core: C) -> dict[str, Any]:
    learned = core.meals.patch_item(who, mid, item, **body.model_dump())
    return {"meal": core.meals.get(mid, who), "learned": learned}


@router.delete("/meals/{mid}/items/{item}")
def delete_item(mid: int, item: int, who: Full, core: C) -> dict[str, Any]:
    core.meals.delete_item(who, mid, item)
    return core.meals.get(mid, who)


@router.post("/meals/{mid}/take")
def take(mid: int, request: Request, who: Analyser, core: C) -> dict[str, Any]:
    return task_for(core, who, mid, core.settings.public_url or str(request.base_url).rstrip("/"))


@router.post("/meals/{mid}/answer")
def answer(mid: int, body: Answer, who: Analyser, core: C) -> dict[str, Any]:
    core.flow.answer(who, mid, body.claim, [plain(i) for i in body.items], body.note, body.problem)
    return core.meals.get(mid, who)


@router.get("/photos/{pid}/{size}")
def photo(pid: int, size: str, request: Request, core: C, exp: str = "", sig: str = "") -> Response:
    who = caller(request)
    if sig or exp:
        core.photos.check_link(pid, size, exp, sig)
    elif who is None:
        raise Unauthorized("Sign in first.")
    else:
        request.app.state.people.need(request.state.user, "see")
    if core.mode == "local" and not (who and who.me and request.app.state.people.can(request.state.user, "see")):
        raise Forbidden("Photos stay on this server: only you can see them, signed in.", "local_only")
    return Response(core.photos.read(pid, size), media_type="image/jpeg",
                    headers={"Cache-Control": "private, max-age=31536000, immutable"})
