---
title: "JPL SSD / CNEOS"
description: "How nasa-mcp uses the JPL Solar System Dynamics and CNEOS APIs: close approaches, fireballs, Sentry, Scout, NHATS and SBDB."
type: Reference
tags:
  - ssd
  - cneos
  - asteroids
  - comets
  - jpl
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
  - id: ssd-docs
    resource: "https://ssd-api.jpl.nasa.gov/"
    title: "JPL SSD/CNEOS API documentation"
    author: "team:nasa-jpl"
status: stable
stale_after: "2027-05-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# JPL SSD / CNEOS (`ssd`)

JPL's small-body APIs: close approaches (CAD), fireballs detected by US government sensors, Sentry
impact-risk monitoring, Scout assessments of unconfirmed NEO candidates, NHATS human-accessible
targets and the Small-Body Database. They are the keyless way to answer most asteroid questions.

## Endpoint

`https://ssd-api.jpl.nasa.gov/{cad,fireball,sentry,scout,nhats,sbdb}.api` (RESEARCH.md §12).

## Key use

None. This service is called on its own host; it does not spend api.nasa.gov quota. Local politeness: 1 request/s, 1 in flight.

## Tools

| Tool | What it returns |
| --- | --- |
| `nasa_ssd_close_approaches` | close approaches to Earth or another body (default the next 60 days within 0.05 au): designation, TDB time, distance in au, lunar distances and km, relative velocity, H |
| `nasa_ssd_fireballs` | fireball events, newest first: peak time, radiated energy (J), impact energy (kt), location, altitude, velocity |
| `nasa_ssd_sentry` | the Sentry risk table, or one object's virtual impactors, or the date it was removed |
| `nasa_ssd_scout` | Scout scores for objects on the NEO Confirmation Page, or one object |
| `nasa_ssd_nhats` | NHATS targets within a delta-v and duration budget, or one object's trajectory summary |
| `nasa_ssd_sbdb_lookup` | one asteroid or comet: SPK-ID, orbit class, NEO/PHA flags, orbital elements with units, MOID, physical parameters and optional close approaches |

Inputs and result fields: [Tool reference](../tools/reference.md).

## Quirks handled

* JPL **rejects unknown parameters** with HTTP 400, so only documented parameters are sent.
* Responses are columnar (`fields` plus `data` rows) with **every value as a string**; the server
  zips them into objects and converts numbers.
* `signature.version` is checked against the major version each parser was written for; an
  incompatible change is reported as `upstream_error` (drift) instead of being mis-parsed.
* SBDB "not found" is **HTTP 200** with a message -> `not_found`; an ambiguous name is **HTTP 300**
  with a candidate list -> `invalid_argument` carrying the list.
* Sentry answers HTTP 200 with `removed` for objects taken off the table (Apophis, removed
  2021-02-21) -> `removedOn`.
* Unfiltered NHATS (2.6 MB) and Sentry (0.6 MB) are filtered and capped.
* **Scout is never cached** (candidates change hourly); SBDB and NHATS are cached 1 day.

## Citation

`source.citation`:

> NASA/JPL Solar System Dynamics Group and Center for Near-Earth Object Studies (https://ssd.jpl.nasa.gov/, https://cneos.jpl.nasa.gov/).
