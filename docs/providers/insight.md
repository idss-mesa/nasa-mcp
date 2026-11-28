---
title: "InSight Mars weather"
description: "How nasa-mcp serves the frozen InSight Mars weather feed from api.nasa.gov: sols 675-681 (October 2020), units, quota and citation."
type: Reference
tags:
  - insight
  - mars
  - weather
  - api-key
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
  - id: insight-docs
    resource: "https://api.nasa.gov/assets/insight/InSight%20Weather%20API%20Documentation.pdf"
    title: "InSight Weather API documentation"
    author: "team:nasa-jpl"
status: stable
stale_after: "2027-05-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# InSight Mars weather (`insight`)

Per-sol temperature, wind and pressure from the InSight lander at Elysium Planitia. **This is a
frozen archive:** the feed still returns sols 675-681 (first UTC 2020-10-19) and has not updated
since; the mission ended in December 2022. Every result says so (`frozen: true` and a note).

## Endpoint

`https://api.nasa.gov/insight_weather/?feedtype=json&ver=1.0`.

## Key use

**Yes.** The call spends api.nasa.gov quota (`NASA_MCP_NASA__API_KEY` or DEMO_KEY). Because the
data never change, the response is cached for a day (`static`), so repeated calls cost nothing.

## Tools

| Tool | What it returns |
| --- | --- |
| `nasa_insight_weather` | per sol: air temperature (degC), horizontal wind speed (m/s), pressure (Pa), each with mean, count, min and max; the prevailing wind direction; UTC span and season |

Inputs and result fields: [Tool reference](../tools/reference.md).

## Quirks handled

* Top-level keys are the sol numbers plus `sol_keys` and `validity_checks`; the server returns a
  list of sols.
* The documentation itself says "significant missing data"; absent sensors are `null`.
* Units are from the InSight API documentation linked by api.nasa.gov.

## Citation

`source.citation`:

> NASA/JPL-Caltech/Cornell/CAB, InSight Mars Weather Service.
