# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""``call_ok`` / ``call_err`` and the fixture-backed calls used across the test suite.

``RECORDED_CALLS`` is also what ``scripts/record_fixtures.py record`` runs through the real
server to record fixtures, so the recorded request keys are exactly what the server sends.
"""

from __future__ import annotations

import datetime as dt
import json
from typing import Any

import jsonschema

from nasa_mcp.registry import get_tool
from nasa_mcp.server import NasaServer

#: Tests and the recorder run with this "today", so date windows are deterministic.
TODAY = dt.date(2026, 11, 27)


async def call_ok(
    server: NasaServer, name: str, args: dict[str, Any] | None = None
) -> dict[str, Any]:
    outcome = await server.call(name, args or {})
    assert not outcome.is_error, json.dumps(outcome.payload)[:3000]
    schema = NasaServer.output_schema(get_tool(name))
    jsonschema.Draft202012Validator(schema).validate(outcome.payload)
    assert outcome.payload.get("nextSteps"), "nextSteps must not be empty"
    return outcome.payload


async def call_err(
    server: NasaServer, name: str, args: dict[str, Any] | None = None, code: str | None = None
) -> dict[str, Any]:
    outcome = await server.call(name, args or {})
    assert outcome.is_error, json.dumps(outcome.payload)[:2000]
    err = outcome.payload["error"]
    assert set(err) >= {"code", "message", "details"}
    if code is not None:
        assert err["code"] == code, err
    return err


#: Tucson area box used by EONET / GIBS calls.
TUCSON_BBOX = {"west": -112.0, "south": 31.0, "east": -109.0, "north": 33.0}

#: One representative, fixture-backed call per tool (MCP protocol tests call every tool).
EVERY_TOOL_CALL: dict[str, dict[str, Any]] = {
    "nasa_ping": {},
    "nasa_list_services": {},
    "nasa_apod_get": {"date": "2024-01-01"},
    "nasa_neo_feed": {"start_date": "2026-11-27", "end_date": "2026-11-28", "limit": 5},
    "nasa_neo_lookup": {"asteroid_id": "3542519"},
    "nasa_neo_browse": {"size": 3},
    "nasa_donki_events": {"event_type": "FLR", "start_date": "2024-05-09", "end_date": "2024-05-12"},
    "nasa_donki_notifications": {"start_date": "2024-05-10", "end_date": "2024-05-11"},
    "nasa_epic_images": {"date": "2024-06-01", "limit": 3},
    "nasa_epic_available_dates": {"year": 2016},
    "nasa_insight_weather": {},
    "nasa_mars_weather": {"rover": "curiosity", "limit": 3},
    "nasa_mars_rover_positions": {},
    "nasa_mars_map": {},
    "nasa_techtransfer_search": {"query": "engine", "category": "patent", "limit": 3},
    "nasa_trek_list_layers": {"body": "moon", "search": "wac", "limit": 3},
    "nasa_trek_tile_url": {"body": "moon", "uuid": "9a05d86b-ffa4-4d5d-be54-9a8e90b27bce"},
    "nasa_gibs_list_layers": {"search": "true color", "limit": 3},
    "nasa_gibs_snapshot_url": {
        "layer": "MODIS_Terra_CorrectedReflectance_TrueColor",
        "bbox": TUCSON_BBOX,
        "date": "2026-11-20",
    },
    "nasa_eonet_events": {"category": "wildfires", "status": "all", "start_date": "2026-11-01",
                          "end_date": "2026-11-20", "limit": 5},
    "nasa_eonet_categories": {},
    "nasa_images_search": {"q": "apollo 11", "media_type": ["image"], "page_size": 3},
    "nasa_images_asset": {"nasa_id": "as11-40-5874"},
    "nasa_ssd_close_approaches": {"date_min": "2026-11-27", "date_max": "2026-12-27", "limit": 5},
    "nasa_ssd_fireballs": {"date_min": "2026-01-01", "date_max": "2026-11-01", "limit": 5},
    "nasa_ssd_sentry": {"limit": 5},
    "nasa_ssd_scout": {"limit": 3},
    "nasa_ssd_nhats": {"max_dv_km_s": 6, "max_duration_days": 360, "limit": 3},
    "nasa_ssd_sbdb_lookup": {"designation": "433"},
    "nasa_exoplanet_search": {"hostname": "TRAPPIST-1", "limit": 10},
    "nasa_exoplanet_query": {
        "adql": "select top 5 pl_name, disc_year from pscomppars where disc_year = 1995"
    },
    "nasa_osdr_search": {"term": "mouse liver", "limit": 3},
    "nasa_osdr_study": {"accession": "OSD-87"},
    "nasa_osdr_files": {"accession": "OSD-87", "limit": 5},
    "nasa_ssc_observatories": {"search": "ace"},
    "nasa_ssc_locations": {
        "observatories": ["iss"],
        "start": "2026-11-01T00:00:00Z",
        "end": "2026-11-01T01:00:00Z",
        "max_points": 10,
    },
    "nasa_techport_projects": {"updated_since": "2026-11-20"},
    "nasa_techport_project": {"project_id": 10567},
    "nasa_tle_search": {"search": "ISS", "page_size": 3},
    "nasa_tle_get": {"satellite_id": 25544},
}  # fmt: skip

#: Every call whose upstream requests are recorded as fixtures.
RECORDED_CALLS: list[tuple[str, dict[str, Any]]] = [
    ("nasa_ping", {"check_upstream": True}),
    *((name, args) for name, args in EVERY_TOOL_CALL.items() if name not in ("nasa_ping",)),
    ("nasa_images_asset", {"nasa_id": "as11-40-5874", "include_metadata": True}),
    ("nasa_ssd_sentry", {"designation": "99942"}),
    ("nasa_ssd_sentry", {"designation": "101955"}),
    ("nasa_ssd_sbdb_lookup", {"designation": "2024 YR4", "close_approaches": True}),
    ("nasa_ssd_sbdb_lookup", {"designation": "apollo"}),
    ("nasa_donki_events", {"event_type": "CME", "start_date": "2024-05-09", "end_date": "2024-05-12"}),
    ("nasa_donki_events", {"event_type": "GST", "start_date": "2024-05-09", "end_date": "2024-05-12"}),
    ("nasa_donki_events", {"event_type": "SEP", "start_date": "2026-11-26", "end_date": "2026-11-27"}),
    ("nasa_exoplanet_query", {"adql": "select nope from pscomppars"}),
    ("nasa_tle_get", {"satellite_id": 999999999}),
    ("nasa_mars_weather", {"rover": "perseverance"}),
    ("nasa_mars_map", {"imagery": "hirise"}),
    ("nasa_mars_map", {"imagery": "ctx", "rovers": ["perseverance"]}),
]  # fmt: skip
