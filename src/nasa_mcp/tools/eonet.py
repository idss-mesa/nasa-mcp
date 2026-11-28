# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""EONET v3 natural events (eonet.gsfc.nasa.gov; RESEARCH.md §9)."""

from __future__ import annotations

from typing import Any, ClassVar, Literal

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.models.common import (
    BBox,
    DateStr,
    EmptyInput,
    NasaInput,
    NasaOutput,
    Page,
    ToolResultBase,
)
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, source

SVC = "eonet"
BASE = "https://eonet.gsfc.nasa.gov/api/v3"

CATEGORIES = (
    "drought", "dustHaze", "earthquakes", "floods", "landslides", "manmade", "seaLakeIce",
    "severeStorms", "snow", "tempExtremes", "volcanoes", "waterColor", "wildfires",
)  # fmt: skip
Category = Literal[
    "drought", "dustHaze", "earthquakes", "floods", "landslides", "manmade", "seaLakeIce",
    "severeStorms", "snow", "tempExtremes", "volcanoes", "waterColor", "wildfires",
]  # fmt: skip


class EventsInput(NasaInput):
    category: Category | None = Field(None, description="EONET category id.")
    status: Literal["open", "closed", "all"] = Field(
        "open", description="open = ongoing; closed = ended; all = both."
    )
    days: int | None = Field(
        None, ge=1, le=3650, description="Only events with a geometry in the last N days."
    )
    start_date: DateStr | None = Field(None, description="Events active on or after this date.")
    end_date: DateStr | None = Field(None, description="Events active on or before this date.")
    bbox: BBox | None = Field(None, description="Only events with a geometry inside this box.")
    source: str | None = Field(
        None, max_length=40, description="Source id(s), comma-separated (e.g. InciWeb,GDACS)."
    )
    limit: int = Field(20, ge=1, le=200, description="Most events to return.")
    geometry: Literal["last", "all", "none"] = Field(
        "last",
        description="last = most recent point/polygon only; all = every geometry (large); "
        "none = omit coordinates.",
    )


class Geometry(NasaOutput):
    date: str
    type: str = Field(description="Point or Polygon.")
    coordinates: Any = Field(description="GeoJSON coordinates (lon, lat order).")
    magnitude_value: float | None = None
    magnitude_unit: str | None = None


class Event(NasaOutput):
    id: str
    title: str
    categories: list[str]
    sources: list[dict[str, str]]
    closed: str | None = Field(None, description="Date the event closed; absent while open.")
    link: str
    geometry_count: int
    geometry: list[Geometry] = Field(default_factory=list)


class EventsOutput(ToolResultBase):
    events: list[Event]
    page: Page
    budget_list: ClassVar[str | None] = "events"


def _geom(g: dict[str, Any]) -> Geometry:
    return Geometry(
        date=str(g.get("date", "")),
        type=str(g.get("type", "")),
        coordinates=g.get("coordinates"),
        magnitude_value=g.get("magnitudeValue"),
        magnitude_unit=g.get("magnitudeUnit"),
    )


@register_tool(
    "nasa_eonet_events",
    title="EONET natural events",
    description=(
        "Curated natural events from NASA EONET: wildfires, severe storms, volcanoes, sea and "
        "lake ice, floods, dust and haze and more, with dates, sources and GeoJSON geometry. "
        "Filter by category, open/closed status, the last N days, a date range or a bounding "
        "box. Next: call nasa_gibs_snapshot_url to see an event on satellite imagery."
    ),
    input_model=EventsInput,
    output_model=EventsOutput,
    surface=SVC,
    endpoints=[f"{BASE}/events"],
)
async def nasa_eonet_events(args: EventsInput, ctx: ToolContext) -> EventsOutput:
    params: dict[str, Any] = {"status": args.status, "limit": str(args.limit)}
    if args.category:
        params["category"] = args.category
    if args.days:
        params["days"] = str(args.days)
    if args.start_date:
        params["start"] = args.start_date
    if args.end_date:
        params["end"] = args.end_date
    if args.bbox:
        b = args.bbox
        # EONET bbox order: min lon, max lat, max lon, min lat
        params["bbox"] = f"{b.west},{b.north},{b.east},{b.south}"
    if args.source:
        params["source"] = args.source
    payload = await get_json(ctx, SVC, f"{BASE}/events", params=params)
    events = []
    for e in payload.get("events") or []:
        geoms = e.get("geometry") or []
        if args.geometry == "last":
            shown = [_geom(geoms[-1])] if geoms else []
        elif args.geometry == "all":
            shown = [_geom(g) for g in geoms]
        else:
            shown = []
        events.append(
            Event(
                id=str(e.get("id")),
                title=str(e.get("title", "")),
                categories=[str(c.get("id")) for c in e.get("categories") or []],
                sources=[
                    {"id": str(s.get("id")), "url": str(s.get("url"))}
                    for s in e.get("sources") or []
                ],
                closed=e.get("closed"),
                link=str(e.get("link", "")),
                geometry_count=len(geoms),
                geometry=shown,
            )
        )
    full = len(events) >= args.limit
    return EventsOutput(
        events=events,
        page=Page(
            total=None,
            returned=len(events),
            offset=0,
            limit=args.limit,
            truncated=full,
            truncated_reason="limit" if full else None,
        ),
        notes=notes(ctx, SVC, "Coordinates are GeoJSON order: [longitude, latitude]."),
        next_steps=[
            "nasa_gibs_snapshot_url(layer='MODIS_Terra_CorrectedReflectance_TrueColor', "
            "date=..., bbox=...)",
            "nasa_eonet_categories()",
        ],
        source=source(ctx, SVC),
    )


class CategoryOut(NasaOutput):
    id: str
    title: str
    description: str


class CategoriesOutput(ToolResultBase):
    categories: list[CategoryOut]


@register_tool(
    "nasa_eonet_categories",
    title="EONET event categories",
    description=(
        "List EONET natural-event categories (id, title, description), the values "
        "nasa_eonet_events accepts for category. Next: call nasa_eonet_events(category=...)."
    ),
    input_model=EmptyInput,
    output_model=CategoriesOutput,
    surface=SVC,
    endpoints=[f"{BASE}/categories"],
)
async def nasa_eonet_categories(args: EmptyInput, ctx: ToolContext) -> CategoriesOutput:
    payload = await get_json(ctx, SVC, f"{BASE}/categories", ttl="static")
    cats = [
        CategoryOut(
            id=str(c.get("id")),
            title=str(c.get("title", "")),
            description=str(c.get("description", "")).strip(),
        )
        for c in payload.get("categories") or []
    ]
    return CategoriesOutput(
        categories=cats,
        notes=notes(ctx, SVC),
        next_steps=["nasa_eonet_events(category='wildfires', days=7)"],
        source=source(ctx, SVC),
    )
