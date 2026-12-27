"""Contract repairs for katori: MCP changes limit, timewords, shape, instructions."""

from __future__ import annotations

import asyncio
import json

import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from katori.db import Invalid


def run_mcp(live, key: str, work):
    async def go():
        async with streamablehttp_client(f"{live.url}/mcp", headers={"Authorization": f"Bearer {key}"}) as (r, w, _):
            async with ClientSession(r, w) as session:
                init = await session.initialize()

                async def call(name: str, **args):
                    got = await session.call_tool(name, args)
                    text = got.content[0].text
                    return (True, text) if got.isError else (False, json.loads(text))

                return await work(session, init, call)
    return asyncio.run(go())


def test_clock_supports_family_timewords_and_keeps_katori_ranges(s):
    a, b = s.core.clock.span("last 24 hours", None)
    assert a == s.now() - 86400 and b > s.now()
    lw_a, lw_b = s.core.clock.span("last week", None)
    assert (s.core.clock.day_of(lw_a), s.core.clock.day_of(lw_b - 1)) == ("2026-12-14", "2026-12-20")
    lm_a, lm_b = s.core.clock.span("last month", None)
    assert (s.core.clock.day_of(lm_a), s.core.clock.day_of(lm_b - 1)) == ("2026-11-01", "2026-11-30")
    with pytest.raises(Invalid) as exc:
        s.core.clock.span("someday maybe", None)
    assert "last 7 days" in str(exc.value) and "isn't a date" in str(exc.value)


def test_mcp_changes_limit_shape_and_instructions(live):
    srv = live()

    async def work(session, init, call):
        assert "To see what happened, call `changes` with a time range such as `yesterday` or `last 7 days`." in init.instructions
        tools = {t.name: t for t in (await session.list_tools()).tools}
        assert {"from", "to", "kinds", "actor", "limit", "cursor"} <= set(tools["changes"].inputSchema["properties"])

        # Empty changes still keeps both `changes` and `next_cursor: None`
        err, empty = await call("changes", **{"from": "last 7 days", "limit": 3})
        assert not err and empty == {"changes": [], "next_cursor": None}

        for n in range(4):
            err, _ = await call("log_meal", words=f"{n + 1} banana")
            assert not err

        err, p1 = await call("changes", **{"from": "last 7 days", "limit": 2})
        assert not err and len(p1["changes"]) == 2 and p1["next_cursor"] is not None
        assert set(p1["changes"][0]) >= {"id", "at", "kind", "object", "title", "actor", "summary"}

        err, p2 = await call("changes", **{"from": "last 7 days", "limit": 2, "cursor": p1["next_cursor"]})
        assert not err and len(p2["changes"]) == 2 and p2["next_cursor"] is None

        err, by_list = await call("changes", **{"from": "last 24 hours", "kinds": ["meal.created"], "limit": 10})
        assert not err and len(by_list["changes"]) == 4

        err, bad = await call("changes", **{"from": "someday maybe"})
        assert err and "last 7 days" in bad

    run_mcp(srv, srv.key("full"), work)
