---
title: "Citing NASA data"
description: "NASA media usage guidelines and the credit line nasa-mcp puts in source.citation for each of the 17 services."
type: Reference
tags:
  - citation
  - credit
  - doi
generated:
  by: "claude/opus-5.5"
  at: "2026-11-27T00:00:00Z"
sources:
  - id: design
    resource: "DESIGN.md"
    title: "nasa-mcp design"
    author: "team:nasa-mcp"
  - id: catalog
    resource: "src/nasa_mcp/providers/catalog.py"
    title: "nasa-mcp service catalogue"
    author: "team:nasa-mcp"
  - id: nasa-media
    resource: "https://www.nasa.gov/nasa-brand-center/images-and-media/"
    title: "NASA Images and Media Usage Guidelines"
    author: "team:nasa"
  - id: exoplanet-ack
    resource: "https://exoplanetarchive.ipac.caltech.edu/docs/acknowledge.html"
    title: "NASA Exoplanet Archive acknowledgement"
    author: "team:nasa-exoplanet-archive"
  - id: gibs-docs
    resource: "https://nasa-gibs.github.io/gibs-api-docs/"
    title: "GIBS API documentation"
    author: "team:nasa-gibs"
status: stable
stale_after: "2027-11-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# Citing NASA data

Every result carries `source.citation`, the credit line for its service, taken from the service
catalogue. Quote it with the access date when you present the data.

## General NASA guidance

NASA material is generally not subject to copyright in the United States. Credit "NASA" (and the
mission, center or photographer when named), do not use the NASA insignia or logotype, and do not
imply NASA endorsement. See the
[NASA Images and Media Usage Guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/){target=_blank}.

## Per service

| Service | `source.citation` |
| --- | --- |
| APOD | Astronomy Picture of the Day, NASA / Michigan Technological University (https://apod.nasa.gov/). Credit the image author named in the copyright field. |
| NeoWs | NASA Asteroids NeoWs, data from the JPL Center for Near-Earth Object Studies (CNEOS), https://cneos.jpl.nasa.gov/. |
| DONKI | NASA Community Coordinated Modeling Center (CCMC), DONKI (https://ccmc.gsfc.nasa.gov/DONKI/). |
| EPIC | NASA EPIC Team, DSCOVR Earth Polychromatic Imaging Camera (https://epic.gsfc.nasa.gov/). |
| InSight | NASA/JPL-Caltech/Cornell/CAB, InSight Mars Weather Service. |
| Mars rovers | NASA/JPL-Caltech; REMS weather courtesy of Centro de Astrobiologia (CSIC-INTA); MEDA weather from the Mars 2020 MEDA team; rover positions from NASA/JPL MMGIS (https://mars.nasa.gov/maps/). Imagery: HiRISE NASA/JPL/University of Arizona, CTX NASA/JPL/MSSS, as USGS Astrogeology analysis-ready data (https://doi.org/10.5066/P944DLP8, https://doi.org/10.5066/P9JKVWR3; CC0-1.0). |
| TechTransfer | NASA Technology Transfer Program (https://technology.nasa.gov/). |
| Trek | NASA Solar System Treks Project, JPL/Caltech (https://trek.nasa.gov/). |
| GIBS | We acknowledge the use of imagery provided by services from NASA's Global Imagery Browse Services (GIBS), part of NASA's Earth Science Data and Information System (ESDIS). |
| EONET | NASA Earth Observatory Natural Event Tracker (EONET) v3 (https://eonet.gsfc.nasa.gov/). |
| Image and Video Library | NASA Image and Video Library (https://images.nasa.gov/), plus the general NASA guidance above. |
| JPL SSD / CNEOS | NASA/JPL Solar System Dynamics Group and Center for Near-Earth Object Studies (https://ssd.jpl.nasa.gov/, https://cneos.jpl.nasa.gov/). |
| Exoplanet Archive | This research has made use of the NASA Exoplanet Archive, which is operated by the California Institute of Technology, under contract with NASA under the Exoplanet Exploration Program. DOI: 10.26133/NEA13 (Planetary Systems Composite Parameters). |
| OSDR | NASA Open Science Data Repository (https://osdr.nasa.gov/); cite each study by its OSD accession and DOI. |
| SSCWeb | NASA Satellite Situation Center (SSCWeb), Space Physics Data Facility, Goddard Space Flight Center (https://sscweb.gsfc.nasa.gov/). |
| TechPort | NASA TechPort (https://techport.nasa.gov/). |
| TLE API | TLE API by Ivan Stanojević (https://tle.ivanstanojevic.me/), data from CelesTrak (https://celestrak.org/). |

## Exceptions to watch

* **APOD** images are often copyrighted by their authors. Name the author from `credit` and do not
  reuse the image without permission.
* **Image and Video Library** items can include third-party material; check the description and
  photographer.
* **Exoplanet Archive:** cite the DOI of the table you used (`nasa_exoplanet_query` can query
  tables other than Planetary Systems Composite Parameters).
* **TLE API** is not NASA: credit it and CelesTrak.

**This server (optional).** nasa-mcp, version, https://github.com/idss-mesa/nasa-mcp.
