---
title: "EONET natural events"
description: "How nasa-mcp queries EONET v3 natural events: the category enum, mandatory limits, geometry options, quirks and citation."
type: Reference
tags:
  - eonet
  - natural-events
  - wildfires
  - storms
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
  - id: eonet-docs
    resource: "https://eonet.gsfc.nasa.gov/docs/v3"
    title: "EONET v3 documentation"
    author: "team:nasa"
status: stable
stale_after: "2027-05-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# EONET natural events (`eonet`)

NASA's Earth Observatory Natural Event Tracker: curated natural events (wildfires, severe storms,
volcanoes, sea and lake ice, floods, dust and haze, and more) with dates, sources and geometry.

## Endpoint

`https://eonet.gsfc.nasa.gov/api/v3/events` and `.../categories` (RESEARCH.md §10).

## Key use

None. This service is called on its own host; it does not spend api.nasa.gov quota.

## Tools

| Tool | What it returns |
| --- | --- |
| `nasa_eonet_events` | events filtered by category, status, the last N days, a date range, a bounding box or source ids, with dates, sources and the last (or every, or no) geometry |
| `nasa_eonet_categories` | the 13 category ids, titles and descriptions |

Inputs and result fields: [Tool reference](../tools/reference.md).

## Quirks handled

* **An unknown category or a malformed date is silently ignored** and the service returns every
  event: 7,260 events, 5 MB, 17 s on 2026-11-27. The category is therefore an **enum** of the 13
  ids (`drought`, `dustHaze`, `earthquakes`, `floods`, `landslides`, `manmade`, `seaLakeIce`,
  `severeStorms`, `snow`, `tempExtremes`, `volcanoes`, `waterColor`, `wildfires`), dates are
  validated, and `limit` is always sent.
* The Content-Type is sometimes `application/rss+xml` for a JSON body; the body is parsed as JSON
  regardless.
* `geometry: last` (default) keeps only the most recent point or polygon per event; `all` can be
  large.
* Categories are cached 1 day (`static`).

Next step: `nasa_gibs_snapshot_url` shows an event on satellite imagery for its date and box.

## Citation

`source.citation`:

> NASA Earth Observatory Natural Event Tracker (EONET) v3 (https://eonet.gsfc.nasa.gov/).
