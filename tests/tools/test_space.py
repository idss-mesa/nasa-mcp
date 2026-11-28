# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Hermetic tests: APOD, NeoWs, DONKI, EPIC, InSight (recorded fixtures)."""

from __future__ import annotations

from collections.abc import Callable

from nasa_mcp.server import NasaServer
from tests.fixture_router import FixtureRouter
from tests.helpers import EVERY_TOOL_CALL, call_err, call_ok

# ------------------------------------------------------------------------------------ APOD


async def test_apod_one_day(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_apod_get", EVERY_TOOL_CALL["nasa_apod_get"])
    pic = out["pictures"][0]
    assert pic["date"] == "2024-01-01" and pic["title"]
    assert pic["imageUrl"].startswith("https://") and pic["pageUrl"].startswith("https://")
    assert not pic["explanation"].startswith("Explanation:")
    assert router.count("apod-basic/240101") == 1
    assert out["source"]["citation"].startswith("Astronomy Picture of the Day")


async def test_apod_date_bounds_need_no_request(server: NasaServer, router: FixtureRouter) -> None:
    err = await call_err(server, "nasa_apod_get", {"date": "1995-01-01"}, "invalid_argument")
    assert "1995-06-16" in err["message"]
    assert not router.calls


async def test_apod_not_found(server: NasaServer, router: FixtureRouter) -> None:
    router.add(
        "GET science.nasa.gov/wp-json/wp/v2/apod-basic/950617",
        404,
        json_body={"code": "apod_basic_not_found", "message": "APOD not found."},
    )
    await call_err(server, "nasa_apod_get", {"date": "1995-06-17"}, "not_found")


async def test_apod_range_uses_yymmdd(server: NasaServer, router: FixtureRouter) -> None:
    router.add(
        "GET science.nasa.gov/wp-json/wp/v2/apod-basic?date_from=261120&date_to=261122&page=1&per_page=25",
        json_body=[{"date": "2026-11-22", "title": "T", "media_type": "video",
                    "permalink": "https://science.nasa.gov/x", "hdurl": "https://a/still.png",
                    "basic_html": '<video><source src="https://a/v.mp4"></video>',
                    "explanation": "<strong>Explanation:</strong> Hi."}],
    )  # fmt: skip
    out = await call_ok(
        server, "nasa_apod_get", {"start_date": "2026-11-20", "end_date": "2026-11-22"}
    )
    pic = out["pictures"][0]
    assert pic["videoUrl"] == "https://a/v.mp4" and pic["explanation"] == "Hi."
    assert out["page"]["truncated"] is False


# ----------------------------------------------------------------------------------- NeoWs


async def test_neo_feed(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_neo_feed", EVERY_TOOL_CALL["nasa_neo_feed"])
    assert out["window"] == {"startDate": "2026-11-27", "endDate": "2026-11-28"}
    assert out["elementCount"] >= len(out["objects"]) > 0
    obj = out["objects"][0]
    assert obj["id"].isdigit() and isinstance(obj["potentiallyHazardous"], bool)
    ap = obj["approaches"][0]
    assert ap["orbitingBody"] == "Earth" and ap["missDistanceKm"] > 0
    assert "DEMO_KEY" in " ".join(out["notes"])  # no personal key in tests
    assert "api_key=DEMO_KEY" in router.calls[0].url


async def test_neo_feed_window_limit(server: NasaServer, router: FixtureRouter) -> None:
    await call_err(
        server, "nasa_neo_feed", {"start_date": "2026-11-01", "end_date": "2026-11-09"},
        "query_too_large",
    )  # fmt: skip
    await call_err(
        server, "nasa_neo_feed", {"start_date": "2026-11-09", "end_date": "2026-11-01"},
        "invalid_argument",
    )  # fmt: skip
    assert not router.calls


async def test_neo_lookup_and_browse(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_neo_lookup", EVERY_TOOL_CALL["nasa_neo_lookup"])
    assert out["object"]["id"] == "3542519" and out["approachCountTotal"] >= 1
    assert "orbit_class" in out["orbit"] or out["orbit"]
    browse = await call_ok(server, "nasa_neo_browse", EVERY_TOOL_CALL["nasa_neo_browse"])
    assert browse["page"]["total"] > 10_000 and browse["objects"]


async def test_personal_key_is_sent_and_never_shown(
    make_server: Callable[..., NasaServer], router: FixtureRouter
) -> None:
    from tests.fixture_router import TEST_TOKEN

    server = make_server(token=TEST_TOKEN)
    out = await call_ok(server, "nasa_neo_lookup", {"asteroid_id": "3542519"})
    assert f"api_key={TEST_TOKEN}" in router.calls[-1].url
    assert TEST_TOKEN not in str(out)
    assert "DEMO_KEY" not in " ".join(out["notes"])


async def test_quota_exhausted_is_rate_limited(server: NasaServer, router: FixtureRouter) -> None:
    router.add(
        "GET api.nasa.gov/neo/rest/v1/neo/2000433",
        429,
        json_body={"error": {"code": "OVER_RATE_LIMIT", "message": "You have exceeded"}},
        headers={"retry-after": "79518"},
    )
    err = await call_err(server, "nasa_neo_lookup", {"asteroid_id": "2000433"}, "rate_limited")
    assert err["details"]["retryAfterS"] == 79518


# ----------------------------------------------------------------------------------- DONKI


async def test_donki_flares(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_donki_events", EVERY_TOOL_CALL["nasa_donki_events"])
    assert out["eventType"] == "FLR" and out["events"]
    ev = out["events"][0]
    assert ev["id"].endswith("FLR-001") or "FLR" in ev["id"]
    assert "classType" in ev["details"] and ev["link"].startswith("https://")
    times = [e["time"] for e in out["events"]]
    assert times == sorted(times, reverse=True)
    assert router.calls[0].url.startswith("https://ccmc.gsfc.nasa.gov/DONKI-API/get/FLR?")
    assert "api_key" not in router.calls[0].url


async def test_donki_cme_and_storm_details(server: NasaServer) -> None:
    cme = await call_ok(server, "nasa_donki_events",
                        {"event_type": "CME", "start_date": "2024-05-09", "end_date": "2024-05-12"})  # fmt: skip
    with_analysis = [e for e in cme["events"] if e.get("cmeAnalysis")]
    assert with_analysis and "speed" in with_analysis[0]["cmeAnalysis"]
    gst = await call_ok(server, "nasa_donki_events",
                        {"event_type": "GST", "start_date": "2024-05-09", "end_date": "2024-05-12"})  # fmt: skip
    assert gst["events"] and gst["events"][0]["kpIndex"]
    assert max(e["details"]["maxKp"] for e in gst["events"]) >= 8  # the May 2024 superstorm


async def test_donki_empty_window(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_donki_events",
                        {"event_type": "SEP", "start_date": "2026-11-26", "end_date": "2026-11-27"})  # fmt: skip
    if not out["events"]:
        assert "No events" in " ".join(out["notes"])


async def test_donki_notifications(server: NasaServer) -> None:
    out = await call_ok(
        server, "nasa_donki_notifications", EVERY_TOOL_CALL["nasa_donki_notifications"]
    )
    assert out["notifications"]
    n = out["notifications"][0]
    assert n["messageId"] and n["url"].startswith("https://") and "body" not in n


async def test_donki_window_cap(server: NasaServer, router: FixtureRouter) -> None:
    await call_err(server, "nasa_donki_notifications",
                   {"start_date": "2026-01-01", "end_date": "2026-03-01"}, "query_too_large")  # fmt: skip
    assert not router.calls


# ------------------------------------------------------------------------------------ EPIC


async def test_epic_images(server: NasaServer, router: FixtureRouter) -> None:
    out = await call_ok(server, "nasa_epic_images", EVERY_TOOL_CALL["nasa_epic_images"])
    img = out["images"][0]
    assert img["date"].startswith("2024-06-01")
    assert img["urls"]["jpg"].startswith(
        "https://epic.gsfc.nasa.gov/archive/natural/2024/06/01/jpg/"
    )
    assert img["dscovrDistanceKm"] > 1_000_000  # L1 is ~1.5 million km away
    assert len(out["images"]) <= 3
    assert "api_key" not in router.calls[0].url


async def test_epic_available_dates(server: NasaServer) -> None:
    out = await call_ok(
        server, "nasa_epic_available_dates", EVERY_TOOL_CALL["nasa_epic_available_dates"]
    )
    assert out["first"].startswith("2016-") and out["count"] == len(out["dates"])


# --------------------------------------------------------------------------------- InSight


async def test_insight_is_marked_frozen(server: NasaServer) -> None:
    out = await call_ok(server, "nasa_insight_weather", {})
    assert out["frozen"] is True and out["sols"]
    sol = out["sols"][0]
    assert sol["sol"] >= 675 and sol["firstUtc"].startswith("2020-")
    assert any("Frozen archive" in n for n in out["notes"])
