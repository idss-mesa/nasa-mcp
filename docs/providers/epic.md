---
title: "EPIC Earth imagery"
description: "How nasa-mcp uses the EPIC (DSCOVR) API on epic.gsfc.nasa.gov without a key: collections, dates, archive image URLs and citation."
type: Reference
tags:
  - epic
  - dscovr
  - earth
  - images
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
  - id: epic-docs
    resource: "https://epic.gsfc.nasa.gov/about/api"
    title: "EPIC API documentation"
    author: "team:nasa-epic"
status: stable
stale_after: "2027-05-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# EPIC Earth imagery (`epic`)

Full-disc images of Earth's sunlit side from the Earth Polychromatic Imaging Camera on DSCOVR at
the Sun-Earth L1 point, since June 2015: natural and enhanced colour, plus aerosol and cloud
products.

## Endpoint

`https://epic.gsfc.nasa.gov/api/{collection}`, `.../{collection}/date/{date}`,
`.../{collection}/available`, and archive images under
`https://epic.gsfc.nasa.gov/archive/{collection}/{YYYY}/{MM}/{DD}/{png|jpg|thumbs}/{image}.{png|jpg}`.
The same API is mirrored at `api.nasa.gov/EPIC`, but that route spends quota; the EPIC team's own
host needs no key (RESEARCH.md §5).

## Key use

None. This service is called on its own host; it does not spend api.nasa.gov quota.

## Tools

| Tool | What it returns |
| --- | --- |
| `nasa_epic_images` | images for one day (default the latest): acquisition time, centre latitude/longitude, DSCOVR distance, PNG, JPG and thumbnail URLs |
| `nasa_epic_available_dates` | days with imagery in a collection, optionally for one year (default the latest 100), with the first and last day |

Inputs and result fields: [Tool reference](../tools/reference.md).

## Quirks handled

* A bad or out-of-range date answers HTTP 200 `[]`; the server returns no images with a note
  pointing to `nasa_epic_available_dates`.
* `nasa_epic_available_dates` reads `/available` (every imaged day, oldest first) and reports the
  first and last day; gaps are days DSCOVR did not image.
* Archive URLs are built from the image name and its date; thumbnails use `.jpg`. Example sizes:
  PNG 3.4 MB, JPG 256 KB, thumbnail 7 KB. The server returns URLs only.
* The enhanced collection lags natural by about two days.
* A past day is cached 7 days (`archive`); the latest day, 1 hour.

## Citation

`source.citation`:

> NASA EPIC Team, DSCOVR Earth Polychromatic Imaging Camera (https://epic.gsfc.nasa.gov/).
