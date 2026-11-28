---
title: "NASA TechTransfer"
description: "How nasa-mcp searches NASA TechTransfer on technology.nasa.gov because the api.nasa.gov route redirects: categories, rows, citation."
type: Reference
tags:
  - techtransfer
  - patents
  - software
  - spinoff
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
  - id: techtransfer-docs
    resource: "https://technology.nasa.gov/api/"
    title: "NASA TechTransfer API"
    author: "team:nasa"
status: stable
stale_after: "2027-05-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# NASA TechTransfer (`techtransfer`)

NASA's Technology Transfer portfolio: patents available to license, issued patents, free NASA
software and Spinoff stories.

## Endpoint

`https://technology.nasa.gov/api/query/{category}/{term}`. The api.nasa.gov `/techtransfer` route
answered 302 to the documentation page and dropped the query on 2026-11-27 (RESEARCH.md §7).

## Key use

None. This service is called on its own host; it does not spend api.nasa.gov quota.

## Tools

| Tool | What it returns |
| --- | --- |
| `nasa_techtransfer_search` | matches for one term in `patent`, `patent_issued`, `software` or `spinoff`: case number, title, plain-text description, category, NASA center and (software) release type and URL, by relevance |

Inputs and result fields: [Tool reference](../tools/reference.md).

## Quirks handled

* Every match comes back at once (for example 211 rows and 198 KB for spinoff "water") despite
  the `perpage: 10` field; the server pages locally with `offset`/`limit`.
* Rows are 13-element positional arrays; the server maps them to named fields (case number, title,
  description, category, center, image URL, score; release type and URL for software). The
  meaning of some patent positions (6-8, 11) is not determined and they are not returned.
* Titles and descriptions carry `<span class="highlight">` HTML; it is stripped.
* The search term is limited to letters, digits, spaces, dots and hyphens.
* Results are cached 1 day (`static`).

## Citation

`source.citation`:

> NASA Technology Transfer Program (https://technology.nasa.gov/).
