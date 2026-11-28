# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Live tests against the real NASA services (opt-in: ``pytest -m network``).

Every tool runs its ``EVERY_TOOL_CALL`` arguments, with live (relative) dates where the recorded
ones would go stale. Tools that spend api.nasa.gov quota are also marked ``apikey``; with only
DEMO_KEY (about 10 requests/hour) a ``rate_limited`` result is reported as a skip.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest

from nasa_mcp.server import NasaServer
from tests.helpers import EVERY_TOOL_CALL, call_ok

pytestmark = pytest.mark.network

KEYED = {"nasa_neo_feed", "nasa_neo_lookup", "nasa_neo_browse", "nasa_insight_weather"}

LIVE_TOOLS = [
    "nasa_apod_get",
    "nasa_donki_events",
    "nasa_donki_notifications",
    "nasa_eonet_categories",
    "nasa_eonet_events",
    "nasa_epic_available_dates",
    "nasa_epic_images",
    "nasa_exoplanet_query",
    "nasa_exoplanet_search",
    "nasa_gibs_list_layers",
    "nasa_gibs_snapshot_url",
    "nasa_images_asset",
    "nasa_images_search",
    "nasa_insight_weather",
    "nasa_list_services",
    "nasa_mars_map",
    "nasa_mars_rover_positions",
    "nasa_mars_weather",
    "nasa_neo_browse",
    "nasa_neo_feed",
    "nasa_neo_lookup",
    "nasa_osdr_files",
    "nasa_osdr_search",
    "nasa_osdr_study",
    "nasa_ping",
    "nasa_ssc_locations",
    "nasa_ssc_observatories",
    "nasa_ssd_close_approaches",
    "nasa_ssd_fireballs",
    "nasa_ssd_nhats",
    "nasa_ssd_sbdb_lookup",
    "nasa_ssd_scout",
    "nasa_ssd_sentry",
    "nasa_techport_project",
    "nasa_techport_projects",
    "nasa_techtransfer_search",
    "nasa_tle_get",
    "nasa_tle_search",
    "nasa_trek_list_layers",
    "nasa_trek_tile_url",
]


def live_args(name: str) -> dict[str, Any]:
    args = dict(EVERY_TOOL_CALL[name])
    today = dt.datetime.now(dt.UTC).date()
    if name == "nasa_neo_feed":
        args = {"start_date": today.isoformat(), "limit": 5}
    elif name == "nasa_ssd_close_approaches":
        args = {"limit": 5}
    elif name == "nasa_techport_projects":
        args = {"updated_since": (today - dt.timedelta(days=7)).isoformat()}
    elif name == "nasa_ping":
        args = {"check_upstream": True}
    return args


@pytest.mark.parametrize(
    "name",
    [pytest.param(n, marks=pytest.mark.apikey) if n in KEYED else n for n in LIVE_TOOLS],
)
async def test_tool_live(live_server: NasaServer, name: str) -> None:
    if name in KEYED and live_server.deps.key_mode != "personal":
        outcome = await live_server.call(name, live_args(name))
        if outcome.is_error and outcome.payload["error"]["code"] == "rate_limited":
            pytest.skip("DEMO_KEY quota exhausted; set NASA_MCP_NASA__API_KEY")
    out = await call_ok(live_server, name, live_args(name))
    if name not in ("nasa_ping", "nasa_list_services", "nasa_gibs_snapshot_url"):
        assert out["source"]["endpoints"], name


def test_every_tool_is_listed() -> None:
    assert sorted(LIVE_TOOLS) == sorted(EVERY_TOOL_CALL)
