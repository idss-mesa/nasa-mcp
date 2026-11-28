# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""TLE API (tle.ivanstanojevic.me; third-party, listed on api.nasa.gov; RESEARCH.md §17).

The search route needs its trailing slash (``/api/tle/``); ``page-size`` is capped at 100.
"""

from __future__ import annotations

from typing import Any, ClassVar

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError, UpstreamError
from nasa_mcp.models.common import NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, source

SVC = "tle"
BASE = "https://tle.ivanstanojevic.me/api/tle"


class Tle(NasaOutput):
    satellite_id: int = Field(description="NORAD catalog number.")
    name: str
    date: str = Field(description="Epoch of the element set (ISO 8601).")
    line1: str
    line2: str


def _tle(m: dict[str, Any]) -> Tle:
    return Tle(
        satellite_id=int(m.get("satelliteId", 0)),
        name=str(m.get("name", "")),
        date=str(m.get("date", "")),
        line1=str(m.get("line1", "")),
        line2=str(m.get("line2", "")),
    )


class SearchInput(NasaInput):
    search: str = Field(min_length=1, max_length=60, description="Satellite name text, e.g. ISS.")
    page: int = Field(1, ge=1, le=500, description="Result page (1-based).")
    page_size: int = Field(20, ge=1, le=100, description="Items per page.")


class SearchOutput(ToolResultBase):
    satellites: list[Tle]
    page: Page
    budget_list: ClassVar[str | None] = "satellites"


@register_tool(
    "nasa_tle_search",
    title="Search two-line element sets",
    description=(
        "Search current two-line element sets (TLEs) of Earth satellites by name, from the "
        "third-party TLE API listed on api.nasa.gov (mirrored from CelesTrak). Returns NORAD "
        "id, name, epoch and both TLE lines for orbit propagation (e.g. SGP4). "
        "Next: call nasa_tle_get(satellite_id=...) for one satellite."
    ),
    input_model=SearchInput,
    output_model=SearchOutput,
    surface=SVC,
    endpoints=[BASE + "/"],
)
async def nasa_tle_search(args: SearchInput, ctx: ToolContext) -> SearchOutput:
    params = {"search": args.search, "page": str(args.page), "page-size": str(args.page_size)}
    payload = await get_json(ctx, SVC, BASE + "/", params=params)
    sats = [_tle(m) for m in payload.get("member") or []]
    total = int(payload.get("totalItems") or 0)
    offset = (args.page - 1) * args.page_size
    more = total > offset + len(sats)
    return SearchOutput(
        satellites=sats,
        page=Page(
            total=total,
            returned=len(sats),
            offset=offset,
            limit=args.page_size,
            truncated=more,
            next_offset=offset + len(sats) if more else None,
            truncated_reason="limit" if more else None,
        ),
        notes=notes(ctx, SVC),
        next_steps=["nasa_tle_get(satellite_id=...)", "nasa_ssc_locations for science missions"],
        source=source(ctx, SVC),
    )


class GetInput(NasaInput):
    satellite_id: int = Field(ge=1, le=999_999_999, description="NORAD id (ISS = 25544).")


class GetOutput(ToolResultBase):
    tle: Tle


@register_tool(
    "nasa_tle_get",
    title="Two-line element set for one satellite",
    description=(
        "The current two-line element set (TLE) of one satellite by NORAD catalog number "
        "(e.g. 25544 for the ISS), with its epoch, from the third-party TLE API. "
        "Next: propagate it with an SGP4 library; TLEs age quickly (days)."
    ),
    input_model=GetInput,
    output_model=GetOutput,
    surface=SVC,
    endpoints=[f"{BASE}/{{satellite_id}}"],
)
async def nasa_tle_get(args: GetInput, ctx: ToolContext) -> GetOutput:
    try:
        payload = await get_json(ctx, SVC, f"{BASE}/{args.satellite_id}")
    except UpstreamError as exc:
        if exc.status == 404:
            raise ToolError(
                "not_found",
                f"No TLE for NORAD id {args.satellite_id}.",
                details={"satelliteId": args.satellite_id},
                hint="Search by name with nasa_tle_search.",
            ) from None
        raise
    return GetOutput(
        tle=_tle(payload),
        notes=notes(ctx, SVC),
        next_steps=["Propagate with SGP4; refresh the TLE if its epoch is older than a few days."],
        source=source(ctx, SVC),
    )
