# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Hermetic tests: JPL SSD/CNEOS, Exoplanet Archive, TLE (recorded fixtures)."""

from __future__ import annotations

import pytest

from nasa_mcp.errors import ToolError
from nasa_mcp.server import NasaServer
from nasa_mcp.tools.exoplanet import SearchInput, build_search, cap_adql
from nasa_mcp.tools.ssd import columns
from tests.fixture_router import FixtureRouter
from tests.helpers import EVERY_TOOL_CALL, call_err, call_ok

# ------------------------------------------------------------------------------------- SSD


def test_columns_zip() -> None:
    assert columns({"fields": ["a", "b"], "data": [["1", "2"], ["3", "4"]]}) == [
        {"a": "1", "b": "2"},
        {"a": "3", "b": "4"},
    ]


async def test_close_approaches(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(
        server, "nasa_ssd_close_approaches", EVERY_TOOL_CALL["nasa_ssd_close_approaches"]
    )
    assert out["window"] == {"dateMin": "2026-11-27", "dateMax": "2026-12-27"}
    ap = out["approaches"][0]
    assert ap["designation"] and ap["distAu"] <= 0.05
    assert ap["distLd"] == pytest.approx(ap["distAu"] * 389.17, rel=1e-3)
    assert isinstance(ap["vRelKmS"], float)
    assert "fullname=true" in router.calls[0].url


async def test_close_approaches_bad_window(server: NasaServer, router: FixtureRouter) -> None:
    await call_err(server, "nasa_ssd_close_approaches",
                   {"date_min": "2026-12-01", "date_max": "2026-11-01"}, "invalid_argument")  # fmt: skip
    assert not router.calls


async def test_fireballs_signed_coordinates(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_ssd_fireballs", EVERY_TOOL_CALL["nasa_ssd_fireballs"])
    assert out["fireballs"]
    for fb in out["fireballs"]:
        assert fb["dateUtc"] < "2026-11-02"
        if "lat" in fb:
            assert -90 <= fb["lat"] <= 90 and -180 <= fb["lon"] <= 180
        assert fb["radiatedEnergyJ"] > 1e8


async def test_sentry_list_object_and_removed(server: NasaServer) -> None:
    lst = await call_ok(server, "nasa_ssd_sentry", EVERY_TOOL_CALL["nasa_ssd_sentry"])
    assert lst["mode"] == "list" and len(lst["objects"]) == 5 and lst["page"]["total"] >= 5
    bennu = await call_ok(server, "nasa_ssd_sentry", {"designation": "101955"})
    assert bennu["mode"] == "object" and bennu["virtualImpactors"]
    assert bennu["objects"][0]["ipCum"] > 0
    apophis = await call_ok(server, "nasa_ssd_sentry", {"designation": "99942"})
    assert apophis["mode"] == "removed" and apophis["removedOn"].startswith("2021-")


async def test_scout_and_nhats(server: NasaServer) -> None:
    scout = await call_ok(server, "nasa_ssd_scout", EVERY_TOOL_CALL["nasa_ssd_scout"])
    assert scout["mode"] == "list" and len(scout["objects"]) <= 3
    if scout["objects"]:
        assert "objectName" in scout["objects"][0]
    nhats = await call_ok(server, "nasa_ssd_nhats", EVERY_TOOL_CALL["nasa_ssd_nhats"])
    assert nhats["mode"] == "list" and nhats["objects"]
    assert "des" in nhats["objects"][0]


async def test_sbdb_lookup(server: NasaServer) -> None:
    eros = await call_ok(server, "nasa_ssd_sbdb_lookup", EVERY_TOOL_CALL["nasa_ssd_sbdb_lookup"])
    assert eros["fullname"].startswith("433 Eros") and eros["neo"] is True
    names = {e["name"] for e in eros["elements"]}
    assert {"e", "a", "i"} <= names
    assert eros["physical"]
    yr4 = await call_ok(server, "nasa_ssd_sbdb_lookup",
                        {"designation": "2024 YR4", "close_approaches": True})  # fmt: skip
    assert yr4["closeApproaches"] and yr4["spkid"]


async def test_sbdb_ambiguous_and_drift(server: NasaServer, router: FixtureRouter) -> None:
    router.add(
        "GET ssd-api.jpl.nasa.gov/sbdb.api?phys-par=1&sstr=ceres%3F",
        300,
        json_body={"code": "300", "message": "multiple", "list": [{"pdes": "1", "name": "Ceres"}]},
    )
    err = await call_err(server, "nasa_ssd_sbdb_lookup", {"designation": "ceres?"},
                         "invalid_argument")  # fmt: skip
    assert err["details"]["candidates"] == ["1 Ceres"]
    router.add(
        "GET ssd-api.jpl.nasa.gov/fireball.api?limit=1&sort=-date",
        json_body={"signature": {"version": "9.0"}, "fields": [], "data": []},
    )
    err = await call_err(server, "nasa_ssd_fireballs", {"limit": 1}, "upstream_error")
    assert err["details"]["reason"] == "drift"


# ------------------------------------------------------------------------------- Exoplanet


def test_adql_building_and_capping() -> None:
    adql = build_search(SearchInput(planet_name="TRAPPIST-1%", radius_max_earth=1.5))
    assert "pl_name like 'TRAPPIST-1%'" in adql and "pl_rade <= 1.5" in adql
    assert " top " not in adql  # rows are capped with TAP maxrec, not TOP
    assert cap_adql("SELECT TOP 9999 pl_name FROM ps", 500) == "select top 500 pl_name FROM ps"
    assert cap_adql("select top 5 x from ps", 500) == "select top 5 x from ps"
    for bad in ("delete from ps", "select * from ps; drop table ps", "update ps set x=1"):
        with pytest.raises(ToolError):
            cap_adql(bad, 500)
    with pytest.raises(ToolError):
        build_search(SearchInput(hostname="x\u0000y"))


async def test_exoplanet_search_and_query(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_exoplanet_search", EVERY_TOOL_CALL["nasa_exoplanet_search"])
    names = {p["pl_name"] for p in out["planets"]}
    assert len(names) == 7 and "TRAPPIST-1 e" in names
    assert out["units"]["pl_rade"] == "Earth radii"
    assert "maxrec=10" in router.calls[0].url
    q = await call_ok(server, "nasa_exoplanet_query", EVERY_TOOL_CALL["nasa_exoplanet_query"])
    assert any(r["pl_name"] == "51 Peg b" for r in q["rows"]) and q["rowCap"] == 500


async def test_exoplanet_bad_column(server: NasaServer) -> None:
    err = await call_err(server, "nasa_exoplanet_query", {"adql": "select nope from pscomppars"},
                         "invalid_argument")  # fmt: skip
    assert "invalid identifier" in err["message"] and "<" not in err["message"]


# ------------------------------------------------------------------------------------- TLE


async def test_tle_search_and_get(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_tle_search", EVERY_TOOL_CALL["nasa_tle_search"])
    assert out["satellites"] and out["page"]["total"] >= len(out["satellites"])
    assert router.calls[0].url.startswith("https://tle.ivanstanojevic.me/api/tle/?")
    one = await call_ok(server, "nasa_tle_get", EVERY_TOOL_CALL["nasa_tle_get"])
    tle = one["tle"]
    assert tle["satelliteId"] == 25544 and tle["line1"].startswith("1 25544")
    assert tle["line2"].startswith("2 25544")
    assert any("Third-party" in n for n in one["notes"])


async def test_tle_not_found(server: NasaServer) -> None:
    await call_err(server, "nasa_tle_get", {"satellite_id": 999999999}, "not_found")
