# nasa-mcp overview

nasa-mcp gives an AI assistant read-only access to the NASA open data services listed on
[api.nasa.gov](https://api.nasa.gov/). Every tool is named `nasa_<service>_<action>`, returns
JSON with units, and carries `source.citation`. Start with `nasa_list_services`.

## Services and tools

| Service | Tools | Key | Notes |
| --- | --- | --- | --- |
| APOD | `nasa_apod_get` | no | science.nasa.gov API (the legacy api.nasa.gov APOD retires 2026-12-01) |
| NeoWs | `nasa_neo_feed`, `nasa_neo_lookup`, `nasa_neo_browse` | **yes** | feed windows are at most 7 days |
| DONKI | `nasa_donki_events`, `nasa_donki_notifications` | no | CCMC DONKI-API directly (the api.nasa.gov proxy is broken) |
| EPIC | `nasa_epic_images`, `nasa_epic_available_dates` | no | epic.gsfc.nasa.gov; archive image URLs |
| InSight | `nasa_insight_weather` | **yes** | frozen archive, sols 675-681 (October 2020) |
| Mars rovers | `nasa_mars_weather`, `nasa_mars_rover_positions`, `nasa_mars_map` | no | Curiosity REMS / Perseverance MEDA weather, MMGIS positions, HiRISE/CTX COG URLs; the map returns a GeoLibre project |
| TechTransfer | `nasa_techtransfer_search` | no | technology.nasa.gov API |
| Trek | `nasa_trek_list_layers`, `nasa_trek_tile_url` | no | Moon, Mars, Vesta WMTS layers |
| GIBS | `nasa_gibs_list_layers`, `nasa_gibs_snapshot_url` | no | Earth imagery layers; WMS snapshot URLs built offline |
| EONET | `nasa_eonet_events`, `nasa_eonet_categories` | no | natural events with GeoJSON geometry |
| Image Library | `nasa_images_search`, `nasa_images_asset` | no | images.nasa.gov |
| JPL SSD/CNEOS | `nasa_ssd_close_approaches`, `nasa_ssd_fireballs`, `nasa_ssd_sentry`, `nasa_ssd_scout`, `nasa_ssd_nhats`, `nasa_ssd_sbdb_lookup` | no | JPL returns numbers as strings; tools convert them |
| Exoplanet Archive | `nasa_exoplanet_search`, `nasa_exoplanet_query` | no | TAP/ADQL; rows capped with `maxrec` |
| OSDR | `nasa_osdr_search`, `nasa_osdr_study`, `nasa_osdr_files` | no | GeneLab / space biology |
| SSCWeb | `nasa_ssc_observatories`, `nasa_ssc_locations` | no | spacecraft positions, at most 2 days per call |
| TechPort | `nasa_techport_projects`, `nasa_techport_project` | no | technology projects |
| TLE | `nasa_tle_search`, `nasa_tle_get` | no | third-party host (CelesTrak mirror) |

## Conventions

* Dates are `YYYY-MM-DD` (UTC); times are ISO 8601 UTC unless a field says TDB.
* Image, video and tile tools return **URLs**, never bytes.
* Long lists are paged (`page.truncated`, `page.nextOffset`) and trimmed to a 50 KB result budget.
* Errors are tool results with `{"error": {code, message, details, hint}}`.
