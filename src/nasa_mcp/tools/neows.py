# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Asteroids NeoWs (api.nasa.gov/neo/rest/v1; RESEARCH.md §2)."""

from __future__ import annotations

import datetime as dt
from typing import Any, ClassVar, Literal

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError, UpstreamError
from nasa_mcp.models.common import DateStr, NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, parse_date, source, to_float

SVC = "neows"
BASE = "https://api.nasa.gov/neo/rest/v1"


class Approach(NasaOutput):
    date: str = Field(description="Close-approach time, 'YYYY-Mon-DD hh:mm' (TDB) or date.")
    orbiting_body: str
    miss_distance_km: float | None = None
    miss_distance_lunar: float | None = None
    miss_distance_au: float | None = None
    relative_velocity_km_s: float | None = None


class Neo(NasaOutput):
    id: str = Field(description="JPL SPK-ID (use with nasa_neo_lookup / nasa_ssd_sbdb_lookup).")
    name: str
    absolute_magnitude_h: float | None = None
    diameter_min_m: float | None = Field(None, description="Estimated diameter, low (m).")
    diameter_max_m: float | None = Field(None, description="Estimated diameter, high (m).")
    potentially_hazardous: bool
    sentry_object: bool = False
    jpl_url: str | None = None
    approaches: list[Approach] = Field(default_factory=list)


def approach(c: dict[str, Any]) -> Approach:
    miss = c.get("miss_distance") or {}
    vel = c.get("relative_velocity") or {}
    return Approach(
        date=str(c.get("close_approach_date_full") or c.get("close_approach_date") or ""),
        orbiting_body=str(c.get("orbiting_body", "")),
        miss_distance_km=to_float(miss.get("kilometers")),
        miss_distance_lunar=to_float(miss.get("lunar")),
        miss_distance_au=to_float(miss.get("astronomical")),
        relative_velocity_km_s=to_float(vel.get("kilometers_per_second")),
    )


def neo(o: dict[str, Any], approaches: list[Approach]) -> Neo:
    diam = (o.get("estimated_diameter") or {}).get("meters") or {}
    return Neo(
        id=str(o.get("id", "")),
        name=str(o.get("name", "")),
        absolute_magnitude_h=to_float(o.get("absolute_magnitude_h")),
        diameter_min_m=to_float(diam.get("estimated_diameter_min")),
        diameter_max_m=to_float(diam.get("estimated_diameter_max")),
        potentially_hazardous=bool(o.get("is_potentially_hazardous_asteroid")),
        sentry_object=bool(o.get("is_sentry_object")),
        jpl_url=o.get("nasa_jpl_url"),
        approaches=approaches,
    )


class FeedInput(NasaInput):
    start_date: DateStr | None = Field(None, description="First day (default today).")
    end_date: DateStr | None = Field(
        None, description="Last day (default start_date + 6; at most 7 days in all)."
    )
    hazardous_only: bool = Field(False, description="Only potentially hazardous asteroids.")
    sort: Literal["date", "miss_distance", "size"] = Field("date", description="Sort order.")
    limit: int = Field(50, ge=1, le=300, description="Most objects to return.")


class FeedOutput(ToolResultBase):
    window: dict[str, str]
    element_count: int = Field(description="Objects NeoWs reports in the window.")
    objects: list[Neo]
    page: Page
    budget_list: ClassVar[str | None] = "objects"


@register_tool(
    "nasa_neo_feed",
    title="Near-Earth objects passing Earth (NeoWs feed)",
    description=(
        "Near-Earth asteroids making close approaches to Earth in a window of up to 7 days "
        "(default: today + 6 days), from NASA NeoWs: name, SPK-ID, size range, hazard and "
        "Sentry flags, approach time, miss distance (km, lunar, au) and relative velocity. "
        "Sort by date, miss distance or size. Next: call nasa_neo_lookup(asteroid_id=...)."
    ),
    input_model=FeedInput,
    output_model=FeedOutput,
    surface=SVC,
    endpoints=[f"{BASE}/feed"],
    uses_api_key=True,
)
async def nasa_neo_feed(args: FeedInput, ctx: ToolContext) -> FeedOutput:
    e = parse_date(args.end_date, "end_date")
    start = parse_date(args.start_date, "start_date") or (
        e - dt.timedelta(days=6) if e else ctx.deps.today()
    )
    end = e or start + dt.timedelta(days=6)
    if end < start:
        raise ToolError("invalid_argument", "end_date must not be before start_date.")
    if (end - start).days > 6:
        raise ToolError(
            "query_too_large",
            "NeoWs feed windows are at most 7 days.",
            details={"maxDays": 7},
            hint="Split the period into 7-day windows.",
        )
    params = {"start_date": start.isoformat(), "end_date": end.isoformat()}
    payload = await get_json(ctx, SVC, f"{BASE}/feed", params=params)
    rows: list[Neo] = []
    for day in sorted((payload.get("near_earth_objects") or {}).keys()):
        for o in payload["near_earth_objects"][day]:
            if args.hazardous_only and not o.get("is_potentially_hazardous_asteroid"):
                continue
            aps = [
                approach(c)
                for c in o.get("close_approach_data") or []
                if c.get("orbiting_body") == "Earth"
            ]
            rows.append(neo(o, aps))

    def miss(n: Neo) -> float:
        return min((a.miss_distance_km or 1e18) for a in n.approaches) if n.approaches else 1e18

    if args.sort == "miss_distance":
        rows.sort(key=miss)
    elif args.sort == "size":
        rows.sort(key=lambda n: -(n.diameter_max_m or 0))
    else:
        rows.sort(key=lambda n: n.approaches[0].date if n.approaches else "")
    kept = rows[: args.limit]
    return FeedOutput(
        window={"startDate": start.isoformat(), "endDate": end.isoformat()},
        element_count=int(payload.get("element_count") or 0),
        objects=kept,
        page=Page(
            total=len(rows),
            returned=len(kept),
            offset=0,
            limit=args.limit,
            truncated=len(rows) > len(kept),
            truncated_reason="limit" if len(rows) > len(kept) else None,
        ),
        notes=notes(
            ctx,
            SVC,
            "Potentially hazardous means MOID <= 0.05 au and H <= 22, not an expected impact.",
        ),
        next_steps=[
            "nasa_neo_lookup(asteroid_id=...) for the orbit",
            "nasa_ssd_sentry(designation=...) for impact risk",
        ],
        source=source(ctx, SVC),
    )


class LookupInput(NasaInput):
    asteroid_id: str = Field(
        pattern=r"^\d{1,10}$", description="JPL SPK-ID (e.g. 3542519 or 2000433 for Eros)."
    )
    approaches_from: DateStr | None = Field(
        None, description="Only approaches on or after this date (default 10 years ago)."
    )
    approaches_to: DateStr | None = Field(
        None, description="Only approaches on or before this date (default 10 years ahead)."
    )
    max_approaches: int = Field(20, ge=0, le=200, description="Most approaches to return.")


class LookupOutput(ToolResultBase):
    object: Neo
    orbit: dict[str, Any] = Field(
        description="NeoWs orbital_data: orbit_class, epoch, eccentricity, semi_major_axis (au), "
        "inclination (deg), perihelion/aphelion (au), period (days), MOID (au)..."
    )
    approach_count_total: int


@register_tool(
    "nasa_neo_lookup",
    title="One near-Earth object (NeoWs lookup)",
    description=(
        "Look up one near-Earth object by JPL SPK-ID in NASA NeoWs: size range, hazard and "
        "Sentry flags, orbital elements and orbit class, and its close approaches to Earth "
        "and other bodies within a date range (default +/- 10 years). "
        "Next: call nasa_ssd_sbdb_lookup for full JPL orbit data."
    ),
    input_model=LookupInput,
    output_model=LookupOutput,
    surface=SVC,
    endpoints=[f"{BASE}/neo/{{asteroid_id}}"],
    uses_api_key=True,
)
async def nasa_neo_lookup(args: LookupInput, ctx: ToolContext) -> LookupOutput:
    try:
        o = await get_json(ctx, SVC, f"{BASE}/neo/{args.asteroid_id}", ttl="static")
    except UpstreamError as exc:
        if exc.status in (400, 404):
            raise ToolError(
                "not_found",
                f"NeoWs has no object with SPK-ID {args.asteroid_id}.",
                details={"asteroidId": args.asteroid_id},
                hint="Find SPK-IDs with nasa_neo_feed or nasa_ssd_sbdb_lookup.",
            ) from None
        raise
    today = ctx.deps.today()
    lo = args.approaches_from or (today - dt.timedelta(days=3653)).isoformat()
    hi = args.approaches_to or (today + dt.timedelta(days=3653)).isoformat()
    all_aps = o.get("close_approach_data") or []
    aps = [approach(c) for c in all_aps if lo <= str(c.get("close_approach_date", "")) <= hi][
        : args.max_approaches
    ]
    orbit = {
        k: v
        for k, v in (o.get("orbital_data") or {}).items()
        if k not in ("orbit_determination_date", "first_observation_date") or v
    }
    return LookupOutput(
        object=neo(o, aps),
        orbit=orbit,
        approach_count_total=len(all_aps),
        notes=notes(ctx, SVC, f"Approaches filtered to {lo}..{hi}."),
        next_steps=[
            f"nasa_ssd_sbdb_lookup(designation='{args.asteroid_id}')",
            f"nasa_ssd_close_approaches(designation='{o.get('designation', '')}')",
        ],
        source=source(ctx, SVC),
    )


class BrowseInput(NasaInput):
    page: int = Field(0, ge=0, le=100_000, description="Page number (0-based, NeoWs style).")
    size: int = Field(20, ge=1, le=20, description="Objects per page (NeoWs maximum 20).")


class BrowseOutput(ToolResultBase):
    objects: list[Neo]
    page: Page


@register_tool(
    "nasa_neo_browse",
    title="Browse the NeoWs asteroid catalog",
    description=(
        "Page through the whole NeoWs near-Earth object catalog (about 40,000 objects, 20 per "
        "page): name, SPK-ID, size range and hazard and Sentry flags, without approach lists. "
        "Next: call nasa_neo_lookup(asteroid_id=...) for one object."
    ),
    input_model=BrowseInput,
    output_model=BrowseOutput,
    surface=SVC,
    endpoints=[f"{BASE}/neo/browse"],
    uses_api_key=True,
)
async def nasa_neo_browse(args: BrowseInput, ctx: ToolContext) -> BrowseOutput:
    payload = await get_json(
        ctx,
        SVC,
        f"{BASE}/neo/browse",
        params={"page": str(args.page), "size": str(args.size)},
        ttl="static",
    )
    rows = [neo(o, []) for o in payload.get("near_earth_objects") or []]
    pg = payload.get("page") or {}
    total = int(pg.get("total_elements") or 0)
    offset = args.page * args.size
    more = total > offset + len(rows)
    return BrowseOutput(
        objects=rows,
        page=Page(
            total=total,
            returned=len(rows),
            offset=offset,
            limit=args.size,
            truncated=more,
            next_offset=offset + len(rows) if more else None,
            truncated_reason="limit" if more else None,
        ),
        notes=notes(ctx, SVC, "Pages are 0-based; next page = page + 1."),
        next_steps=[f"nasa_neo_browse(page={args.page + 1})", "nasa_neo_lookup(asteroid_id=...)"],
        source=source(ctx, SVC),
    )
