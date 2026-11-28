# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Mars rover weather, positions, imagery and a GeoLibre map (RESEARCH.md §19).

Keyless mars.nasa.gov feeds and the USGS Astrogeology STAC API, probed 2026-11-28:

* ``/rss/api/?feed=weather&category=msl`` - Curiosity REMS, one record per sol, newest first,
  about 1.7 MB for 4,745 sols; every value is a string and missing values are ``"--"``.
  The last sol was 4995 (2026-08-25), three months behind the rover's position.
* ``/rss/api/?feed=weather&category=mars2020`` - Perseverance MEDA, oldest first, seven sols;
  numbers are numbers, missing values are ``"--"``. It stopped at sol 1133 (2024-04-27).
* ``/mmgis-maps/{MSL,M20}/Layers/json/*_waypoints_current.json`` - one GeoJSON point per
  rover (lon, lat, geoid elevation, drive distance). ``MSL_traverse.json`` (1.4 MB) is the
  Curiosity traverse; the Perseverance traverse file answered 403, so there is none for it.
* ``stac.astrogeology.usgs.gov/api/collections/{id}/items?bbox=`` - analysis-ready COGs,
  newest first: ``mro_hirise_uncontrolled_observations`` (HiRISE, not photogrammetrically
  controlled) and ``mro_ctx_controlled_usgs_dtms`` (CTX DTMs with orthoimages, controlled to
  MOLA). The server returns COG URLs only; it never reads the images.

The weather date and the position sol differ, so every result keeps them apart.
``nasa_mars_map`` returns a GeoLibre project document (https://geolibre.app) rather than
writing a file: the client saves it (or hands it to geolibre-mcp ``export_html``).
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any, Literal

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError
from nasa_mcp.models.common import NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, page_slice, source, to_float, to_int

SVC = "mars"
HOST = "https://mars.nasa.gov"
WEATHER_URL = f"{HOST}/rss/api/"
Rover = Literal["curiosity", "perseverance"]
ROVERS: tuple[Rover, ...] = ("curiosity", "perseverance")

#: Per rover: display name, weather feed category, instrument, MMGIS layer prefix.
ROVER_INFO: dict[str, dict[str, str]] = {
    "curiosity": {
        "name": "Curiosity (MSL)",
        "category": "msl",
        "instrument": "REMS",
        "site": "Gale crater",
        "mmgis": "MSL/Layers/json/MSL",
    },
    "perseverance": {
        "name": "Perseverance (Mars 2020)",
        "category": "mars2020",
        "instrument": "MEDA",
        "site": "Jezero crater",
        "mmgis": "M20/Layers/json/M20",
    },
}
TRAVERSE_URLS: dict[str, str] = {
    "curiosity": f"{HOST}/mmgis-maps/MSL/Layers/json/MSL_traverse.json",
}

#: GeoLibre's Mars basemaps (``geolibre://basemap/<id>``), as listed in the GeoLibre app.
Basemap = Literal[
    "mars-basemap-v0-2",
    "mars-viking-mdim21",
    "mars-shaded-colour-mola-elevation",
    "mars-hillshade",
]
GEOLIBRE_BASEMAP = "geolibre://basemap/"

#: USGS Astrogeology STAC (analysis-ready COGs): imagery kind -> (collection, asset, zoom).
STAC_URL = "https://stac.astrogeology.usgs.gov/api/collections/{collection}/items"
Imagery = Literal["none", "hirise", "ctx"]
IMAGERY: dict[str, tuple[str, str, float]] = {
    "hirise": ("mro_hirise_uncontrolled_observations", "image", 15.0),
    "ctx": ("mro_ctx_controlled_usgs_dtms", "orthoimage", 12.0),
}
IMAGERY_LABEL = {"hirise": "HiRISE", "ctx": "CTX"}
IMAGERY_CAVEAT = {
    "hirise": "HiRISE observations are not photogrammetrically controlled (USGS): they may be "
    "offset from controlled products and rover positions by tens of metres.",
    "ctx": "CTX orthoimages come from USGS DTM products controlled to MOLA.",
}
MAX_TRAVERSE_POINTS = 400
MAP_ATTRIBUTION = (
    "NASA/JPL-Caltech (MMGIS rover positions); REMS weather courtesy of Centro de "
    "Astrobiologia; basemap via GeoLibre (OpenPlanetaryMap / USGS Astrogeology)."
)
UUID_NS = uuid.UUID("5d1f4e3a-7f6b-4c1e-9a54-6d0a2b7c9e11")


def _weather_params(rover: str) -> dict[str, str]:
    return {
        "feed": "weather",
        "category": ROVER_INFO[rover]["category"],
        "feedtype": "json",
        "ver": "1.0",
    }


def _waypoint_url(rover: str) -> str:
    return f"{HOST}/mmgis-maps/{ROVER_INFO[rover]['mmgis']}_waypoints_current.json"


# ------------------------------------------------------------------------------- weather


class WeatherInput(NasaInput):
    rover: Rover = Field("curiosity", description="curiosity (REMS) or perseverance (MEDA).")
    limit: int = Field(7, ge=1, le=60, description="Most sols to return, newest first.")
    offset: int = Field(0, ge=0, description="Sols to skip from the newest.")
    skip_empty: bool = Field(
        True, description="Drop sols with no temperature and no pressure (sensor gaps)."
    )


class MarsSol(NasaOutput):
    sol: int = Field(description="Mission sol (sol 0 = landing day).")
    earth_date: str | None = Field(None, description="Earth date (UTC) at the sol's midday.")
    solar_longitude_deg: float | None = Field(None, description="Ls, Mars' orbital position.")
    season: str | None = Field(None, description="Martian month or season label.")
    min_air_temp_c: float | None = Field(None, description="Minimum air temperature (degC).")
    max_air_temp_c: float | None = Field(None, description="Maximum air temperature (degC).")
    pressure_pa: float | None = Field(None, description="Atmospheric pressure (Pa).")
    pressure_trend: str | None = Field(None, description="REMS: Higher/Lower than usual.")
    min_ground_temp_c: float | None = Field(None, description="REMS ground temperature (degC).")
    max_ground_temp_c: float | None = Field(None, description="REMS ground temperature (degC).")
    atmo_opacity: str | None = Field(None, description="REMS sky label, e.g. Sunny.")
    uv_index: str | None = Field(None, description="REMS local UV irradiance index label.")
    sunrise: str | None = Field(None, description="Local time of sunrise.")
    sunset: str | None = Field(None, description="Local time of sunset.")


class WeatherOutput(ToolResultBase):
    rover: str
    instrument: str
    site: str
    latest_sol: int | None = Field(None, description="Newest sol the feed holds.")
    latest_earth_date: str | None = None
    days_since_latest: int | None = Field(
        None, description="Days between the newest sol and today (UTC)."
    )
    sols: list[MarsSol]
    page: Page


def _text(v: Any) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return None if s in ("", "--") else s


def _sol(d: dict[str, Any]) -> MarsSol | None:
    sol = to_int(d.get("sol"))
    if sol is None:
        return None
    return MarsSol(
        sol=sol,
        earth_date=_text(d.get("terrestrial_date")),
        solar_longitude_deg=to_float(d.get("ls")),
        season=_text(d.get("season")),
        min_air_temp_c=to_float(d.get("min_temp")),
        max_air_temp_c=to_float(d.get("max_temp")),
        pressure_pa=to_float(d.get("pressure")),
        pressure_trend=_text(d.get("pressure_string")),
        min_ground_temp_c=to_float(d.get("min_gts_temp")),
        max_ground_temp_c=to_float(d.get("max_gts_temp")),
        atmo_opacity=_text(d.get("atmo_opacity")),
        uv_index=_text(d.get("local_uv_irradiance_index")),
        sunrise=_text(d.get("sunrise")),
        sunset=_text(d.get("sunset")),
    )


def _has_data(s: MarsSol) -> bool:
    return any(v is not None for v in (s.min_air_temp_c, s.max_air_temp_c, s.pressure_pa))


async def _fetch_sols(ctx: ToolContext, rover: str) -> list[MarsSol]:
    payload = await get_json(ctx, SVC, WEATHER_URL, params=_weather_params(rover))
    rows: list[Any] = []
    if isinstance(payload, dict):
        # REMS calls the list "soles", MEDA "sols"
        rows = payload.get("soles") or payload.get("sols") or []
    sols = [s for s in (_sol(r) for r in rows if isinstance(r, dict)) if s is not None]
    sols.sort(key=lambda s: s.sol, reverse=True)
    return sols


def _age_days(ctx: ToolContext, earth_date: str | None) -> int | None:
    if not earth_date:
        return None
    try:
        return (ctx.deps.today() - dt.date.fromisoformat(earth_date)).days
    except ValueError:
        return None


@register_tool(
    "nasa_mars_weather",
    title="Mars rover weather (Curiosity REMS, Perseverance MEDA)",
    description=(
        "Per-sol Mars surface weather from a rover, newest first: air temperature (degC), "
        "pressure (Pa), ground temperature, sky opacity, UV index, sunrise and sunset, with the "
        "Earth date and solar longitude. curiosity = REMS at Gale crater; perseverance = MEDA at "
        "Jezero crater. The public feeds lag the missions by months or more, so check "
        "latestEarthDate and daysSinceLatest. For InSight use nasa_insight_weather. "
        "Next: nasa_mars_rover_positions or nasa_mars_map."
    ),
    input_model=WeatherInput,
    output_model=WeatherOutput,
    surface=SVC,
    endpoints=[f"{WEATHER_URL}?feed=weather&category={{msl|mars2020}}&feedtype=json"],
)
async def nasa_mars_weather(args: WeatherInput, ctx: ToolContext) -> WeatherOutput:
    info = ROVER_INFO[args.rover]
    sols = await _fetch_sols(ctx, args.rover)
    latest = sols[0] if sols else None
    kept = [s for s in sols if _has_data(s)] if args.skip_empty else sols
    page, more = page_slice(kept, args.offset, args.limit)
    age = _age_days(ctx, latest.earth_date if latest else None)
    extra = []
    if age is not None and age > 30:
        extra.append(
            f"The newest {info['instrument']} sol is {age} days old: the feed is not current."
        )
    return WeatherOutput(
        rover=args.rover,
        instrument=info["instrument"],
        site=info["site"],
        latest_sol=latest.sol if latest else None,
        latest_earth_date=latest.earth_date if latest else None,
        days_since_latest=age,
        sols=page,
        page=Page(
            total=len(kept),
            returned=len(page),
            offset=args.offset,
            limit=args.limit,
            truncated=more,
            next_offset=args.offset + len(page) if more else None,
            truncated_reason="limit" if more else None,
        ),
        notes=notes(ctx, SVC, *extra),
        next_steps=[
            f"nasa_mars_rover_positions(rovers=['{args.rover}'])",
            "nasa_mars_map() for a GeoLibre web map with this weather",
        ],
        source=source(ctx, SVC),
    )


# ----------------------------------------------------------------------------- positions


class PositionsInput(NasaInput):
    rovers: list[Rover] = Field(
        default_factory=lambda: list(ROVERS),
        min_length=1,
        max_length=2,
        description="Rovers to locate: curiosity, perseverance.",
    )


class RoverPosition(NasaOutput):
    rover: str
    name: str
    site: str
    sol: int | None = Field(None, description="Sol of the latest localized waypoint.")
    lon_deg: float = Field(description="Longitude (degrees east) as published by MMGIS.")
    lat_deg: float = Field(description="Latitude (degrees) as published by MMGIS.")
    elevation_m: float | None = Field(None, description="Elevation relative to the geoid (m).")
    total_distance_km: float | None = Field(None, description="Distance driven since landing.")
    site_drive: str | None = Field(None, description="Rover site/drive index (RMC).")


class PositionsOutput(ToolResultBase):
    rovers: list[RoverPosition]
    geojson: dict[str, Any] = Field(description="The positions as a GeoJSON FeatureCollection.")


async def _position(ctx: ToolContext, rover: str) -> RoverPosition:
    payload = await get_json(ctx, SVC, _waypoint_url(rover))
    feats = payload.get("features") if isinstance(payload, dict) else None
    if not feats:
        raise ToolError(
            "upstream_error",
            f"The {rover} waypoint feed returned no position.",
            details={"rover": rover},
        )
    p = feats[-1].get("properties") or {}
    coords = (feats[-1].get("geometry") or {}).get("coordinates") or []
    lon = to_float(p.get("lon")) if p.get("lon") is not None else to_float(coords[0])
    lat = to_float(p.get("lat")) if p.get("lat") is not None else to_float(coords[1])
    if lon is None or lat is None:
        raise ToolError(
            "upstream_error",
            f"The {rover} waypoint has no coordinates.",
            details={"rover": rover},
        )
    info = ROVER_INFO[rover]
    return RoverPosition(
        rover=rover,
        name=info["name"],
        site=info["site"],
        sol=to_int(p.get("sol")),
        lon_deg=lon,
        lat_deg=lat,
        elevation_m=to_float(p.get("elev_geoid")),
        total_distance_km=to_float(p.get("dist_km")),
        site_drive=_text(p.get("RMC")),
    )


def _point_collection(features: list[dict[str, Any]]) -> dict[str, Any]:
    return {"type": "FeatureCollection", "features": features}


def _point(pos: RoverPosition, props: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [pos.lon_deg, pos.lat_deg]},
        "properties": props,
    }


@register_tool(
    "nasa_mars_rover_positions",
    title="Mars rover positions (MMGIS)",
    description=(
        "Latest localized position of Curiosity and/or Perseverance from NASA/JPL's MMGIS rover "
        "maps: sol, longitude/latitude (degrees east/north), elevation (m, geoid) and distance "
        "driven (km), plus the same points as GeoJSON. "
        "Next: nasa_mars_weather for the weather there, or nasa_mars_map for a web map."
    ),
    input_model=PositionsInput,
    output_model=PositionsOutput,
    surface=SVC,
    endpoints=[f"{HOST}/mmgis-maps/{{MSL|M20}}/Layers/json/{{MSL|M20}}_waypoints_current.json"],
)
async def nasa_mars_rover_positions(args: PositionsInput, ctx: ToolContext) -> PositionsOutput:
    rovers = list(dict.fromkeys(args.rovers))
    positions = [await _position(ctx, r) for r in rovers]
    geo = _point_collection(
        [_point(p, {"name": p.name, "sol": p.sol, "elevation_m": p.elevation_m}) for p in positions]
    )
    return PositionsOutput(
        rovers=positions,
        geojson=geo,
        notes=notes(ctx, SVC),
        next_steps=["nasa_mars_weather(rover=...)", "nasa_mars_map(rovers=[...])"],
        source=source(ctx, SVC),
    )


# ------------------------------------------------------------------------------------ map


class MapInput(NasaInput):
    rovers: list[Rover] = Field(
        default_factory=lambda: list(ROVERS),
        min_length=1,
        max_length=2,
        description="Rovers to put on the map.",
    )
    basemap: Basemap = Field(
        "mars-basemap-v0-2",
        description="GeoLibre Mars basemap: mars-basemap-v0-2 (OpenPlanetaryMap, labelled), "
        "mars-viking-mdim21, mars-shaded-colour-mola-elevation or mars-hillshade.",
    )
    include_weather: bool = Field(True, description="Attach the latest weather to each rover.")
    include_traverse: bool = Field(
        True, description="Add Curiosity's drive path (simplified; none exists for Perseverance)."
    )
    imagery: Imagery = Field(
        "none",
        description="High-resolution orthoimage under each rover from USGS Astrogeology: "
        "hirise (newest HiRISE observation, ~0.25-0.5 m/px), ctx (orthoimage of a USGS CTX DTM product) "
        "or none. With imagery the map opens zoomed in on the first rover.",
    )
    title: str = Field(
        "Mars rovers and weather",
        min_length=1,
        max_length=80,
        pattern=r"^[^<>]+$",
        description="Project name shown in GeoLibre.",
    )


class MapLayer(NasaOutput):
    name: str
    kind: str = Field(description="points or line.")
    features: int


class MapOutput(ToolResultBase):
    project: dict[str, Any] = Field(
        description="A GeoLibre project (.geolibre.json). Save it as JSON, unchanged."
    )
    suggested_filename: str
    layers: list[MapLayer]
    rovers: list[dict[str, Any]] = Field(
        description="Per rover: position sol and the weather sol/date shown in its popup."
    )
    imagery: list[ImageryPick] = Field(
        default_factory=list, description="Orthoimages added under the rovers."
    )


def _layer(name: str, data: dict[str, Any], style: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "id": str(uuid.uuid5(UUID_NS, name)),
        "name": name,
        "type": "geojson",
        "visible": True,
        "opacity": 1,
        "metadata": {},
        "source": {"type": "geojson"},
        "geojson": data,
        "style": style,
        **extra,
    }


def _thin(coords: list[list[float]], keep: int) -> list[list[float]]:
    if len(coords) <= keep:
        return coords
    step = len(coords) / (keep - 1)
    out = [coords[round(i * step)] for i in range(keep - 1)]
    return [*out, coords[-1]]


async def _traverse(ctx: ToolContext, rover: str) -> list[list[float]]:
    payload = await get_json(ctx, SVC, TRAVERSE_URLS[rover])
    coords: list[list[float]] = []
    for f in (payload or {}).get("features") or []:
        g = f.get("geometry") or {}
        raw = g.get("coordinates") or []
        if g.get("type") == "MultiLineString":
            parts = raw
        elif g.get("type") == "LineString":
            parts = [raw]
        else:
            continue
        for part in parts:
            for c in part:
                if isinstance(c, list) and len(c) >= 2:
                    lon, lat = to_float(c[0]), to_float(c[1])
                    if lon is not None and lat is not None:
                        coords.append([round(lon, 6), round(lat, 6)])
    return _thin(coords, MAX_TRAVERSE_POINTS)


def _in_ring(lon: float, lat: float, ring: list[Any]) -> bool:
    """Ray casting; a malformed ring counts as not containing the point."""
    try:
        pts = [(float(p[0]), float(p[1])) for p in ring]
    except (TypeError, ValueError, IndexError):
        return False
    inside = False
    for (xi, yi), (xj, yj) in zip(pts, pts[-1:] + pts[:-1], strict=True):
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
    return inside


def _covers(geometry: dict[str, Any] | None, lon: float, lat: float) -> bool:
    """Point in the outer ring of a GeoJSON Polygon/MultiPolygon footprint."""
    g = geometry or {}
    polys = g.get("coordinates") or []
    if g.get("type") == "Polygon":
        polys = [polys]
    elif g.get("type") != "MultiPolygon":
        return False
    return any(p and _in_ring(lon, lat, p[0]) for p in polys)


class ImageryPick(NasaOutput):
    kind: str
    collection: str
    item_id: str
    url: str = Field(description="Cloud Optimized GeoTIFF URL.")
    item_datetime: str | None = Field(
        None, description="STAC item datetime (HiRISE: acquisition; CTX DTMs: product date)."
    )
    gsd_m: float | None = Field(
        None, description="Item ground sample distance (m/px); for CTX DTM items, the DEM's."
    )


async def _imagery(ctx: ToolContext, kind: str, lon: float, lat: float) -> ImageryPick | None:
    """Newest product of ``kind`` whose footprint contains the point (STAC items are newest
    first; ``bbox`` only pre-filters, the footprint polygon decides)."""
    collection, asset, _ = IMAGERY[kind]
    d = 0.002
    params = {"bbox": f"{lon - d:.4f},{lat - d:.4f},{lon + d:.4f},{lat + d:.4f}", "limit": "20"}
    payload = await get_json(ctx, SVC, STAC_URL.format(collection=collection), params=params)
    for f in (payload or {}).get("features") or []:
        href = ((f.get("assets") or {}).get(asset) or {}).get("href")
        if not href or not _covers(f.get("geometry"), lon, lat):
            continue
        props = f.get("properties") or {}
        return ImageryPick(
            kind=kind,
            collection=collection,
            item_id=str(f.get("id", "")),
            url=str(href),
            item_datetime=props.get("datetime"),
            gsd_m=to_float(props.get("gsd")),
        )
    return None


def _cog_layer(name: str, url: str) -> dict[str, Any]:
    """A GeoLibre ``cog`` layer (shape of geolibre.project.cog_layer, GeoLibre 3.11)."""
    lid = str(uuid.uuid5(UUID_NS, name))
    return {
        "id": lid,
        "name": name,
        "type": "cog",
        "visible": True,
        "opacity": 1,
        "metadata": {
            "customLayerType": "raster",
            "externalDeckLayer": True,
            "externalNativeLayer": True,
            "identifiable": False,
            "nativeLayerIds": [lid],
            "panelCollapsed": True,
            "rasterOverlayMode": "interleaved",
            "rasterSource": "url",
            "rasterState": {},
            "sourceIds": [],
            "sourceKind": "maplibre-gl-raster",
        },
        "source": {"type": "raster", "url": url},
        "sourcePath": url,
    }


POPUP_FIELDS = [
    {"field": "position_sol", "label": "Position sol"},
    {"field": "instrument", "label": "Weather instrument"},
    {"field": "weather_sol", "label": "Weather sol"},
    {"field": "weather_date", "label": "Weather date (Earth)"},
    {"field": "min_air_temp_c", "label": "Min air temp", "kind": "number",
     "format": {"suffix": " °C"}},
    {"field": "max_air_temp_c", "label": "Max air temp", "kind": "number",
     "format": {"suffix": " °C"}},
    {"field": "pressure_pa", "label": "Pressure", "kind": "number", "format": {"suffix": " Pa"}},
    {"field": "elevation_m", "label": "Elevation (geoid)", "kind": "number",
     "format": {"suffix": " m"}},
    {"field": "total_distance_km", "label": "Driven", "kind": "number",
     "format": {"suffix": " km"}},
]  # fmt: skip


@register_tool(
    "nasa_mars_map",
    title="Mars web map (GeoLibre project)",
    description=(
        "Build a GeoLibre web map of Mars (https://geolibre.app): a Mars basemap and globe, the "
        "rovers' current positions with their latest weather in click popups, Curiosity's "
        "drive path and optionally a HiRISE or CTX orthoimage under each rover (USGS "
        "Astrogeology). Returns the project document; it writes no file. Weather and position "
        "dates differ and both are shown. "
        "Next: save `project` as <name>.geolibre.json and open it in GeoLibre, or pass it to "
        "geolibre-mcp export_html for a standalone page."
    ),
    input_model=MapInput,
    output_model=MapOutput,
    surface=SVC,
    endpoints=[
        f"{HOST}/mmgis-maps/{{MSL|M20}}/Layers/json/{{MSL|M20}}_waypoints_current.json",
        f"{WEATHER_URL}?feed=weather&category={{msl|mars2020}}&feedtype=json",
        TRAVERSE_URLS["curiosity"],
        STAC_URL.format(
            collection="{mro_hirise_uncontrolled_observations|mro_ctx_controlled_usgs_dtms}"
        ),
    ],
)
async def nasa_mars_map(args: MapInput, ctx: ToolContext) -> MapOutput:
    rovers = list(dict.fromkeys(args.rovers))
    features: list[dict[str, Any]] = []
    summary: list[dict[str, Any]] = []
    extra_notes: list[str] = []
    positions: list[RoverPosition] = []
    for rover in rovers:
        pos = await _position(ctx, rover)
        positions.append(pos)
        props: dict[str, Any] = {
            "name": pos.name,
            "position_sol": pos.sol,
            "elevation_m": pos.elevation_m,
            "total_distance_km": pos.total_distance_km,
        }
        row: dict[str, Any] = {"rover": rover, "positionSol": pos.sol}
        if args.include_weather:
            latest = next((s for s in await _fetch_sols(ctx, rover) if _has_data(s)), None)
            if latest:
                props.update(
                    instrument=ROVER_INFO[rover]["instrument"],
                    weather_sol=latest.sol,
                    weather_date=latest.earth_date,
                    min_air_temp_c=latest.min_air_temp_c,
                    max_air_temp_c=latest.max_air_temp_c,
                    pressure_pa=latest.pressure_pa,
                )
                row.update(weatherSol=latest.sol, weatherDate=latest.earth_date)
                age = _age_days(ctx, latest.earth_date)
                if age is not None and age > 30:
                    extra_notes.append(
                        f"{pos.name}: the newest weather ({latest.earth_date}) is {age} days "
                        f"older than today; its position is from sol {pos.sol}."
                    )
            else:
                extra_notes.append(f"{pos.name}: the weather feed had no usable sol.")
        features.append(_point(pos, {k: v for k, v in props.items() if v is not None}))
        summary.append(row)

    layers: list[dict[str, Any]] = []
    out_layers: list[MapLayer] = []
    picks: list[ImageryPick] = []
    focus: RoverPosition | None = None
    if args.imagery != "none":
        for pos in positions:
            pick = await _imagery(ctx, args.imagery, pos.lon_deg, pos.lat_deg)
            if pick is None:
                extra_notes.append(f"{pos.name}: no {args.imagery} orthoimage covers its position.")
                continue
            picks.append(pick)
            focus = focus or pos
            name = f"{IMAGERY_LABEL[args.imagery]} {pick.item_id}"
            layers.append(_cog_layer(name, pick.url))
            out_layers.append(MapLayer(name=name, kind="image", features=1))
        if picks:
            extra_notes.append(IMAGERY_CAVEAT[args.imagery])
    if args.include_traverse and "curiosity" in rovers:
        line = await _traverse(ctx, "curiosity")
        if len(line) >= 2:
            layers.append(
                _layer(
                    "Curiosity traverse",
                    _point_collection(
                        [
                            {
                                "type": "Feature",
                                "geometry": {"type": "LineString", "coordinates": line},
                                "properties": {"name": "Curiosity traverse (simplified)"},
                            }
                        ]
                    ),
                    {"strokeColor": "#f59e0b", "strokeWidth": 2},
                )
            )
            out_layers.append(MapLayer(name="Curiosity traverse", kind="line", features=1))
            extra_notes.append(
                f"Curiosity's traverse is thinned to {len(line)} vertices for display."
            )
    rover_layer_name = "Rovers (latest weather)" if args.include_weather else "Rovers"
    layers.append(
        _layer(
            rover_layer_name,
            _point_collection(features),
            {"fillColor": "#22d3ee", "strokeColor": "#0e7490", "circleRadius": 7},
            popup={"titleField": "name", "fields": POPUP_FIELDS},
        )
    )
    out_layers.append(MapLayer(name=rover_layer_name, kind="points", features=len(features)))

    if focus is not None:
        center = [round(focus.lon_deg, 5), round(focus.lat_deg, 5)]
        zoom = IMAGERY[args.imagery][2]
    else:
        lons = [p.lon_deg for p in positions]
        lats = [p.lat_deg for p in positions]
        center = [round(sum(lons) / len(lons), 4), round(sum(lats) / len(lats), 4)]
        zoom = 1.6 if len(positions) > 1 else 5
    project: dict[str, Any] = {
        "version": "0.2.0",
        "name": args.title,
        "mapView": {"center": center, "zoom": zoom, "bearing": 0, "pitch": 0},
        "basemapStyleUrl": GEOLIBRE_BASEMAP + args.basemap,
        "basemapVisible": True,
        "basemapOpacity": 1,
        "styles": {},
        "preferences": {"map": {"ellipsoidId": "mars", "projection": "globe"}},
        "layers": layers,
        "metadata": {
            "generator": "nasa-mcp nasa_mars_map",
            "attribution": MAP_ATTRIBUTION,
        },
    }
    return MapOutput(
        project=project,
        suggested_filename="mars-rovers.geolibre.json",
        layers=out_layers,
        rovers=summary,
        imagery=picks,
        notes=notes(
            ctx,
            SVC,
            *extra_notes,
            "In GeoLibre, switch on the Identify tool (Layers panel) and click a rover to "
            "see its popup.",
        ),
        next_steps=[
            "Save `project` as mars-rovers.geolibre.json (JSON, unchanged)",
            "Open it at https://web.geolibre.app (Project > Open) or in GeoLibre Desktop",
            "geolibre-mcp export_html(path='mars-rovers.geolibre.json', out_path='mars.html')",
        ],
        source=source(ctx, SVC),
    )
