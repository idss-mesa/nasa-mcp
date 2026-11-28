---
title: "GIBS Earth imagery"
description: "How nasa-mcp lists GIBS imagery layers from the WMTS capabilities and builds WMS snapshot and Worldview URLs offline; citation."
type: Reference
tags:
  - gibs
  - earth
  - imagery
  - wmts
  - wms
  - service
generated:
  by: "claude/opus-5.5"
  at: "2026-11-27T00:00:00Z"
sources:
  - id: design
    resource: "DESIGN.md"
    title: "nasa-mcp design"
    author: "team:nasa-mcp"
  - id: research
    resource: "RESEARCH.md"
    title: "nasa-mcp research notes (upstream services, 2026-11-27)"
    author: "team:nasa-mcp"
  - id: catalog
    resource: "src/nasa_mcp/providers/catalog.py"
    title: "nasa-mcp service catalogue"
    author: "team:nasa-mcp"
  - id: gibs-docs
    resource: "https://nasa-gibs.github.io/gibs-api-docs/"
    title: "GIBS API documentation"
    author: "team:nasa-gibs"
status: stable
stale_after: "2027-05-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# GIBS Earth imagery (`gibs`)

NASA's Global Imagery Browse Services: near-real-time and historical Earth imagery layers (MODIS,
VIIRS, Landsat/HLS, AIRS, sea ice, aerosol, fires and more) as WMTS and WMS.

## Endpoint

`https://gibs.earthdata.nasa.gov/wmts/{projection}/best/1.0.0/WMTSCapabilities.xml` for the layer
list, and `https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi` for snapshot URLs
(RESEARCH.md §9).

## Key use

None. This service is called on its own host; it does not spend api.nasa.gov quota.

## Tools

| Tool | What it returns |
| --- | --- |
| `nasa_gibs_list_layers` | layers in one projection (`epsg4326`, `epsg3857`, `epsg3413`, `epsg3031`) matching search words: id, title, formats, resolution, default date, date ranges, WMTS tile URL template |
| `nasa_gibs_snapshot_url` | a WMS GetMap URL for one layer, date and bounding box (JPEG or PNG), plus a NASA Worldview link; built offline, no network call |

Inputs and result fields: [Tool reference](../tools/reference.md).

## Quirks handled

* The EPSG:4326 capabilities document is **5.3 MB** uncompressed with about 1,330 layers and took
  8 s. It is parsed once with `defusedxml` and cached for a day (`static`) as a compact layer
  list.
* Snapshot URLs are built offline; the image is fetched by the user's client. The server never
  downloads imagery.
* WMS 1.3.0 with EPSG:4326 takes the BBOX as lat,lon (`minLat,minLon,maxLat,maxLon`); the server
  converts your west/south/east/north box. (This follows the OGC axis order; it was checked by
  image size only.)
* An unknown layer in WMS answers **HTTP 200** with a `ServiceExceptionReport`; check the layer
  id with `nasa_gibs_list_layers` first.
* The default date is yesterday (UTC); many layers have no imagery for today yet.

## Citation

`source.citation`:

> We acknowledge the use of imagery provided by services from NASA's Global Imagery Browse Services (GIBS), part of NASA's Earth Science Data and Information System (ESDIS).
