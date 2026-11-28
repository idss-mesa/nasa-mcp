# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""EPIC (DSCOVR) full-disc Earth imagery (epic.gsfc.nasa.gov; RESEARCH.md §5).

The same metadata is mirrored at ``api.nasa.gov/EPIC``; nasa-mcp calls the EPIC team's own
host, which needs no key, so EPIC calls do not spend the api.nasa.gov hourly quota
(DESIGN.md D-EPIC). Image tools return archive URLs, never bytes.
"""

from __future__ import annotations

import math
from typing import Any, ClassVar, Literal

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError
from nasa_mcp.models.common import DateStr, NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import TTLClass, get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, parse_date, source

SVC = "epic"
HOST = "https://epic.gsfc.nasa.gov"
API = f"{HOST}/api"
Collection = Literal["natural", "enhanced", "aerosol", "cloud"]


def image_urls(collection: str, date: str, image: str) -> dict[str, str]:
    """Archive URLs: ``archive/{collection}/YYYY/MM/DD/{png|jpg|thumbs}/{image}.{ext}``."""
    y, m, d = date[:10].split("-")
    root = f"{HOST}/archive/{collection}/{y}/{m}/{d}"
    return {
        "png": f"{root}/png/{image}.png",
        "jpg": f"{root}/jpg/{image}.jpg",
        "thumb": f"{root}/thumbs/{image}.jpg",
    }


def _dist_km(pos: dict[str, Any] | None) -> float | None:
    if not pos:
        return None
    try:
        return round(math.sqrt(sum(float(pos[k]) ** 2 for k in ("x", "y", "z"))))
    except (KeyError, TypeError, ValueError):
        return None


class EpicImage(NasaOutput):
    identifier: str
    image: str
    date: str = Field(description="Acquisition time, UTC 'YYYY-MM-DD hh:mm:ss'.")
    caption: str | None = None
    centroid_lat: float | None = Field(None, description="Latitude at the image centre (deg).")
    centroid_lon: float | None = Field(None, description="Longitude at the image centre (deg).")
    dscovr_distance_km: float | None = Field(
        None, description="DSCOVR distance from Earth's centre (km, J2000)."
    )
    urls: dict[str, str] = Field(description="png (2048 px), jpg (1024 px) and thumb URLs.")


class ImagesInput(NasaInput):
    collection: Collection = Field(
        "natural", description="natural or enhanced color; aerosol or cloud products."
    )
    date: DateStr | None = Field(None, description="Day of imagery (default: the latest day).")
    limit: int = Field(24, ge=1, le=50, description="Most images to return (about 12-22 per day).")


class ImagesOutput(ToolResultBase):
    collection: str
    date: str | None = None
    images: list[EpicImage]
    page: Page
    budget_list: ClassVar[str | None] = "images"


@register_tool(
    "nasa_epic_images",
    title="EPIC full-disc Earth images",
    description=(
        "Full-disc images of Earth's sunlit side from the EPIC camera on DSCOVR at the Sun-Earth "
        "L1 point, for one day (default the latest): acquisition time, centre latitude and "
        "longitude, DSCOVR distance and PNG, JPG and thumbnail archive URLs. Collections: "
        "natural, enhanced, aerosol, cloud. Next: call nasa_epic_available_dates."
    ),
    input_model=ImagesInput,
    output_model=ImagesOutput,
    surface=SVC,
    endpoints=[f"{API}/{{collection}}", f"{API}/{{collection}}/date/{{date}}"],
)
async def nasa_epic_images(args: ImagesInput, ctx: ToolContext) -> ImagesOutput:
    if args.date:
        day = parse_date(args.date, "date")
        assert day is not None  # noqa: S101 - validated pattern
        ttl: TTLClass = "archive" if day < ctx.deps.today() else "default"
        url = f"{API}/{args.collection}/date/{args.date}"
    else:
        ttl, url = "default", f"{API}/{args.collection}"
    payload = await get_json(ctx, SVC, url, ttl=ttl)
    if not isinstance(payload, list):
        raise ToolError("upstream_error", "EPIC returned an unexpected shape.")
    images = []
    for r in payload:
        cc = r.get("centroid_coordinates") or {}
        date = str(r.get("date", ""))
        image = str(r.get("image", ""))
        images.append(
            EpicImage(
                identifier=str(r.get("identifier", "")),
                image=image,
                date=date,
                caption=r.get("caption"),
                centroid_lat=cc.get("lat"),
                centroid_lon=cc.get("lon"),
                dscovr_distance_km=_dist_km(r.get("dscovr_j2000_position")),
                urls=image_urls(args.collection, date, image) if date and image else {},
            )
        )
    kept = images[: args.limit]
    return ImagesOutput(
        collection=args.collection,
        date=args.date or (images[0].date[:10] if images else None),
        images=kept,
        page=Page(
            total=len(images),
            returned=len(kept),
            offset=0,
            limit=args.limit,
            truncated=len(images) > len(kept),
            truncated_reason="limit" if len(images) > len(kept) else None,
        ),
        notes=notes(
            ctx, SVC, "" if images else "No images that day; see nasa_epic_available_dates."
        ),
        next_steps=["nasa_epic_available_dates(collection=...)", "Show the jpg or thumb URL."],
        source=source(ctx, SVC),
    )


class AvailableInput(NasaInput):
    collection: Collection = Field("natural", description="EPIC collection.")
    year: int | None = Field(None, ge=2015, le=2100, description="Only dates in this year.")


class AvailableOutput(ToolResultBase):
    collection: str
    count: int
    first: str | None = None
    last: str | None = None
    dates: list[str]
    budget_list: ClassVar[str | None] = "dates"


@register_tool(
    "nasa_epic_available_dates",
    title="Days with EPIC imagery",
    description=(
        "List the days that have EPIC imagery in one collection (natural from June 2015), "
        "optionally for one year (default the latest 100 days), with the first and last "
        "day. Gaps are days DSCOVR did not image. Next: call nasa_epic_images(date=...)."
    ),
    input_model=AvailableInput,
    output_model=AvailableOutput,
    surface=SVC,
    endpoints=[f"{API}/{{collection}}/available"],
)
async def nasa_epic_available_dates(args: AvailableInput, ctx: ToolContext) -> AvailableOutput:
    payload = await get_json(ctx, SVC, f"{API}/{args.collection}/available")
    dates = sorted(str(d)[:10] for d in payload or [])
    extra = ""
    if args.year:
        dates = [d for d in dates if d.startswith(str(args.year))]
    first, last, count = (dates[0], dates[-1], len(dates)) if dates else (None, None, 0)
    if not args.year and len(dates) > 100:
        dates = dates[-100:]
        extra = "Only the latest 100 days are listed; pass year=... for a full year."
    return AvailableOutput(
        collection=args.collection,
        count=count,
        first=first,
        last=last,
        dates=dates,
        notes=notes(ctx, SVC, extra),
        next_steps=[f"nasa_epic_images(collection='{args.collection}', date=...)"],
        source=source(ctx, SVC),
    )
