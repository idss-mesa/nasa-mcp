# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Hermetic tests: Mars rover weather, positions, imagery and the GeoLibre map."""

from __future__ import annotations

from typing import Any

from nasa_mcp.server import NasaServer
from nasa_mcp.tools.mars import _covers, _thin
from tests.fixture_router import FixtureRouter
from tests.helpers import EVERY_TOOL_CALL, call_err, call_ok

WEATHER = "GET mars.nasa.gov/rss/api/?category=msl&feed=weather&feedtype=json&ver=1.0"
MSL_POS = "GET mars.nasa.gov/mmgis-maps/MSL/Layers/json/MSL_waypoints_current.json"


# ------------------------------------------------------------------------------- weather


async def test_curiosity_weather_newest_first_with_units(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_mars_weather", EVERY_TOOL_CALL["nasa_mars_weather"])
    assert out["rover"] == "curiosity" and out["instrument"] == "REMS"
    sols = out["sols"]
    assert len(sols) == 3 and [s["sol"] for s in sols] == sorted(
        (s["sol"] for s in sols), reverse=True
    )
    first = sols[0]
    assert first["sol"] == out["latestSol"] and first["earthDate"] == out["latestEarthDate"]
    assert isinstance(first["minAirTempC"], float) and isinstance(first["pressurePa"], float)
    assert out["daysSinceLatest"] > 30
    assert any("not current" in n for n in out["notes"])
    assert any("outreach purposes only" in n for n in out["notes"])
    assert out["page"]["truncated"] is True and out["page"]["nextOffset"] == 3


async def test_perseverance_weather_is_reordered_and_marked_stale(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_mars_weather", {"rover": "perseverance"})
    assert out["instrument"] == "MEDA" and out["site"] == "Jezero crater"
    assert out["latestEarthDate"] == "2024-04-27"
    assert out["sols"][0]["sol"] > out["sols"][-1]["sol"]
    assert all(
        s.get("minAirTempC") is not None or s.get("pressurePa") is not None for s in out["sols"]
    )


async def test_dashes_become_null_and_empty_sols_are_skipped(
    server: NasaServer, router: FixtureRouter
) -> None:
    rows: list[dict[str, Any]] = [
        {"sol": "12", "terrestrial_date": "2026-01-02", "min_temp": "--", "max_temp": "--",
         "pressure": "--", "atmo_opacity": "--"},
        {"sol": "11", "terrestrial_date": "2026-01-01", "min_temp": "-70", "max_temp": "-10",
         "pressure": "750", "atmo_opacity": "Sunny"},
    ]  # fmt: skip
    router.add(WEATHER, json_body={"soles": rows}, times=2)
    kept = await call_ok(server, "nasa_mars_weather", {})
    assert [s["sol"] for s in kept["sols"]] == [11] and kept["latestSol"] == 12
    assert kept["sols"][0]["atmoOpacity"] == "Sunny"
    raw = await call_ok(server, "nasa_mars_weather", {"skip_empty": False})
    assert "minAirTempC" not in raw["sols"][0] and "atmoOpacity" not in raw["sols"][0]


async def test_weather_limit_is_validated_locally(
    server: NasaServer, router: FixtureRouter
) -> None:
    await call_err(server, "nasa_mars_weather", {"limit": 0}, "invalid_argument")
    await call_err(server, "nasa_mars_weather", {"rover": "opportunity"}, "invalid_argument")
    assert not router.calls


# ----------------------------------------------------------------------------- positions


async def test_positions_for_both_rovers(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_mars_rover_positions", {})
    by = {r["rover"]: r for r in out["rovers"]}
    assert set(by) == {"curiosity", "perseverance"}
    cur = by["curiosity"]
    assert -6 < cur["latDeg"] < -4 and 137 < cur["lonDeg"] < 138
    assert cur["sol"] > 4000 and cur["totalDistanceKm"] > 30
    feats = out["geojson"]["features"]
    assert feats[0]["geometry"]["coordinates"] == [cur["lonDeg"], cur["latDeg"]]


async def test_empty_waypoint_feed_is_an_upstream_error(
    server: NasaServer, router: FixtureRouter
) -> None:
    router.add(MSL_POS, json_body={"type": "FeatureCollection", "features": []})
    await call_err(server, "nasa_mars_rover_positions", {"rovers": ["curiosity"]}, "upstream_error")


# ------------------------------------------------------------------------------------ map


def _layers(project: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {lyr["name"]: lyr for lyr in project["layers"]}


async def test_map_is_a_mars_geolibre_project(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_mars_map", EVERY_TOOL_CALL["nasa_mars_map"])
    p = out["project"]
    assert p["basemapStyleUrl"] == "geolibre://basemap/mars-basemap-v0-2"
    assert p["preferences"]["map"]["ellipsoidId"] == "mars"
    layers = _layers(p)
    rovers = layers["Rovers (latest weather)"]
    assert rovers["type"] == "geojson" and rovers["popup"]["titleField"] == "name"
    props = {f["properties"]["name"]: f["properties"] for f in rovers["geojson"]["features"]}
    cur = props["Curiosity (MSL)"]
    assert cur["instrument"] == "REMS" and cur["weather_date"] and cur["position_sol"]
    assert cur["weather_sol"] < cur["position_sol"]
    line = layers["Curiosity traverse"]["geojson"]["features"][0]["geometry"]
    assert line["type"] == "LineString" and 2 <= len(line["coordinates"]) <= 400
    assert out["imagery"] == [] and out["suggestedFilename"].endswith(".geolibre.json")
    assert any("days older than today" in n for n in out["notes"])
    assert router.count("stac.astrogeology") == 0
    again = await call_ok(server, "nasa_mars_map", {})
    assert [lyr["id"] for lyr in again["project"]["layers"]] == [lyr["id"] for lyr in p["layers"]]


async def test_map_with_hirise_puts_imagery_under_the_rovers(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_mars_map", {"imagery": "hirise"})
    p = out["project"]
    cogs = [lyr for lyr in p["layers"] if lyr["type"] == "cog"]
    assert cogs and cogs == p["layers"][: len(cogs)]
    assert all(c["source"]["url"].endswith(".tif") for c in cogs)
    pick = out["imagery"][0]
    assert pick["kind"] == "hirise" and pick["gsdM"] < 1
    assert p["mapView"]["zoom"] == 15 and p["mapView"]["center"][0] > 137
    assert any("not photogrammetrically controlled" in n for n in out["notes"])


async def test_map_with_ctx_for_perseverance(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_mars_map", {"imagery": "ctx", "rovers": ["perseverance"]})
    assert out["imagery"][0]["collection"] == "mro_ctx_controlled_usgs_dtms"
    assert "Curiosity traverse" not in _layers(out["project"])
    assert out["project"]["mapView"]["zoom"] == 12


async def test_map_title_rejects_markup(server: NasaServer, router: FixtureRouter) -> None:
    await call_err(server, "nasa_mars_map", {"title": "<script>"}, "invalid_argument")
    assert not router.calls


# -------------------------------------------------------------------------------- helpers


def test_footprint_contains_point() -> None:
    square = {"type": "Polygon", "coordinates": [[[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]]]}
    assert _covers(square, 1, 1) and not _covers(square, 3, 1)
    multi = {"type": "MultiPolygon", "coordinates": [square["coordinates"]]}
    assert _covers(multi, 1, 1)
    assert not _covers({"type": "Point", "coordinates": [1, 1]}, 1, 1)
    assert not _covers({"type": "Polygon", "coordinates": [[["x", 0]]]}, 1, 1)


def test_thin_keeps_both_ends() -> None:
    coords = [[float(i), 0.0] for i in range(1000)]
    out = _thin(coords, 400)
    assert len(out) == 400 and out[0] == coords[0] and out[-1] == coords[-1]
    assert _thin(coords[:5], 400) == coords[:5]
