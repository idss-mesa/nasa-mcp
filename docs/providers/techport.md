---
title: "NASA TechPort"
description: "How nasa-mcp reads NASA TechPort technology projects: recently updated project ids and project details, size guards and citation."
type: Reference
tags:
  - techport
  - technology
  - projects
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
  - id: techport-docs
    resource: "https://techport.nasa.gov/help/api"
    title: "TechPort API"
    author: "team:nasa"
status: stable
stale_after: "2027-05-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# NASA TechPort (`techport`)

NASA-funded technology projects with status, organizations, technology readiness levels and outcomes.

## Endpoint

`https://techport.nasa.gov/api/projects?updatedSince=...` and `.../projects/{id}` (RESEARCH.md
§16). Reads need no authentication, although the OpenAPI spec declares a bearer scheme.

## Key use

None. This service is called on its own host; it does not spend api.nasa.gov quota.

## Tools

| Tool | What it returns |
| --- | --- |
| `nasa_techport_projects` | project ids updated on or after a date (default the last 7 days), newest first |
| `nasa_techport_project` | one project: title, status, dates, program, lead organization, TRL begin/current/end, taxonomy, plain-text description and benefits, page URL |

Inputs and result fields: [Tool reference](../tools/reference.md).

## Quirks handled

* `updatedSince` is always sent: omitting it returns **every project id (1.9 MB)**.
* The free-text search endpoint is not exposed in v0.1: one query returned 1.1 MB, and a wrong
  parameter name returned all 21,230 projects (116 MB).
* Unknown ids answer 404 and are reported as `not_found`.
* HTML in descriptions and benefits is stripped.
* Project details are cached 1 day (`static`).

## Citation

`source.citation`:

> NASA TechPort (https://techport.nasa.gov/).
