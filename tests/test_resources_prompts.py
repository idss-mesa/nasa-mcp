# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Static guides, JSON references, templates (derived from tools) and prompt validation."""

from __future__ import annotations

import json

import pytest

from nasa_mcp.errors import ToolError
from nasa_mcp.instructions import SERVER_INSTRUCTIONS
from nasa_mcp.prompts import get_prompt, list_prompts
from nasa_mcp.resources import STATIC, list_resource_templates, read_resource
from nasa_mcp.server import NasaServer


async def test_every_static_resource_reads(server: NasaServer) -> None:
    for res in STATIC:
        content = await read_resource(res.uri, server)
        assert content.text.strip(), res.uri
        if res.mime_type == "application/json":
            json.loads(content.text)
    services = json.loads((await read_resource("nasa://reference/services", server)).text)
    assert len(services) == 16 and {s["id"] for s in services} >= {"apod", "donki", "tle"}
    assert [s["id"] for s in services if s["usesApiKey"]] == ["neows", "insight"]
    assert len(list_resource_templates()) == 2


async def test_templates_call_the_tools(server: NasaServer) -> None:
    apod = json.loads((await read_resource("nasa://apod/2024-01-01", server)).text)
    assert apod["pictures"][0]["date"] == "2024-01-01"
    neo = json.loads((await read_resource("nasa://neo/3542519", server)).text)
    assert neo["object"]["id"] == "3542519"
    with pytest.raises(ToolError) as info:
        await read_resource("nasa://nope", server)
    assert info.value.code == "not_found"
    with pytest.raises(ToolError) as info:
        await read_resource("nasa://apod/1990-01-01", server)
    assert info.value.code == "invalid_argument"  # before 1995-06-16; no request made


def test_prompts_validate_and_render() -> None:
    assert [p.name for p in list_prompts()] == [
        "nasa_asteroid_watch",
        "nasa_exoplanet_profile",
        "nasa_space_weather_briefing",
    ]
    watch = get_prompt("nasa_asteroid_watch", {"start_date": "2026-11-27"})
    assert "nasa_neo_feed(start_date='2026-11-27')" in watch.messages[0].content.text  # type: ignore[union-attr]
    planet = get_prompt("nasa_exoplanet_profile", {"planet": "TRAPPIST-1 e"})
    assert "TRAPPIST-1 e" in planet.messages[0].content.text  # type: ignore[union-attr]
    sw = get_prompt("nasa_space_weather_briefing", {})
    assert "last 7 days" in sw.messages[0].content.text  # type: ignore[union-attr]
    sw3 = get_prompt("nasa_space_weather_briefing", {"days": "3"})
    assert "days=3" in sw3.messages[0].content.text  # type: ignore[union-attr]
    for name, bad in (
        ("nasa_asteroid_watch", {"start_date": "2026-13-01"}),
        ("nasa_asteroid_watch", {}),
        ("nasa_space_weather_briefing", {"days": "99"}),
        ("nasa_exoplanet_profile", {"planet": "x'; drop"}),
    ):
        with pytest.raises(ToolError):
            get_prompt(name, bad)
    with pytest.raises(ToolError):
        get_prompt("nasa_nope", {})


def test_instructions() -> None:
    assert len(SERVER_INSTRUCTIONS) <= 1200
    for word in ("nasa_list_services", "apod", "donki", "DEMO_KEY", "citation", "YYYY-MM-DD"):
        assert word in SERVER_INSTRUCTIONS
