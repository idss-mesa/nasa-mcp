---
title: "Quickstart"
description: "Six tool calls that check the server, list the NASA services, and fetch APOD, space weather, natural events and asteroids."
type: Tutorial
tags:
  - quickstart
  - apod
  - donki
  - eonet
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
status: stable
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# Quickstart

Ask your agent to make these calls, or send them from any MCP client.

1. **Check the server.** `nasa_ping({})` returns the version, protocol version, transport and
   `apiKey.mode` (`personal`, `demo` or `none`; the value is never shown). With
   `{"check_upstream": true}` it pings every service once (that spends two api.nasa.gov requests).

2. **See what is there.** `nasa_list_services({})` lists the 17 services with hosts, key use, docs
   URL, citation, caveats and tool names. No network call.

3. **Today's picture.** `nasa_apod_get({})` returns the latest Astronomy Picture of the Day:
   title, `imageUrl` (or `videoUrl`), the article link, `credit` and the explanation. For a day:
   `{"date": "2024-01-01"}`; for a range: `{"start_date": "2026-11-01", "end_date": "2026-11-27"}`
   (25 per page, newest first). APOD images are often copyrighted: credit the author named in
   `credit`.

4. **Space weather.** `nasa_donki_events({"event_type": "FLR"})` lists solar flares of the last
   30 days with class and peak time; `nasa_donki_notifications({"days": 7})` gives the
   forecasters' messages. Or use the `nasa_space_weather_briefing` prompt.

5. **Natural events on satellite imagery.**
   `nasa_eonet_events({"category": "wildfires", "days": 14, "limit": 5})` returns open wildfire
   events with their last geometry. Pass an event's coordinates and date to
   `nasa_gibs_snapshot_url({"layer": "MODIS_Terra_CorrectedReflectance_TrueColor",
   "bbox": {"west": -120, "south": 30, "east": -105, "north": 40}, "date": "2026-11-20"})`
   for a ready-to-open WMS image URL and a Worldview link (no download).

6. **Asteroids.** `nasa_ssd_close_approaches({})` lists close approaches in the next 60 days
   (keyless, JPL). `nasa_neo_feed({})` gives the same week from NeoWs with size and hazard flags;
   it spends api.nasa.gov quota, so set a [personal key](api-key.md) first.

Every result carries `source.citation`; quote it when you present the data. Follow `nextSteps`
for the natural next call.
