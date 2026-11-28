# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""GIBS (Global Imagery Browse Services; gibs.earthdata.nasa.gov; RESEARCH.md §8).

The WMTS capabilities document is large (about 5 MB, ~1,300 layers for EPSG:4326), so it is
parsed once (with defusedxml) and the compact layer list is cached for a day (``static``). Snapshot tools build
WMS GetMap / WMTS / Worldview URLs offline; they never download imagery.
"""

from __future__ import annotations

import datetime as dt
from typing import Any, ClassVar, Literal
from urllib.parse import urlencode

from defusedxml import ElementTree as DET
from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError, UpstreamError
from nasa_mcp.models.common import BBox, DateStr, NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import cache_key
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, source

SVC = "gibs"
HOST = "https://gibs.earthdata.nasa.gov"
Projection = Literal["epsg4326", "epsg3857", "epsg3413", "epsg3031"]
NS = {"w": "http://www.opengis.net/wmts/1.0", "ows": "http://www.opengis.net/ows/1.1"}


def capabilities_url(projection: str) -> str:
    return f"{HOST}/wmts/{projection}/best/1.0.0/WMTSCapabilities.xml"


def parse_capabilities(xml_text: str) -> list[dict[str, Any]]:
    try:
        root = DET.fromstring(xml_text)
    except DET.ParseError:
        raise UpstreamError("parse", "GIBS capabilities are not valid XML", provider=SVC) from None
    layers = []
    for lyr in root.findall(".//w:Contents/w:Layer", NS):
        ident = lyr.findtext("ows:Identifier", default="", namespaces=NS)
        dim = next(
            (
                d
                for d in lyr.findall("w:Dimension", NS)
                if d.findtext("ows:Identifier", namespaces=NS) == "Time"
            ),
            None,
        )
        tile = next(
            (
                r.get("template")
                for r in lyr.findall("w:ResourceURL", NS)
                if r.get("resourceType") == "tile" and "{Time}" in (r.get("template") or "")
            ),
            None,
        ) or next(
            (r.get("template") for r in lyr.findall("w:ResourceURL", NS)
             if r.get("resourceType") == "tile"),
            None,
        )  # fmt: skip
        layers.append(
            {
                "id": ident,
                "title": lyr.findtext("ows:Title", default="", namespaces=NS),
                "formats": [f.text for f in lyr.findall("w:Format", NS) if f.text],
                "tileMatrixSet": lyr.findtext(
                    "w:TileMatrixSetLink/w:TileMatrixSet", default="", namespaces=NS
                ),
                "timeDefault": dim.findtext("w:Default", namespaces=NS)
                if dim is not None
                else None,
                "timeRanges": [v.text for v in dim.findall("w:Value", NS) if v.text]
                if dim is not None
                else [],
                "tileTemplate": tile,
            }
        )
    return layers


async def load_layers(ctx: ToolContext, projection: str) -> list[dict[str, Any]]:
    url = capabilities_url(projection)

    async def fetch() -> list[dict[str, Any]]:
        resp = await ctx.deps.client.get(SVC, url, stats=ctx.stats)
        return parse_capabilities(resp.text)

    layers, hit = await ctx.deps.caches["static"].get_or_fetch(
        cache_key(SVC, url, None) + "#layers", fetch
    )
    if hit:
        ctx.stats.record_hit(SVC)
        ctx.stats.record_endpoint(SVC, url)
    return list(layers)


class ListLayersInput(NasaInput):
    search: str | None = Field(
        None,
        max_length=80,
        description="Words that must all appear in the layer id or title (e.g. 'viirs true color').",
    )
    projection: Projection = Field(
        "epsg4326",
        description="epsg4326 geographic; epsg3857 web mercator; epsg3413 Arctic; epsg3031 Antarctic.",
    )
    offset: int = Field(0, ge=0, description="Index of the first layer.")
    limit: int = Field(25, ge=1, le=200, description="Most layers to return.")


class Layer(NasaOutput):
    id: str
    title: str
    formats: list[str]
    tile_matrix_set: str = Field(description="Resolution set, e.g. 250m, 1km, 2km.")
    time_default: str | None = Field(None, description="Default (latest) date; absent = static.")
    time_ranges: list[str] = Field(
        default_factory=list, description="ISO 8601 start/end/period ranges (last 3 shown)."
    )
    tile_template: str | None = Field(None, description="WMTS REST tile URL template.")


class ListLayersOutput(ToolResultBase):
    projection: str
    layers: list[Layer]
    page: Page
    budget_list: ClassVar[str | None] = "layers"


@register_tool(
    "nasa_gibs_list_layers",
    title="GIBS imagery layers",
    description=(
        "Search NASA GIBS Earth imagery layers (MODIS, VIIRS, Landsat/HLS, AIRS, sea ice, "
        "aerosol, fires...) by words in the id or title, in one projection: id, title, formats, "
        "resolution, default date, available date ranges and the WMTS tile URL template. "
        "Next: call nasa_gibs_snapshot_url(layer=..., date=..., bbox=...)."
    ),
    input_model=ListLayersInput,
    output_model=ListLayersOutput,
    surface=SVC,
    endpoints=[f"{HOST}/wmts/{{projection}}/best/1.0.0/WMTSCapabilities.xml"],
)
async def nasa_gibs_list_layers(args: ListLayersInput, ctx: ToolContext) -> ListLayersOutput:
    layers = await load_layers(ctx, args.projection)
    if args.search:
        words = args.search.lower().split()
        layers = [
            lyr
            for lyr in layers
            if all(w in (lyr["id"] + " " + lyr["title"]).lower() for w in words)
        ]
    kept = layers[args.offset : args.offset + args.limit]
    more = len(layers) > args.offset + len(kept)
    return ListLayersOutput(
        projection=args.projection,
        layers=[
            Layer(
                id=lyr["id"],
                title=lyr["title"],
                formats=lyr["formats"],
                tile_matrix_set=lyr["tileMatrixSet"],
                time_default=lyr["timeDefault"],
                time_ranges=lyr["timeRanges"][-3:],
                tile_template=lyr["tileTemplate"],
            )
            for lyr in kept
        ],
        page=Page(
            total=len(layers),
            returned=len(kept),
            offset=args.offset,
            limit=args.limit,
            truncated=more,
            next_offset=args.offset + len(kept) if more else None,
            truncated_reason="limit" if more else None,
        ),
        notes=notes(ctx, SVC),
        next_steps=["nasa_gibs_snapshot_url(layer=..., date=..., bbox={west, south, east, north})"],
        source=source(ctx, SVC),
    )


class SnapshotInput(NasaInput):
    layer: str = Field(
        pattern=r"^[A-Za-z0-9_\-.]{1,120}$",
        description="GIBS layer id, e.g. MODIS_Terra_CorrectedReflectance_TrueColor.",
    )
    bbox: BBox = Field(description="Area to show (degrees, WGS84).")
    date: DateStr | None = Field(None, description="Imagery date (default yesterday, UTC).")
    width: int = Field(1024, ge=64, le=4096, description="Image width (pixels).")
    height: int | None = Field(
        None, ge=64, le=4096, description="Image height (default keeps the bbox aspect ratio)."
    )
    image_format: Literal["image/jpeg", "image/png"] = Field(
        "image/jpeg", description="jpeg for imagery, png for transparent overlays."
    )


class SnapshotOutput(ToolResultBase):
    layer: str
    date: str
    wms_url: str = Field(description="WMS 1.3.0 GetMap URL returning one image of the bbox.")
    worldview_url: str = Field(description="Interactive NASA Worldview link.")
    width: int
    height: int


@register_tool(
    "nasa_gibs_snapshot_url",
    title="GIBS snapshot image URL",
    description=(
        "Build a ready-to-open WMS GetMap URL for one GIBS layer, date and bounding box (one "
        "JPEG or PNG image, EPSG:4326), plus an interactive NASA Worldview link. No network "
        "call: the URL is constructed offline and the image is fetched by the user's client. "
        "Next: open the URL; check the date with nasa_gibs_list_layers."
    ),
    input_model=SnapshotInput,
    output_model=SnapshotOutput,
    surface=SVC,
    endpoints=[f"{HOST}/wms/epsg4326/best/wms.cgi"],
)
async def nasa_gibs_snapshot_url(args: SnapshotInput, ctx: ToolContext) -> SnapshotOutput:
    b = args.bbox
    date = args.date or (ctx.deps.today() - dt.timedelta(days=1)).isoformat()
    if dt.date.fromisoformat(date) > ctx.deps.today():
        raise ToolError("invalid_argument", "date is in the future.")
    height = args.height or max(
        64, min(4096, round(args.width * (b.north - b.south) / (b.east - b.west)))
    )
    params = {
        "SERVICE": "WMS",
        "REQUEST": "GetMap",
        "VERSION": "1.3.0",
        "LAYERS": args.layer,
        "STYLES": "",
        "CRS": "EPSG:4326",
        # WMS 1.3.0 + EPSG:4326 uses latitude-first axis order
        "BBOX": f"{b.south},{b.west},{b.north},{b.east}",
        "WIDTH": str(args.width),
        "HEIGHT": str(height),
        "FORMAT": args.image_format,
        "TIME": date,
    }
    wms = f"{HOST}/wms/epsg4326/best/wms.cgi?" + urlencode(params)
    worldview = "https://worldview.earthdata.nasa.gov/?" + urlencode(
        {"v": f"{b.west},{b.south},{b.east},{b.north}", "l": args.layer, "t": date}
    )
    return SnapshotOutput(
        layer=args.layer,
        date=date,
        wms_url=wms,
        worldview_url=worldview,
        width=args.width,
        height=height,
        notes=notes(
            ctx,
            SVC,
            "Daily layers can show swath gaps or clouds; a blank image usually means no data "
            "for that date (check time ranges with nasa_gibs_list_layers).",
        ),
        next_steps=["Open wms_url as an image", "nasa_eonet_events(bbox=...) for events here"],
        source=source(ctx, SVC),
    )
