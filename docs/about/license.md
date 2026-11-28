---
title: "Licence and data terms"
description: "nasa-mcp code is MIT and the documentation CC BY 4.0; data returned by the server stay under NASA's and each source's terms."
type: Reference
tags:
  - license
  - terms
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
  - id: nasa-media
    resource: "https://www.nasa.gov/nasa-brand-center/images-and-media/"
    title: "NASA Images and Media Usage Guidelines"
    author: "team:nasa"
status: stable
stale_after: "2027-11-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# Licence and data terms

* **Code:** MIT (see `LICENSE`); SPDX lines on every source file. Modules and scripts adapted from
  idss-mesa/neon-mcp (MIT), by way of weather-station-mcp, are credited in `NOTICE`.
* **Documentation:** CC BY 4.0.
* **Data returned by the server are not covered by the MIT licence.** nasa-mcp is not endorsed by
  or affiliated with NASA.
    * **NASA material** is generally not copyrighted in the United States; credit NASA, do not use
      NASA insignia and do not imply endorsement
      ([guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/){target=_blank}).
    * **APOD** images are often copyrighted by their authors.
    * **Image and Video Library** items can contain third-party material.
    * **Exoplanet Archive** and **GIBS** ask for acknowledgements; **OSDR** studies are cited by
      accession and DOI ([Citing](citing.md)).
    * **TLE API** is a third-party service mirroring CelesTrak, not NASA data.
* **Test fixtures** are small extracts of upstream responses with source request, transform and
  fetch date in `tests/fixtures/manifest.json`; the NeoWs and InSight fixtures are synthetic. No
  key value is stored in any fixture.
