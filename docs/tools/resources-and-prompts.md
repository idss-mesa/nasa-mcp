---
title: "Resources and prompts"
description: "The nasa:// guides and service reference, the two resource templates, and the three task prompts nasa-mcp offers."
type: Reference
tags:
  - resources
  - prompts
generated:
  by: "claude/opus-5.5"
  at: "2026-11-27T00:00:00Z"
sources:
  - id: design
    resource: "DESIGN.md"
    title: "nasa-mcp design"
    author: "team:nasa-mcp"
status: stable
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# Resources and prompts

## Static resources

| URI | Content |
| --- | --- |
| `nasa://guide/overview` | the services, their tools, key use and conventions |
| `nasa://guide/api-key` | setting `NASA_MCP_NASA__API_KEY`, DEMO_KEY limits, the HTTP-mode rule, redaction |
| `nasa://guide/rate-limits` | api.nasa.gov quotas, local politeness limits, retries and cache classes |
| `nasa://guide/citing` | NASA media guidelines and per-service citation exceptions |
| `nasa://reference/services` | every service with hosts, key use, docs URL, citation and caveats (JSON) |

## Templates

| URI template | Equivalent call |
| --- | --- |
| `nasa://apod/{date}` | `nasa_apod_get(date)` |
| `nasa://neo/{asteroid_id}` | `nasa_neo_lookup(asteroid_id)` (spends api.nasa.gov quota) |

An unknown URI is a JSON-RPC `-32602` error with `data = {"code": "not_found", "didYouMean": [...]}`.

## Prompts

| Prompt | Arguments | What it asks the agent to do |
| --- | --- | --- |
| `nasa_asteroid_watch` | `start_date` | NeoWs feed for one week with miss distances and sizes, Sentry status for hazardous objects, a cross-check with JPL close approaches |
| `nasa_exoplanet_profile` | `planet` | parameters with units from the Exoplanet Archive, NASA imagery (marking illustrations), a comparison with Earth and the Solar System, the archive credit |
| `nasa_space_weather_briefing` | `days` (optional, 1-30, default 7) | DONKI notifications plus flares, CMEs and geomagnetic storms, summarised in plain language with event links |

Arguments are validated (date format, ranges, allowed characters); invalid ones are errors.
