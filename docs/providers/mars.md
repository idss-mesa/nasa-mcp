---
title: "Mars rover weather, positions, imagery and map"
description: "How nasa-mcp serves Curiosity REMS and Perseverance MEDA weather, MMGIS rover positions and HiRISE/CTX imagery, and builds a GeoLibre web map of Mars from them."
type: Reference
tags:
  - mars
  - weather
  - rovers
  - imagery
  - geolibre
  - web-map
  - service
generated:
  by: "claude/opus-5.5"
  at: "2026-11-28T00:00:00Z"
sources:
  - id: research
    resource: "RESEARCH.md"
    title: "nasa-mcp research notes (upstream services, 2026-11-27/28)"
    author: "team:nasa-mcp"
  - id: catalog
    resource: "src/nasa_mcp/providers/catalog.py"
    title: "nasa-mcp service catalogue"
    author: "team:nasa-mcp"
  - id: usgs-stac
    resource: "https://stac.astrogeology.usgs.gov/docs/"
    title: "USGS Astrogeology analysis-ready data (STAC) documentation"
    author: "org:usgs-astrogeology"
  - id: geolibre-project-format
    resource: "https://github.com/opengeos/GeoLibre/blob/main/docs/project-format.md"
    title: "GeoLibre project format"
    author: "org:opengeos"
status: stable
stale_after: "2027-05-28T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# Mars rover weather, positions, imagery and map (`mars`)

Surface weather from the two working rovers, where they are now, high-resolution orbital
imagery under them, and a [GeoLibre](https://geolibre.app) web map that puts it all on a Mars
globe. All keyless. For the InSight lander's frozen archive, see [InSight](insight.md).

## Endpoints

| Feed | URL | Notes (probed 2026-11-28) |
| --- | --- | --- |
| Curiosity REMS weather | `https://mars.nasa.gov/rss/api/?feed=weather&category=msl&feedtype=json&ver=1.0` | 4,745 sols, newest first, about 1.7 MB; every value a string; gaps are `"--"`. Newest sol 4995 (2026-08-25). |
| Perseverance MEDA weather | same, `category=mars2020` | seven sols, oldest first; numbers are numbers; ends at sol 1133 (2024-04-27). |
| Rover positions | `https://mars.nasa.gov/mmgis-maps/{MSL,M20}/Layers/json/{MSL,M20}_waypoints_current.json` | one GeoJSON point per rover: sol, lon/lat, geoid elevation, distance driven. |
| Curiosity traverse | `https://mars.nasa.gov/mmgis-maps/MSL/Layers/json/MSL_traverse.json` | 1.4 MB MultiLineString; the Perseverance traverse file answered 403. |
| HiRISE / CTX imagery | `https://stac.astrogeology.usgs.gov/api/collections/{id}/items?bbox=...` | USGS Astrogeology STAC, newest first; assets are Cloud Optimized GeoTIFFs on S3 (CC0-1.0). |

## Key use

None. The api.nasa.gov key is never sent to these hosts.

## Tools

| Tool | What it returns |
| --- | --- |
| `nasa_mars_weather` | per sol, newest first: air temperature min/max (degC), pressure (Pa), REMS ground temperature, sky opacity, UV index, sunrise/sunset, Earth date and solar longitude; `latestEarthDate` and `daysSinceLatest` show how far the feed lags |
| `nasa_mars_rover_positions` | each rover's latest localized waypoint (sol, lon/lat, geoid elevation, km driven) and the same points as GeoJSON |
| `nasa_mars_map` | a GeoLibre project document: Mars basemap and ellipsoid, rover points with their latest weather in popups, Curiosity's traverse (thinned to 400 vertices) and, with `imagery`, a HiRISE or CTX orthoimage under each rover |

Inputs and result fields: [Tool reference](../tools/reference.md).

## The map

`nasa_mars_map` **returns** the project; it writes no file, which keeps nasa-mcp read-only.
Save `project` unchanged as `mars-rovers.geolibre.json`, then either:

* open it in GeoLibre (web app: **Project → Open**, or GeoLibre Desktop), or
* hand it to the GeoLibre MCP server (`pip install "geolibre[mcp]"`, `geolibre-mcp`) and call
  `export_html` for a standalone page that embeds the hosted GeoLibre viewer.

The project sets `basemapStyleUrl` to `geolibre://basemap/<id>` (one of GeoLibre's Mars
basemaps: `mars-basemap-v0-2` from OpenPlanetaryMap, the default; `mars-viking-mdim21`;
`mars-shaded-colour-mola-elevation`; `mars-hillshade`) and `preferences.map.ellipsoidId` to
`mars`, so distances and the scale bar use the Mars radius. In GeoLibre, switch on the
**Identify** tool in the Layers panel and click a rover to see its popup.

With `imagery="hirise"` the map opens zoomed in (zoom 15) on the first rover that has
coverage; `imagery="ctx"` opens at zoom 12. GeoLibre draws the COGs in their IAU Mars
projections without any server.

Tested on 2026-11-28 with geolibre 3.11.0: geolibre-mcp `describe_project` and `export_html`
accept these projects unchanged, and the exported pages (hosted viewer) drew the Mars globe,
the popups, HiRISE under both rovers and CTX under Perseverance with no diagnostics. Not tested:
geolibre-mcp's in-chat `show_map` preview in an MCP Apps host; GeoLibre's docs say that preview
places only EPSG:4326 and EPSG:3857 COGs, so expect the imagery to be listed there rather than
drawn. The `cog` layer copies the shape GeoLibre 3.11's own `cog_layer` writes, including its
internal metadata, and may need updating with later GeoLibre versions.

### Limits

* **3D terrain is not available yet.** GeoLibre's `terrainSource` accepts a COG DEM only when
  the GeoTIFF has an EPSG code; the USGS Mars DTMs use an IAU Mars CRS, so GeoLibre refuses
  them ("COG terrain requires a GeoTIFF with a supported EPSG projection"). Tilting the map
  still works, but the surface stays flat.
* The rover positions and the weather are from different sols, often months apart. Popups show
  both the position sol and the weather date, and the result notes the gap.

## Quirks handled

* REMS calls its list `soles`, MEDA `sols`; both are sorted newest first by sol number.
* `"--"` becomes `null`; `skip_empty` (default true) drops sols with no temperature and no
  pressure.
* REMS gives temperatures without a unit label; the values (for example -71 to -5) and NASA's
  weather pages are degC. Pressure is in pascals per the feed's own description.
* HiRISE observations are not photogrammetrically controlled (USGS says they "will not
  co-register with controlled data products"); the map result says so. CTX orthoimages come
  from DTMs controlled to MOLA. For CTX items, `gsdM` is the DEM's resolution and
  `itemDatetime` is the product date.
* STAC `bbox` only pre-filters; the footprint polygon decides whether an image covers a rover.
* The server returns COG URLs and never downloads imagery.

## Citation

`source.citation`:

> NASA/JPL-Caltech; REMS weather courtesy of Centro de Astrobiologia (CSIC-INTA); MEDA weather
> from the Mars 2020 MEDA team; rover positions from NASA/JPL MMGIS
> (https://mars.nasa.gov/maps/). Imagery: HiRISE NASA/JPL/University of Arizona, CTX
> NASA/JPL/MSSS, as USGS Astrogeology analysis-ready data (https://doi.org/10.5066/P944DLP8,
> https://doi.org/10.5066/P9JKVWR3; CC0-1.0).

Centro de Astrobiologia states the REMS feed is "intended for outreach purposes only"; every
result carries that note. For science use the PDS archives.
