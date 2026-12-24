"""Every tool through a real MCP client."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from .conftest import jpeg

ALL = {"pending_meals", "get_meal", "take_meal", "set_meal_items", "lookup_food", "day", "range_summary", "list_meals", "suggest", "log_meal",
       "log_weight", "profile", "set_profile", "changes", "undo"}
FULL_ONLY = {"log_meal", "log_weight", "set_profile"}
WRITES = {"take_meal", "set_meal_items", "suggest", "undo"} | FULL_ONLY


def run(live, key, work):
    async def go():
        async with streamablehttp_client(f"{live.url}/mcp", headers={"Authorization": f"Bearer {key}"}) as (r, w, _):
            async with ClientSession(r, w) as session:
                start = await session.initialize()

                async def call(tool, /, fails=False, **args):
                    got = await session.call_tool(tool, args)
                    assert bool(got.isError) == fails, got.content
                    call.content = got.content
                    return got.content[0].text if fails else json.loads(got.content[0].text)

                return await work(session, call, start)
    return asyncio.run(go())


def photo(live, words=""):
    return httpx.post(f"{live.url}/api/v1/meals", headers=live.session, data={"words": words} if words else {}, files={"photo": jpeg()}).json()["id"]


def test_each_key_sees_its_own_tools(live):
    s = live()

    async def names(session, call, start):
        tools = (await session.list_tools()).tools
        assert "never" in start.instructions.lower() and "{rights}" not in start.instructions
        for t in tools:
            assert t.annotations.readOnlyHint == (t.name not in WRITES) and bool(t.annotations.destructiveHint) == (t.name == "undo")
        by = {t.name: t.inputSchema for t in tools}
        for name in ("range_summary", "list_meals", "changes"):
            assert {"from", "to"} <= set(by[name]["properties"])
        return set(by)

    assert run(s, s.key("full"), names) == ALL
    assert run(s, s.key("analyse"), names) == ALL - FULL_ONLY
    assert run(s, s.key("read"), names) == ALL - WRITES
    assert httpx.post(f"{s.url}/mcp", headers=s.session, json={}).status_code == 401


def test_a_meal_from_photo_to_foods(live):
    s = live()
    mid = photo(s, "2 roti, dal")

    async def work(session, call, _):
        assert [m["id"] for m in (await call("pending_meals"))["meals"]] == [mid]
        assert (await call("get_meal", id=mid))["how"] == "To analyse it, call take_meal."
        task = await call("take_meal", id=mid)
        image = call.content[1]
        assert image.type == "image" and image.mimeType == "image/jpeg" and httpx.get(task["photo_url"]).status_code == 200
        assert task["photo_url"].startswith(s.url)
        assert "(code: taken)" in await call("take_meal", fails=True, id=mid)
        bad = {"id": mid, "claim": task["claim"], "items": [{"name": "roti", "count": 2, "unit": "piece", "confidence": "high", "kcal": 200}]}
        assert "Nutrient numbers aren't accepted" in await call("set_meal_items", fails=True, **bad)
        got = await call("set_meal_items", id=mid, claim=task["claim"], note="Dim light", items=[
            {"name": "roti", "count": 2, "unit": "piece", "confidence": "high"}, {"name": "dal fry", "grams": 150, "confidence": "low"}])
        assert got["meal"]["totals"]["kcal"] is None or got["meal"]["totals"]["kcal"] == 270
        assert got["unmatched"][0]["name"] == "dal fry" and got["unmatched"][0]["close"][0]["id"] == "dish:dal-tadka"
        assert got["meal"]["items"][1]["nutrients"]["kcal"] is None and got["meal"]["items"][1]["food"] is None
        assert "(code: done)" in await call("take_meal", fails=True, id=mid)
        undone = await call("undo", change_id=got["change_id"])
        assert undone["object"] == f"meal:{mid}"

    run(s, s.key("analyse"), work)


def test_every_other_tool(live):
    s = live()

    async def work(session, call, _):
        p = await call("set_profile", sex="male", birth_year=1996, height_cm=175, weight_kg=70, activity="moderate", diet="egg")
        assert {t["nutrient"]: t["value"] for t in p["targets"]}["protein_g"] == 84
        m = await call("log_meal", items=[{"name": "roti", "count": 2, "unit": "piece"}])
        assert m["status"] == "estimate" and m["totals"]["kcal"] == 270 and m["totals"]["vitd_ug"] is None
        assert (await call("log_meal", words="1 banana"))["title"] == "Banana"
        assert (await call("log_weight", kg=71.5))["kg"] == 71.5
        assert (await call("lookup_food", query="dal"))["foods"][0]["id"] == "dish:dal-tadka"
        assert (await call("lookup_food", query="tadka something"))["foods"]
        day = await call("day")
        assert day["totals"]["kcal"] == 359 and len(day["meals"]) == 2 and day["left"]["protein_g"] == 75.7
        assert (await call("range_summary", **{"from": "today", "to": "today"}))["days_counted"] == 1
        assert len((await call("list_meals", **{"from": "today"}, query="roti"))["meals"]) == 1
        assert (await call("list_meals", **{"from": "yesterday"}))== {}
        assert (await call("suggest", text="Something green", foods=[{"food": "usda:1", "grams": 100}]))["foods"][0]["kcal"] == 300
        assert "Leave the numbers out" in await call("suggest", fails=True, text="You need 30 g protein")
        assert (await call("profile"))["weights"][0]["kg"] == 71.5
        changes = (await call("changes", **{"from": "today"}, kinds="weight"))["changes"]
        assert changes[0]["actor"] == {"type": "agent", "name": "Claude", "via": "mcp"}
        await call("undo", change_id=changes[0]["id"])
        assert "Unknown field" in await call("day", fails=True, when="today")
        assert "isn't a date" in await call("list_meals", fails=True, **{"from": "someday"})

    run(s, s.key("full"), work)


def test_local_mode_over_mcp(live):
    s = live(ollama_url="http://127.0.0.1:9")
    mid = photo(s)
    httpx.patch(f"{s.url}/api/v1/settings", headers=s.session, json={"analysis": "local"})

    async def work(session, call, _):
        assert "(code: local_only)" in await call("take_meal", fails=True, id=mid)
        assert (await call("pending_meals")) == {"meals": []} or (await call("pending_meals")) == {}
        assert "links" not in (await call("get_meal", id=mid))["photo"]

    run(s, s.key("full"), work)


@pytest.mark.parametrize("agents", [6])
def test_many_agents_one_meal(live, agents):
    s = live()
    mid = photo(s)
    keys = [s.key("analyse") for _ in range(agents)]

    async def one(key):
        async with streamablehttp_client(f"{s.url}/mcp", headers={"Authorization": f"Bearer {key}"}) as (r, w, _):
            async with ClientSession(r, w) as session:
                await session.initialize()
                return (await session.call_tool("take_meal", {"id": mid})).isError

    async def go():
        return await asyncio.gather(*(one(k) for k in keys))

    assert sorted(map(bool, asyncio.run(go()))) == [False] + [True] * (agents - 1)
