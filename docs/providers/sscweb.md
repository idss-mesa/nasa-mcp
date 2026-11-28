---
title: "Satellite Situation Center"
description: "How nasa-mcp uses the SSCWeb REST API: observatories, spacecraft positions in GEO/GSE/GSM coordinates, typed JSON and citation."
type: Reference
tags:
  - sscweb
  - spacecraft
  - heliophysics
  - coordinates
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
  - id: sscweb-docs
    resource: "https://sscweb.gsfc.nasa.gov/WebServices/REST/"
    title: "SSCWeb REST web services"
    author: "team:nasa-spdf"
status: stable
stale_after: "2027-05-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# Satellite Situation Center (`sscweb`)

Spacecraft positions for hundreds of observatories (327 on 2026-11-27) from the Space Physics Data Facility at Goddard.

## Endpoint

`https://sscweb.gsfc.nasa.gov/WS/sscr/2/observatories` and `.../locations/{obs}/{start},{end}/{coords}/` (RESEARCH.md §15).

## Key use

None. This service is called on its own host; it does not spend api.nasa.gov quota. Local politeness: 1 request/s, 1 in flight.

## Tools

| Tool | What it returns |
| --- | --- |
| `nasa_ssc_observatories` | spacecraft whose positions SSCWeb can compute: id, name, resolution and time span; filter by text or a day with data |
| `nasa_ssc_locations` | positions of up to 5 spacecraft over at most 2 days in `geo`, `gm`, `gse`, `gsm`, `sm`, `geitod` or `geij2000`: X/Y/Z (km), latitude, longitude, radial distance, thinned to `max_points` |

Inputs and result fields: [Tool reference](../tools/reference.md).

## Quirks handled

* `Accept: application/json` is always sent; without it the service answers XML.
* The JSON is **Jackson type-tagged**: every object is `["java.class.Name", {...}]` and every
  list `["java.util.ArrayList", [...]]`. The server removes the tags recursively before parsing.
* An invalid spacecraft answers **HTTP 200** with `Result.StatusCode: "ERROR"` and a
  `StatusSubCode` (`INVALID_SATELLITE`); the server reports `invalid_argument` with the status text
  and `details.status`.
* Times are sent as basic ISO 8601 (`20261127T000000Z`); samples are 1-minute for the ISS, so the
  server thins them evenly to `max_points`.
* The observatory list is cached 1 day (`static`).

## Citation

`source.citation`:

> NASA Satellite Situation Center (SSCWeb), Space Physics Data Facility, Goddard Space Flight Center (https://sscweb.gsfc.nasa.gov/).
