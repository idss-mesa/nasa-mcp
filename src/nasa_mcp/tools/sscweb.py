# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Satellite Situation Center (sscweb.gsfc.nasa.gov/WS/sscr/2; RESEARCH.md §14).

SSCWeb's JSON is Jackson "typed" JSON: objects appear as ``[java class name, value]`` pairs.
:func:`unwrap` removes the type tags before parsing.
"""

from __future__ import annotations

import datetime as dt
from typing import Any, ClassVar, Literal

from pydantic import Field, field_validator

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError
from nasa_mcp.models.common import NasaInput, NasaOutput, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, source

SVC = "sscweb"
BASE = "https://sscweb.gsfc.nasa.gov/WS/sscr/2"
ACCEPT = {"Accept": "application/json"}
_TYPE_PREFIXES = ("gov.", "java.", "javax.")
Coord = Literal["geo", "gm", "gse", "gsm", "sm", "geitod", "geij2000"]


def unwrap(x: Any) -> Any:
    """Strip Jackson ``[class, value]`` type tags recursively."""
    if (
        isinstance(x, list)
        and len(x) == 2
        and isinstance(x[0], str)
        and x[0].startswith(_TYPE_PREFIXES)
    ):
        return unwrap(x[1])
    if isinstance(x, list):
        return [unwrap(i) for i in x]
    if isinstance(x, dict):
        return {k: unwrap(v) for k, v in x.items()}
    return x


class ObservatoriesInput(NasaInput):
    search: str | None = Field(
        None, max_length=40, description="Case-insensitive text in the id or name (e.g. 'mms')."
    )
    active_on: str | None = Field(
        None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="Only observatories with data that day."
    )


class Observatory(NasaOutput):
    id: str
    name: str
    resolution_s: int | None = Field(None, description="Ephemeris time step (seconds).")
    start_time: str | None = None
    end_time: str | None = None


class ObservatoriesOutput(ToolResultBase):
    observatories: list[Observatory]
    budget_list: ClassVar[str | None] = "observatories"


@register_tool(
    "nasa_ssc_observatories",
    title="SSCWeb observatories (spacecraft)",
    description=(
        "List spacecraft (observatories) whose positions NASA's Satellite Situation Center "
        "can compute: id, name, ephemeris resolution and the time span covered. Filter by "
        "text or by a day with data. Next: call nasa_ssc_locations(observatories=[id], ...)."
    ),
    input_model=ObservatoriesInput,
    output_model=ObservatoriesOutput,
    surface=SVC,
    endpoints=[f"{BASE}/observatories"],
)
async def nasa_ssc_observatories(args: ObservatoriesInput, ctx: ToolContext) -> ObservatoriesOutput:
    payload = unwrap(
        await get_json(ctx, SVC, f"{BASE}/observatories", headers=ACCEPT, ttl="static")
    )
    out = []
    for o in (payload or {}).get("Observatory") or []:
        obs = Observatory(
            id=str(o.get("Id", "")),
            name=str(o.get("Name", "")),
            resolution_s=o.get("Resolution"),
            start_time=o.get("StartTime"),
            end_time=o.get("EndTime"),
        )
        if args.search and args.search.lower() not in (obs.id + " " + obs.name).lower():
            continue
        if args.active_on and not (
            (obs.start_time or "")[:10] <= args.active_on <= (obs.end_time or "9999")[:10]
        ):
            continue
        out.append(obs)
    return ObservatoriesOutput(
        observatories=out,
        notes=notes(ctx, SVC, "End times in the future are predicted ephemerides."),
        next_steps=["nasa_ssc_locations(observatories=['iss'], start=..., end=...)"],
        source=source(ctx, SVC),
    )


class LocationsInput(NasaInput):
    observatories: list[str] = Field(
        min_length=1, max_length=5, description="Observatory ids from nasa_ssc_observatories."
    )
    start: str = Field(description="Start time, ISO 8601 UTC (e.g. 2026-11-01T00:00:00Z).")
    end: str = Field(description="End time, ISO 8601 UTC; at most 2 days after start.")
    coordinates: list[Coord] = Field(
        default_factory=lambda: list[Coord](["geo"]),
        min_length=1,
        max_length=3,
        description="Coordinate systems: geo, gm, gse, gsm, sm, geitod, geij2000.",
    )
    max_points: int = Field(
        200, ge=1, le=2000, description="Keep at most this many evenly spaced points per craft."
    )

    @field_validator("observatories")
    @classmethod
    def _ids(cls, v: list[str]) -> list[str]:
        for oid in v:
            if not oid.replace("_", "").replace("-", "").isalnum() or len(oid) > 30:
                raise ValueError(f"invalid observatory id {oid!r}")
        return [o.lower() for o in v]


class Track(NasaOutput):
    coordinate_system: str
    x_km: list[float | None]
    y_km: list[float | None]
    z_km: list[float | None]
    lat_deg: list[float | None]
    lon_deg: list[float | None]


class Location(NasaOutput):
    id: str
    times: list[str]
    radial_km: list[float | None] = Field(default_factory=list)
    tracks: list[Track]


class LocationsOutput(ToolResultBase):
    locations: list[Location]
    budget_time_axis: ClassVar[bool] = True

    @classmethod
    def time_length(cls, payload: dict[str, Any]) -> int:
        return max((len(loc["times"]) for loc in payload.get("locations") or []), default=0)

    @classmethod
    def trim_time(cls, payload: dict[str, Any], keep: int) -> None:
        for loc in payload.get("locations") or []:
            loc["times"] = loc["times"][:keep]
            loc["radialKm"] = loc.get("radialKm", [])[:keep]
            for tr in loc["tracks"]:
                for k in ("xKm", "yKm", "zKm", "latDeg", "lonDeg"):
                    tr[k] = tr[k][:keep]


def _ts(value: str, field: str) -> dt.datetime:
    try:
        t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ToolError("invalid_argument", f"{field} must be ISO 8601.") from None
    return t if t.tzinfo else t.replace(tzinfo=dt.UTC)


def _every(seq: list[Any], idx: list[int]) -> list[Any]:
    return [seq[i] if i < len(seq) else None for i in idx]


@register_tool(
    "nasa_ssc_locations",
    title="Spacecraft locations (SSCWeb)",
    description=(
        "Positions of up to 5 spacecraft over a time range (at most 2 days) from NASA's "
        "Satellite Situation Center, in GEO, GM, GSE, GSM, SM or GEI coordinates: X/Y/Z (km), "
        "latitude, longitude and radial distance, thinned to max_points. "
        "Next: compare with nasa_tle_get for Earth-orbiting satellites."
    ),
    input_model=LocationsInput,
    output_model=LocationsOutput,
    surface=SVC,
    endpoints=[f"{BASE}/locations/{{observatories}}/{{start}},{{end}}/{{coords}}/"],
)
async def nasa_ssc_locations(args: LocationsInput, ctx: ToolContext) -> LocationsOutput:
    start, end = _ts(args.start, "start"), _ts(args.end, "end")
    if end <= start:
        raise ToolError("invalid_argument", "end must be after start.")
    if end - start > dt.timedelta(days=2):
        raise ToolError(
            "query_too_large",
            "SSCWeb locations are limited to 2 days per call here.",
            details={"maxDays": 2},
            hint="Split the range into shorter windows.",
        )
    fmt = "%Y%m%dT%H%M%SZ"
    url = (
        f"{BASE}/locations/{','.join(args.observatories)}/"
        f"{start.astimezone(dt.UTC).strftime(fmt)},{end.astimezone(dt.UTC).strftime(fmt)}/"
        f"{','.join(args.coordinates)}/"
    )
    payload = unwrap(await get_json(ctx, SVC, url, headers=ACCEPT))
    result = (payload or {}).get("Result") or {}
    if result.get("StatusCode") not in (None, "SUCCESS"):
        raise ToolError(
            "invalid_argument",
            f"SSCWeb: {result.get('StatusText') or result.get('StatusSubCode')}",
            details={"status": result.get("StatusSubCode")},
        )
    locs = []
    for d in result.get("Data") or []:
        times = d.get("Time") or []
        n = len(times)
        step = max(1, -(-n // args.max_points))
        idx = list(range(0, n, step))
        tracks = [
            Track(
                coordinate_system=str(c.get("CoordinateSystem", "")),
                x_km=_every(c.get("X") or [], idx),
                y_km=_every(c.get("Y") or [], idx),
                z_km=_every(c.get("Z") or [], idx),
                lat_deg=_every(c.get("Latitude") or [], idx),
                lon_deg=_every(c.get("Longitude") or [], idx),
            )
            for c in d.get("Coordinates") or []
        ]
        locs.append(
            Location(
                id=str(d.get("Id", "")),
                times=_every(times, idx),
                radial_km=_every(d.get("RadialLength") or [], idx),
                tracks=tracks,
            )
        )
    return LocationsOutput(
        locations=locs,
        notes=notes(ctx, SVC, "Longitudes are 0-360 degrees east; GEO X/Y/Z are Earth-fixed (km)."),
        next_steps=["nasa_ssc_observatories(search=...) for other spacecraft"],
        source=source(ctx, SVC),
    )
