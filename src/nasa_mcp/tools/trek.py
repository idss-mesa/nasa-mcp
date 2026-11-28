# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Solar System Treks map layers (trek.nasa.gov; RESEARCH.md §8).

The api.nasa.gov ``mars-wmts`` / ``vesta-wmts`` routes redirect to pre-signed S3 URLs after
~30 s and tiles time out, so nasa-mcp uses trek.nasa.gov directly: the Solr layer search
(``searchItems``), ``getLayerServices`` for a layer's WMTS endpoint, then that endpoint's
WMTS capabilities for the tile URL template.
"""

from __future__ import annotations

from typing import Any, ClassVar, Literal

from defusedxml import ElementTree as DET
from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError, UpstreamError
from nasa_mcp.models.common import NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import get_json, get_text
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, source

SVC = "trek"
HOST = "https://trek.nasa.gov"
Body = Literal["moon", "mars", "vesta"]
NS = {"w": "http://www.opengis.net/wmts/1.0", "ows": "http://www.opengis.net/ows/1.1"}


class ListInput(NasaInput):
    body: Body = Field(description="moon, mars or vesta.")
    search: str | None = Field(
        None,
        pattern=r"^[A-Za-z0-9 _.\-]{1,60}$",
        description="Text in the layer title or label (e.g. 'WAC', 'HiRISE', 'elevation').",
    )
    offset: int = Field(0, ge=0, description="Index of the first layer.")
    limit: int = Field(20, ge=1, le=100, description="Most layers to return.")


class TrekLayer(NasaOutput):
    uuid: str = Field(description="Layer id for nasa_trek_tile_url.")
    title: str
    label: str | None = None
    mission: str | None = None
    instrument: str | None = None
    category: str | None = None
    bbox: str | None = Field(None, description="W,S,E,N in degrees.")
    resolution_m: float | None = None
    description: str | None = None


class ListOutput(ToolResultBase):
    body: str
    layers: list[TrekLayer]
    page: Page
    budget_list: ClassVar[str | None] = "layers"


def _first(v: Any) -> Any:
    return v[0] if isinstance(v, list) and v else v


@register_tool(
    "nasa_trek_list_layers",
    title="Solar System Trek map layers",
    description=(
        "Search equirectangular map mosaics of the Moon, Mars or Vesta from NASA's Solar "
        "System Treks (LRO, Kaguya, MRO HiRISE/CTX, Viking, Dawn...): layer uuid, title, "
        "mission, instrument, bounding box and resolution. "
        "Next: call nasa_trek_tile_url(body=..., uuid=...) for its WMTS tile URLs."
    ),
    input_model=ListInput,
    output_model=ListOutput,
    surface=SVC,
    endpoints=[f"{HOST}/{{body}}/TrekServices/ws/index/eq/searchItems"],
)
async def nasa_trek_list_layers(args: ListInput, ctx: ToolContext) -> ListOutput:
    params: dict[str, Any] = {
        "start": str(args.offset),
        "rows": str(args.limit),
        "facetKeys": "itemType|serviceTypes",
        "facetValues": "product|Mosaic",
    }
    if args.search:
        params["key"] = args.search
    url = f"{HOST}/{args.body}/TrekServices/ws/index/eq/searchItems"
    payload = await get_json(ctx, SVC, url, params=params, ttl="static")
    resp = (payload or {}).get("response") or {}
    layers = []
    for d in resp.get("docs") or []:
        desc = _first(d.get("description"))
        layers.append(
            TrekLayer(
                uuid=str(d.get("item_UUID", "")),
                title=str(d.get("title", "")),
                label=d.get("productLabel"),
                mission=_first(d.get("mission")),
                instrument=_first(d.get("instrument")),
                category=d.get("productCat1"),
                bbox=_first(d.get("bbox")),
                resolution_m=_first(d.get("resolution")),
                description=(str(desc)[:300] if desc else None),
            )
        )
    total = int(resp.get("numFound") or 0)
    more = total > args.offset + len(layers)
    return ListOutput(
        body=args.body,
        layers=layers,
        page=Page(
            total=total,
            returned=len(layers),
            offset=args.offset,
            limit=args.limit,
            truncated=more,
            next_offset=args.offset + len(layers) if more else None,
            truncated_reason="limit" if more else None,
        ),
        notes=notes(ctx, SVC),
        next_steps=[f"nasa_trek_tile_url(body='{args.body}', uuid=...)"],
        source=source(ctx, SVC),
    )


class TileInput(NasaInput):
    body: Body = Field(description="moon, mars or vesta.")
    uuid: str = Field(
        pattern=r"^[0-9a-fA-F-]{36}$", description="Layer uuid from nasa_trek_list_layers."
    )


class TileOutput(ToolResultBase):
    body: str
    uuid: str
    endpoint: str = Field(description="WMTS service endpoint of the layer.")
    capabilities_url: str
    layer_id: str | None = None
    tile_template: str | None = Field(
        None, description="WMTS REST template with {TileMatrix}/{TileRow}/{TileCol}."
    )
    tile_matrix_set: str | None = None
    formats: list[str] = Field(default_factory=list)
    sample_tile_url: str | None = Field(None, description="Level-0 tile (row 0, column 0).")


@register_tool(
    "nasa_trek_tile_url",
    title="Trek layer WMTS tile URLs",
    description=(
        "Resolve one Solar System Treks layer to its WMTS endpoint, capabilities URL, tile URL "
        "template, tile matrix set and a level-0 sample tile, ready for a web map (Leaflet, "
        "OpenLayers, QGIS). Level 0 is 2 columns by 1 row. "
        "Next: open sample_tile_url or load capabilities_url in a GIS."
    ),
    input_model=TileInput,
    output_model=TileOutput,
    surface=SVC,
    endpoints=[
        f"{HOST}/{{body}}/TrekServices/ws/index/getLayerServices",
        f"{HOST}/tiles/{{Body}}/EQ/{{layer}}/1.0.0/WMTSCapabilities.xml",
    ],
)
async def nasa_trek_tile_url(args: TileInput, ctx: ToolContext) -> TileOutput:
    svc_url = f"{HOST}/{args.body}/TrekServices/ws/index/getLayerServices"
    payload = await get_json(ctx, SVC, svc_url, params={"uuid": args.uuid}, ttl="static")
    docs = (
        ((payload or {}).get("response") or {}).get("docs")
        if isinstance(payload, dict)
        else payload
    )
    wmts = next(
        (
            d
            for d in docs or []
            if str(d.get("protocol", "")).upper() == "WMTS" and d.get("endPoint")
        ),
        None,
    )
    if not wmts:
        raise ToolError(
            "not_found",
            f"No WMTS service for layer {args.uuid} on {args.body}.",
            details={"uuid": args.uuid},
            hint="Pick a layer uuid from nasa_trek_list_layers for the same body.",
        )
    endpoint = str(wmts["endPoint"]).replace("http://", "https://", 1).rstrip("/")
    caps_url = f"{endpoint}/1.0.0/WMTSCapabilities.xml"
    template = tms = layer_id = None
    formats: list[str] = []
    try:
        xml = await get_text(ctx, SVC, caps_url, ttl="static")
        root = DET.fromstring(xml)
        lyr = root.find(".//w:Contents/w:Layer", NS)
        if lyr is not None:
            layer_id = lyr.findtext("ows:Identifier", namespaces=NS)
            tms = lyr.findtext("w:TileMatrixSetLink/w:TileMatrixSet", namespaces=NS)
            formats = [f.text for f in lyr.findall("w:Format", NS) if f.text]
            res = lyr.find("w:ResourceURL", NS)
            template = res.get("template") if res is not None else None
    except (UpstreamError, DET.ParseError):
        pass
    sample = None
    if template:
        # capabilities emit ".../1.0.0//{Style}/..." (double slash); normalise it
        template = template.replace("http://", "https://", 1).replace("1.0.0//", "1.0.0/")
        sample = (
            template.replace("{Style}", "default")
            .replace("{TileMatrixSet}", tms or "default028mm")
            .replace("{TileMatrix}", "0")
            .replace("{TileRow}", "0")
            .replace("{TileCol}", "0")
        )
    return TileOutput(
        body=args.body,
        uuid=args.uuid,
        endpoint=endpoint,
        capabilities_url=caps_url,
        layer_id=layer_id,
        tile_template=template,
        tile_matrix_set=tms,
        formats=formats,
        sample_tile_url=sample,
        notes=notes(
            ctx, SVC, "" if template else "Capabilities could not be read; use the endpoint."
        ),
        next_steps=["Load capabilities_url in QGIS or a web map", "Open sample_tile_url"],
        source=source(ctx, SVC),
    )
