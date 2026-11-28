# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Hermetic tests: core, EONET, GIBS, Trek, Image Library, OSDR, SSCWeb, TechPort,
TechTransfer (recorded fixtures)."""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import parse_qs, urlsplit

import pytest
from pydantic import ValidationError

from nasa_mcp.config import Config
from nasa_mcp.server import NasaServer
from nasa_mcp.tools.sscweb import unwrap
from tests.fixture_router import FixtureRouter
from tests.helpers import EVERY_TOOL_CALL, call_err, call_ok

# ------------------------------------------------------------------------------------ core


async def test_ping_offline_and_upstream(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_ping", {})
    assert out["server"]["name"] == "nasa-mcp" and out["apiKey"]["mode"] == "demo"
    assert len(out["services"]) == 17 and not router.calls
    live = await call_ok(server, "nasa_ping", {"check_upstream": True})
    checks = {c["service"]: c for c in live["upstream"]}
    assert len(checks) == 17 and all(c["ok"] for c in checks.values()), checks


async def test_list_services(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_list_services", {})
    by_id = {s["id"]: s for s in out["services"]}
    assert len(by_id) == 17 and by_id["neows"]["usesApiKey"] and not by_id["donki"]["usesApiKey"]
    assert "nasa_ssd_sentry" in by_id["ssd"]["tools"]
    assert sum(len(s["tools"]) for s in out["services"]) == 38  # + ping, list_services
    one = await call_ok(server, "nasa_list_services", {"service": "tle"})
    assert [s["id"] for s in one["services"]] == ["tle"] and one["services"][0]["caveats"]
    await call_err(server, "nasa_list_services", {"service": "venus"}, "invalid_argument")
    assert not router.calls


async def test_disabled_service(make_server: Callable[..., NasaServer]) -> None:
    cfg = Config.model_validate({"services": {"disabled": ["tle"]}})
    server = make_server(config=cfg)
    assert "nasa_tle_get" not in {t.name for t in server.tool_definitions()}
    err = await call_err(server, "nasa_tle_get", {"satellite_id": 25544}, "feature_unavailable")
    assert err["details"]["reason"] == "service_disabled"


async def test_unknown_argument_lists_valid_ones(server: NasaServer) -> None:
    err = await call_err(server, "nasa_eonet_events", {"categroy": "x"}, "invalid_argument")
    assert "category" in err["details"]["validArguments"]


# ----------------------------------------------------------------------------------- EONET


async def test_eonet(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_eonet_events", EVERY_TOOL_CALL["nasa_eonet_events"])
    assert out["events"] and all("wildfires" in e["categories"] for e in out["events"])
    ev = out["events"][0]
    assert len(ev["geometry"]) <= 1 and ev["geometryCount"] >= 1
    assert len(ev["geometry"][0]["coordinates"]) == 2  # Point [lon, lat]
    cats = await call_ok(server, "nasa_eonet_categories", {})
    assert "volcanoes" in {c["id"] for c in cats["categories"]}


def test_eonet_rejects_unknown_category() -> None:
    from nasa_mcp.tools.eonet import EventsInput

    # an unknown category makes EONET return every event (5 MB), so it is refused locally
    with pytest.raises(ValidationError):
        EventsInput.model_validate({"category": "meteors"})


# ------------------------------------------------------------------------------------ GIBS


async def test_gibs_layers_cached_and_snapshot(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_gibs_list_layers", EVERY_TOOL_CALL["nasa_gibs_list_layers"])
    ids = {lyr["id"] for lyr in out["layers"]}
    assert "MODIS_Terra_CorrectedReflectance_TrueColor" in ids
    lyr = next(x for x in out["layers"] if x["id"].startswith("MODIS_Terra"))
    assert "{TileMatrix}" in lyr["tileTemplate"] and lyr["timeRanges"]
    again = await call_ok(server, "nasa_gibs_list_layers", {"search": "viirs"})
    assert again["source"]["cached"] is True
    assert router.count("WMTSCapabilities.xml") == 1
    snap = await call_ok(
        server, "nasa_gibs_snapshot_url", EVERY_TOOL_CALL["nasa_gibs_snapshot_url"]
    )
    q = parse_qs(urlsplit(snap["wmsUrl"]).query)
    assert q["BBOX"] == ["31.0,-112.0,33.0,-109.0"]  # WMS 1.3.0 EPSG:4326 is lat-first
    assert q["TIME"] == ["2026-11-20"] and snap["height"] == 683
    assert "worldview.earthdata.nasa.gov" in snap["worldviewUrl"]


async def test_gibs_future_date_refused(server: NasaServer) -> None:
    await call_err(server, "nasa_gibs_snapshot_url",
                   {**EVERY_TOOL_CALL["nasa_gibs_snapshot_url"], "date": "2027-01-01"},
                   "invalid_argument")  # fmt: skip


# ------------------------------------------------------------------------------------ Trek


async def test_trek(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_trek_list_layers", EVERY_TOOL_CALL["nasa_trek_list_layers"])
    assert out["layers"] and out["page"]["total"] >= len(out["layers"])
    tile = await call_ok(server, "nasa_trek_tile_url", EVERY_TOOL_CALL["nasa_trek_tile_url"])
    assert tile["endpoint"].startswith("https://trek.nasa.gov/tiles/Moon/EQ/")
    assert "1.0.0//" not in tile["tileTemplate"]
    assert tile["sampleTileUrl"].endswith("/0/0/0.jpg")


# ----------------------------------------------------------------------------- Image Library


async def test_images(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_images_search", EVERY_TOOL_CALL["nasa_images_search"])
    assert out["items"] and out["page"]["total"] > 100 and out["page"]["truncated"]
    assert all(i["mediaType"] == "image" for i in out["items"])
    assert out["items"][0]["previewUrl"].startswith("https://")
    asset = await call_ok(server, "nasa_images_asset",
                          {"nasa_id": "as11-40-5874", "include_metadata": True})  # fmt: skip
    variants = {f["variant"] for f in asset["files"]}
    assert "orig" in variants and all(f["url"].startswith("https://") for f in asset["files"])
    assert asset["metadata"] and all(k.startswith("AVAIL:") for k in asset["metadata"])


async def test_images_needs_a_query(server: NasaServer, router: FixtureRouter) -> None:
    await call_err(server, "nasa_images_search", {"page": 2}, "invalid_argument")
    assert not router.calls


# ------------------------------------------------------------------------------------ OSDR


async def test_osdr(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_osdr_search", EVERY_TOOL_CALL["nasa_osdr_search"])
    assert out["studies"] and out["studies"][0]["accession"]
    study = await call_ok(server, "nasa_osdr_study", EVERY_TOOL_CALL["nasa_osdr_study"])
    assert study["accession"] == "OSD-87" and "retina" in study["title"].lower()
    files = await call_ok(server, "nasa_osdr_files", EVERY_TOOL_CALL["nasa_osdr_files"])
    assert files["fileCount"] >= len(files["files"]) > 0
    assert files["files"][0]["url"].startswith("https://osdr.nasa.gov/")


# ---------------------------------------------------------------------------------- SSCWeb


def test_unwrap_jackson() -> None:
    raw = ["gov.x.Resp", {"L": ["java.util.ArrayList", [["gov.x.D", {"Id": "ace"}]]]}]
    assert unwrap(raw) == {"L": [{"Id": "ace"}]}


async def test_sscweb(server: NasaServer, router: FixtureRouter) -> None:
    obs = await call_ok(server, "nasa_ssc_observatories", EVERY_TOOL_CALL["nasa_ssc_observatories"])
    assert any(o["id"] == "ace" for o in obs["observatories"])
    loc = await call_ok(server, "nasa_ssc_locations", EVERY_TOOL_CALL["nasa_ssc_locations"])
    track = loc["locations"][0]
    assert track["id"] == "iss" and len(track["times"]) <= 10
    geo = track["tracks"][0]
    assert geo["coordinateSystem"] == "GEO" and len(geo["xKm"]) == len(track["times"])
    assert router.calls[-1].headers["accept"] == "application/json"


async def test_sscweb_range_limit(server: NasaServer, router: FixtureRouter) -> None:
    await call_err(server, "nasa_ssc_locations",
                   {"observatories": ["iss"], "start": "2026-11-01T00:00:00Z",
                    "end": "2026-11-05T00:00:00Z"}, "query_too_large")  # fmt: skip
    assert not router.calls


# ------------------------------------------------------------------- TechPort, TechTransfer


async def test_techport(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_techport_projects", EVERY_TOOL_CALL["nasa_techport_projects"])
    assert out["updatedSince"] == "2026-11-20" and out["projects"]
    proj = await call_ok(server, "nasa_techport_project", EVERY_TOOL_CALL["nasa_techport_project"])
    assert proj["title"].startswith("Gradient Alloy") and proj["trl"]["current"] == 3
    assert proj["leadOrganization"] == "Jet Propulsion Laboratory"
    assert "<" not in (proj["description"] or "")


async def test_techtransfer(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(
        server, "nasa_techtransfer_search", EVERY_TOOL_CALL["nasa_techtransfer_search"]
    )
    assert out["category"] == "patent" and len(out["items"]) == 3
    item = out["items"][0]
    assert item["id"] and item["center"] and "<span" not in item["title"]
    assert out["page"]["total"] > 3 and out["page"]["nextOffset"] == 3
    assert router.calls[0].url == "https://technology.nasa.gov/api/query/patent/engine"
