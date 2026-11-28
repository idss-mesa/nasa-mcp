---
title: "Tool reference"
description: "Every nasa-mcp tool with its inputs, bounds, result fields, upstream endpoints and annotations, generated from the registry."
type: MCP Tool Reference
tags:
  - tools
  - reference
generated:
  by: "process:scripts/gen_tools_reference.py"
  at: "2026-11-28T00:00:00Z"
sources:
  - id: registry
    resource: "src/nasa_mcp/registry.py"
    title: "nasa-mcp tool registry"
    author: "team:nasa-mcp"
status: stable
---

# Tool reference

Generated from the tool registry by `scripts/gen_tools_reference.py`; do not edit by hand. Every result also carries the envelope fields `resolved`, `notes`, `nextSteps` and `source`. Errors are tool results with `isError: true` whose text content is the JSON `{error: {code, message, details, hint?}}`; they carry no `structuredContent` (it must match the success-shaped `outputSchema`).

| Tool | Title | Service | api.nasa.gov key |
| --- | --- | --- | --- |
| [`nasa_apod_get`](#nasa_apod_get) | Astronomy Picture of the Day | `apod` | no |
| [`nasa_donki_events`](#nasa_donki_events) | DONKI space-weather events | `donki` | no |
| [`nasa_donki_notifications`](#nasa_donki_notifications) | DONKI forecaster notifications | `donki` | no |
| [`nasa_eonet_categories`](#nasa_eonet_categories) | EONET event categories | `eonet` | no |
| [`nasa_eonet_events`](#nasa_eonet_events) | EONET natural events | `eonet` | no |
| [`nasa_epic_available_dates`](#nasa_epic_available_dates) | Days with EPIC imagery | `epic` | no |
| [`nasa_epic_images`](#nasa_epic_images) | EPIC full-disc Earth images | `epic` | no |
| [`nasa_exoplanet_query`](#nasa_exoplanet_query) | Run an ADQL query on the Exoplanet Archive | `exoplanet` | no |
| [`nasa_exoplanet_search`](#nasa_exoplanet_search) | Search confirmed exoplanets | `exoplanet` | no |
| [`nasa_gibs_list_layers`](#nasa_gibs_list_layers) | GIBS imagery layers | `gibs` | no |
| [`nasa_gibs_snapshot_url`](#nasa_gibs_snapshot_url) | GIBS snapshot image URL | `gibs` | no |
| [`nasa_images_asset`](#nasa_images_asset) | NASA Image Library asset files | `images` | no |
| [`nasa_images_search`](#nasa_images_search) | Search the NASA Image and Video Library | `images` | no |
| [`nasa_insight_weather`](#nasa_insight_weather) | InSight Mars weather (archived) | `insight` | yes |
| [`nasa_list_services`](#nasa_list_services) | List NASA services and tools | `core` | no |
| [`nasa_mars_map`](#nasa_mars_map) | Mars web map (GeoLibre project) | `mars` | no |
| [`nasa_mars_rover_positions`](#nasa_mars_rover_positions) | Mars rover positions (MMGIS) | `mars` | no |
| [`nasa_mars_weather`](#nasa_mars_weather) | Mars rover weather (Curiosity REMS, Perseverance MEDA) | `mars` | no |
| [`nasa_neo_browse`](#nasa_neo_browse) | Browse the NeoWs asteroid catalog | `neows` | yes |
| [`nasa_neo_feed`](#nasa_neo_feed) | Near-Earth objects passing Earth (NeoWs feed) | `neows` | yes |
| [`nasa_neo_lookup`](#nasa_neo_lookup) | One near-Earth object (NeoWs lookup) | `neows` | yes |
| [`nasa_osdr_files`](#nasa_osdr_files) | OSDR study data files | `osdr` | no |
| [`nasa_osdr_search`](#nasa_osdr_search) | Search NASA OSDR space-biology studies | `osdr` | no |
| [`nasa_osdr_study`](#nasa_osdr_study) | One OSDR study | `osdr` | no |
| [`nasa_ping`](#nasa_ping) | Ping nasa-mcp | `core` | no |
| [`nasa_ssc_locations`](#nasa_ssc_locations) | Spacecraft locations (SSCWeb) | `sscweb` | no |
| [`nasa_ssc_observatories`](#nasa_ssc_observatories) | SSCWeb observatories (spacecraft) | `sscweb` | no |
| [`nasa_ssd_close_approaches`](#nasa_ssd_close_approaches) | JPL close approaches (CNEOS CAD) | `ssd` | no |
| [`nasa_ssd_fireballs`](#nasa_ssd_fireballs) | Fireballs (bolides) reported by US government sensors | `ssd` | no |
| [`nasa_ssd_nhats`](#nasa_ssd_nhats) | NHATS human-accessible asteroids | `ssd` | no |
| [`nasa_ssd_sbdb_lookup`](#nasa_ssd_sbdb_lookup) | JPL Small-Body Database lookup | `ssd` | no |
| [`nasa_ssd_scout`](#nasa_ssd_scout) | Scout: unconfirmed NEO candidates | `ssd` | no |
| [`nasa_ssd_sentry`](#nasa_ssd_sentry) | Sentry impact-risk monitoring | `ssd` | no |
| [`nasa_techport_project`](#nasa_techport_project) | One TechPort project | `techport` | no |
| [`nasa_techport_projects`](#nasa_techport_projects) | TechPort projects updated since a date | `techport` | no |
| [`nasa_techtransfer_search`](#nasa_techtransfer_search) | NASA TechTransfer patents, software and spinoffs | `techtransfer` | no |
| [`nasa_tle_get`](#nasa_tle_get) | Two-line element set for one satellite | `tle` | no |
| [`nasa_tle_search`](#nasa_tle_search) | Search two-line element sets | `tle` | no |
| [`nasa_trek_list_layers`](#nasa_trek_list_layers) | Solar System Trek map layers | `trek` | no |
| [`nasa_trek_tile_url`](#nasa_trek_tile_url) | Trek layer WMTS tile URLs | `trek` | no |

## nasa_apod_get

**Astronomy Picture of the Day.** NASA's Astronomy Picture of the Day (since 1995-06-16): title, date, image or video URL, article link, credit and the astronomer's explanation. One day (date), a date range (25 per page, newest first) or, by default, the latest picture. Next: show image_url and credit the author named in credit.

- Service: `apod`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://science.nasa.gov/wp-json/wp/v2/apod-basic`, `https://science.nasa.gov/wp-json/wp/v2/apod-basic/{YYMMDD}`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | One day (default: the latest picture). |
| `start_date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | First day of a range (newest first). |
| `end_date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Last day of a range (default today). |
| `page` | integer | no | `1` | >= 1; <= 1000 | Range page (25 per page). |
| `include_explanation` | boolean | no | `true` |  | Include the explanation text. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `pictures`, `page`.

## nasa_donki_events

**DONKI space-weather events.** Space-weather events from NASA's DONKI database for a date window (default the last 30 days): solar flares (class, peak time), CMEs (speed, half-angle, Earth-directed flag), geomagnetic storms (Kp), interplanetary shocks, SEP, magnetopause crossings, radiation belt enhancements, high-speed streams and WSA-ENLIL runs, with links. Next: call nasa_donki_notifications for forecaster reports.

- Service: `donki`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://ccmc.gsfc.nasa.gov/DONKI-API/get/{event_type}`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `event_type` | `FLR` \| `CME` \| `CMEAnalysis` \| `GST` \| `IPS` \| `SEP` \| `MPC` \| `RBE` \| `HSS` \| `WSAEnlilSimulations` | yes |  |  | FLR flares, CME, CMEAnalysis, GST geomagnetic storms, IPS interplanetary shocks, SEP, MPC magnetopause crossings, RBE radiation belt enhancements, HSS high-speed streams, WSAEnlilSimulations. |
| `start_date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | First day (default end_date - 29 days). |
| `end_date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Last day (default today). |
| `most_accurate_only` | boolean | no | `true` |  | CMEAnalysis only: keep the most accurate analysis per CME. |
| `limit` | integer | no | `50` | >= 1; <= 500 | Most events to return (newest first). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `eventType`, `title`, `window`, `events`, `page`.

## nasa_donki_notifications

**DONKI forecaster notifications.** Space-weather notifications issued by the Moon to Mars Space Weather Analysis Office (via DONKI): flare, CME, SEP, shock, storm and weekly report messages with issue time, a short summary and the message URL. Default: the last 7 days; window at most 30 days. Next: call nasa_donki_events for the structured event records.

- Service: `donki`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://ccmc.gsfc.nasa.gov/DONKI-API/get/notifications`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `days` | integer \| null | no | `null` | >= 1; <= 30 | The last N days (default 7). Ignored with start_date. |
| `start_date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | First day (window at most 30 days). |
| `end_date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Last day (default today). |
| `type` | `all` \| `FLR` \| `SEP` \| `CME` \| `IPS` \| `MPC` \| `GST` \| `RBE` \| `report` | no | `"all"` |  | Notification type; report = weekly summaries. |
| `include_body` | boolean | no | `false` |  | Include each message body (truncated to 2,000 characters). |
| `limit` | integer | no | `20` | >= 1; <= 200 | Most notifications to return. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `window`, `notifications`, `page`.

## nasa_eonet_categories

**EONET event categories.** List EONET natural-event categories (id, title, description), the values nasa_eonet_events accepts for category. Next: call nasa_eonet_events(category=...).

- Service: `eonet`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://eonet.gsfc.nasa.gov/api/v3/categories`.

No arguments.

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `categories`.

## nasa_eonet_events

**EONET natural events.** Curated natural events from NASA EONET: wildfires, severe storms, volcanoes, sea and lake ice, floods, dust and haze and more, with dates, sources and GeoJSON geometry. Filter by category, open/closed status, the last N days, a date range or a bounding box. Next: call nasa_gibs_snapshot_url to see an event on satellite imagery.

- Service: `eonet`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://eonet.gsfc.nasa.gov/api/v3/events`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `category` | `drought` \| `dustHaze` \| `earthquakes` \| `floods` \| `landslides` \| `manmade` \| `seaLakeIce` \| `severeStorms` \| `snow` \| `tempExtremes` \| `volcanoes` \| `waterColor` \| `wildfires` \| null | no | `null` |  | EONET category id. |
| `status` | `open` \| `closed` \| `all` | no | `"open"` |  | open = ongoing; closed = ended; all = both. |
| `days` | integer \| null | no | `null` | >= 1; <= 3650 | Only events with a geometry in the last N days. |
| `start_date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Events active on or after this date. |
| `end_date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Events active on or before this date. |
| `bbox` | object (BBox) \| null | no | `null` |  | Only events with a geometry inside this box. |
| `source` | string \| null | no | `null` | len <= 40 | Source id(s), comma-separated (e.g. InciWeb,GDACS). |
| `limit` | integer | no | `20` | >= 1; <= 200 | Most events to return. |
| `geometry` | `last` \| `all` \| `none` | no | `"last"` |  | last = most recent point/polygon only; all = every geometry (large); none = omit coordinates. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `events`, `page`.

## nasa_epic_available_dates

**Days with EPIC imagery.** List the days that have EPIC imagery in one collection (natural from June 2015), optionally for one year (default the latest 100 days), with the first and last day. Gaps are days DSCOVR did not image. Next: call nasa_epic_images(date=...).

- Service: `epic`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://epic.gsfc.nasa.gov/api/{collection}/available`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `collection` | `natural` \| `enhanced` \| `aerosol` \| `cloud` | no | `"natural"` |  | EPIC collection. |
| `year` | integer \| null | no | `null` | >= 2015; <= 2100 | Only dates in this year. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `collection`, `count`, `first`, `last`, `dates`.

## nasa_epic_images

**EPIC full-disc Earth images.** Full-disc images of Earth's sunlit side from the EPIC camera on DSCOVR at the Sun-Earth L1 point, for one day (default the latest): acquisition time, centre latitude and longitude, DSCOVR distance and PNG, JPG and thumbnail archive URLs. Collections: natural, enhanced, aerosol, cloud. Next: call nasa_epic_available_dates.

- Service: `epic`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://epic.gsfc.nasa.gov/api/{collection}`, `https://epic.gsfc.nasa.gov/api/{collection}/date/{date}`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `collection` | `natural` \| `enhanced` \| `aerosol` \| `cloud` | no | `"natural"` |  | natural or enhanced color; aerosol or cloud products. |
| `date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Day of imagery (default: the latest day). |
| `limit` | integer | no | `24` | >= 1; <= 50 | Most images to return (about 12-22 per day). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `collection`, `date`, `images`, `page`.

## nasa_exoplanet_query

**Run an ADQL query on the Exoplanet Archive.** Run one read-only ADQL SELECT on the NASA Exoplanet Archive TAP service (tables ps, pscomppars, stellarhosts, toi, k2pandc and more). The server caps the row count and returns rows as JSON objects keyed by column name. Next: cite the archive with source.citation.

- Service: `exoplanet`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://exoplanetarchive.ipac.caltech.edu/TAP/sync`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `adql` | string | yes |  | len >= 10; len <= 4000 | One ADQL SELECT against archive tables (ps, pscomppars, stellarhosts, toi, k2pandc, ...). Rows are capped at the server limit (TAP maxrec). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `adql`, `rowCap`, `rows`.

## nasa_exoplanet_search

**Search confirmed exoplanets.** Search confirmed exoplanets in the NASA Exoplanet Archive (Planetary Systems Composite Parameters) by name, host star, discovery method and year, radius, period, equilibrium temperature or distance. Returns one row per planet with orbit, size, mass, temperature and host-star parameters and their units. Next: call nasa_exoplanet_query for custom ADQL.

- Service: `exoplanet`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://exoplanetarchive.ipac.caltech.edu/TAP/sync`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `planet_name` | string \| null | no | `null` | len <= 64 | Planet name; % wildcards allowed (e.g. 'TRAPPIST-1%'). |
| `hostname` | string \| null | no | `null` | len <= 64 | Host star name, e.g. Kepler-186. |
| `discovery_method` | `Transit` \| `Radial Velocity` \| `Microlensing` \| `Imaging` \| `Transit Timing Variations` \| `Eclipse Timing Variations` \| `Orbital Brightness Modulation` \| `Pulsar Timing` \| `Astrometry` \| `Pulsation Timing Variations` \| `Disk Kinematics` \| null | no | `null` |  | Discovery method. |
| `disc_year_min` | integer \| null | no | `null` | >= 1989; <= 2100 | Earliest discovery year. |
| `disc_year_max` | integer \| null | no | `null` | >= 1989; <= 2100 | Latest discovery year. |
| `radius_min_earth` | number \| null | no | `null` | >= 0 | Smallest radius (Earth radii). |
| `radius_max_earth` | number \| null | no | `null` | >= 0 | Largest radius (Earth radii). |
| `period_max_days` | number \| null | no | `null` |  | Longest orbital period (days). |
| `eqt_min_k` | number \| null | no | `null` | >= 0 | Lowest equilibrium temperature (K). |
| `eqt_max_k` | number \| null | no | `null` | >= 0 | Highest equilibrium temperature (K). |
| `distance_max_pc` | number \| null | no | `null` |  | Farthest system (parsecs). |
| `sort` | `disc_year` \| `pl_name` \| `sy_dist` \| `pl_rade` \| `pl_orbper` | no | `"sy_dist"` |  | Sort column; planets without a value in it are left out. |
| `descending` | boolean | no | `false` |  | Sort descending. |
| `limit` | integer | no | `25` | >= 1; <= 500 | Most planets to return. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `table`, `adql`, `units`, `planets`.

## nasa_gibs_list_layers

**GIBS imagery layers.** Search NASA GIBS Earth imagery layers (MODIS, VIIRS, Landsat/HLS, AIRS, sea ice, aerosol, fires...) by words in the id or title, in one projection: id, title, formats, resolution, default date, available date ranges and the WMTS tile URL template. Next: call nasa_gibs_snapshot_url(layer=..., date=..., bbox=...).

- Service: `gibs`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://gibs.earthdata.nasa.gov/wmts/{projection}/best/1.0.0/WMTSCapabilities.xml`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `search` | string \| null | no | `null` | len <= 80 | Words that must all appear in the layer id or title (e.g. 'viirs true color'). |
| `projection` | `epsg4326` \| `epsg3857` \| `epsg3413` \| `epsg3031` | no | `"epsg4326"` |  | epsg4326 geographic; epsg3857 web mercator; epsg3413 Arctic; epsg3031 Antarctic. |
| `offset` | integer | no | `0` | >= 0 | Index of the first layer. |
| `limit` | integer | no | `25` | >= 1; <= 200 | Most layers to return. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `projection`, `layers`, `page`.

## nasa_gibs_snapshot_url

**GIBS snapshot image URL.** Build a ready-to-open WMS GetMap URL for one GIBS layer, date and bounding box (one JPEG or PNG image, EPSG:4326), plus an interactive NASA Worldview link. No network call: the URL is constructed offline and the image is fetched by the user's client. Next: open the URL; check the date with nasa_gibs_list_layers.

- Service: `gibs`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `layer` | string | yes |  | pattern `^[A-Za-z0-9_\-.]{1,120}$` | GIBS layer id, e.g. MODIS_Terra_CorrectedReflectance_TrueColor. |
| `bbox` | object (BBox) | yes |  |  | Area to show (degrees, WGS84). |
| `date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Imagery date (default yesterday, UTC). |
| `width` | integer | no | `1024` | >= 64; <= 4096 | Image width (pixels). |
| `height` | integer \| null | no | `null` | >= 64; <= 4096 | Image height (default keeps the bbox aspect ratio). |
| `image_format` | `image/jpeg` \| `image/png` | no | `"image/jpeg"` |  | jpeg for imagery, png for transparent overlays. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `layer`, `date`, `wmsUrl`, `worldviewUrl`, `width`, `height`.

## nasa_images_asset

**NASA Image Library asset files.** List every file of one Image and Video Library item (original, large, medium, small and thumbnail renditions, video encodings, captions) as URLs, optionally with its AVAIL:* catalog metadata. Next: give the user the orig or large URL; credit NASA.

- Service: `images`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://images-api.nasa.gov/asset/{nasa_id}`, `https://images-api.nasa.gov/metadata/{nasa_id}`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `nasa_id` | string | yes |  | pattern `^[A-Za-z0-9_.\-]{1,120}$` | nasa_id from nasa_images_search. |
| `include_metadata` | boolean | no | `false` |  | Also fetch the AVAIL:* catalog metadata (one more request). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `nasaId`, `files`, `metadata`.

## nasa_images_search

**Search the NASA Image and Video Library.** Search images.nasa.gov (NASA's image, video and audio archive) by text, keywords, center, photographer, media type and year range. Returns nasa_id, title, date, center, a short description, keywords and a preview thumbnail URL per item. Next: call nasa_images_asset(nasa_id=...) for full-resolution file URLs.

- Service: `images`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://images-api.nasa.gov/search`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `q` | string \| null | no | `null` | len <= 200 | Free-text search terms. |
| `media_type` | array of `image` \| `video` \| `audio` \| null | no | `null` | items >= 1 | Media types to include (default all). |
| `center` | string \| null | no | `null` | len <= 20 | NASA center, e.g. JPL, GSFC, KSC. |
| `keywords` | array of string \| null | no | `null` | items <= 10 | Every keyword must match (e.g. ['mars', 'rover']). |
| `photographer` | string \| null | no | `null` | len <= 100 | Photographer name. |
| `year_start` | integer \| null | no | `null` | >= 1900; <= 2100 | First year created. |
| `year_end` | integer \| null | no | `null` | >= 1900; <= 2100 | Last year created. |
| `page` | integer | no | `1` | >= 1; <= 100 | Result page (1-based). |
| `page_size` | integer | no | `20` | >= 1; <= 100 | Items per page. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `items`, `page`.

## nasa_insight_weather

**InSight Mars weather (archived).** Per-sol Mars weather from the InSight lander at Elysium Planitia: air temperature (degC), wind speed (m/s), pressure (Pa) and prevailing wind direction, with UTC spans and season. The mission ended in 2022, so this is a frozen archive of the last published sols, not current weather. Next: credit NASA/JPL-Caltech.

- Service: `insight`; transports: http, stdio; key: spends api.nasa.gov quota (NASA_MCP_NASA__API_KEY or DEMO_KEY).
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://api.nasa.gov/insight_weather/`.

No arguments.

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `sols`, `frozen`.

## nasa_list_services

**List NASA services and tools.** List every NASA service nasa-mcp reaches (APOD, NeoWs, DONKI, EPIC, InSight, TechTransfer, Trek, GIBS, EONET, Image Library, JPL SSD, Exoplanet Archive, OSDR, SSCWeb, TechPort, TLE) with its hosts, whether it uses the api.nasa.gov key, docs URL, citation, caveats and tool names. No network call. Next: call one of the listed tools.

- Service: `core`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: none (local).

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `service` | string \| null | no | `null` |  | Only this service id (e.g. donki). Default: every service. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `services`.

## nasa_mars_map

**Mars web map (GeoLibre project).** Build a GeoLibre web map of Mars (https://geolibre.app): a Mars basemap and globe, the rovers' current positions with their latest weather in click popups, Curiosity's drive path and optionally a HiRISE or CTX orthoimage under each rover (USGS Astrogeology). Returns the project document; it writes no file. Weather and position dates differ and both are shown. Next: save `project` as <name>.geolibre.json and open it in GeoLibre, or pass it to geolibre-mcp export_html for a standalone page.

- Service: `mars`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://mars.nasa.gov/mmgis-maps/{MSL|M20}/Layers/json/{MSL|M20}_waypoints_current.json`, `https://mars.nasa.gov/rss/api/?feed=weather&category={msl|mars2020}&feedtype=json`, `https://mars.nasa.gov/mmgis-maps/MSL/Layers/json/MSL_traverse.json`, `https://stac.astrogeology.usgs.gov/api/collections/{mro_hirise_uncontrolled_observations|mro_ctx_controlled_usgs_dtms}/items`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `rovers` | array of `curiosity` \| `perseverance` | no |  | items >= 1; items <= 2 | Rovers to put on the map. |
| `basemap` | `mars-basemap-v0-2` \| `mars-viking-mdim21` \| `mars-shaded-colour-mola-elevation` \| `mars-hillshade` | no | `"mars-basemap-v0-2"` |  | GeoLibre Mars basemap: mars-basemap-v0-2 (OpenPlanetaryMap, labelled), mars-viking-mdim21, mars-shaded-colour-mola-elevation or mars-hillshade. |
| `include_weather` | boolean | no | `true` |  | Attach the latest weather to each rover. |
| `include_traverse` | boolean | no | `true` |  | Add Curiosity's drive path (simplified; none exists for Perseverance). |
| `imagery` | `none` \| `hirise` \| `ctx` | no | `"none"` |  | High-resolution orthoimage under each rover from USGS Astrogeology: hirise (newest HiRISE observation, ~0.25-0.5 m/px), ctx (orthoimage of a USGS CTX DTM product) or none. With imagery the map opens zoomed in on the first rover. |
| `title` | string | no | `"Mars rovers and weather"` | len >= 1; len <= 80; pattern `^[^<>]+$` | Project name shown in GeoLibre. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `project`, `suggestedFilename`, `layers`, `rovers`, `imagery`.

## nasa_mars_rover_positions

**Mars rover positions (MMGIS).** Latest localized position of Curiosity and/or Perseverance from NASA/JPL's MMGIS rover maps: sol, longitude/latitude (degrees east/north), elevation (m, geoid) and distance driven (km), plus the same points as GeoJSON. Next: nasa_mars_weather for the weather there, or nasa_mars_map for a web map.

- Service: `mars`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://mars.nasa.gov/mmgis-maps/{MSL|M20}/Layers/json/{MSL|M20}_waypoints_current.json`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `rovers` | array of `curiosity` \| `perseverance` | no |  | items >= 1; items <= 2 | Rovers to locate: curiosity, perseverance. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `rovers`, `geojson`.

## nasa_mars_weather

**Mars rover weather (Curiosity REMS, Perseverance MEDA).** Per-sol Mars surface weather from a rover, newest first: air temperature (degC), pressure (Pa), ground temperature, sky opacity, UV index, sunrise and sunset, with the Earth date and solar longitude. curiosity = REMS at Gale crater; perseverance = MEDA at Jezero crater. The public feeds lag the missions by months or more, so check latestEarthDate and daysSinceLatest. For InSight use nasa_insight_weather. Next: nasa_mars_rover_positions or nasa_mars_map.

- Service: `mars`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://mars.nasa.gov/rss/api/?feed=weather&category={msl|mars2020}&feedtype=json`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `rover` | `curiosity` \| `perseverance` | no | `"curiosity"` |  | curiosity (REMS) or perseverance (MEDA). |
| `limit` | integer | no | `7` | >= 1; <= 60 | Most sols to return, newest first. |
| `offset` | integer | no | `0` | >= 0 | Sols to skip from the newest. |
| `skip_empty` | boolean | no | `true` |  | Drop sols with no temperature and no pressure (sensor gaps). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `rover`, `instrument`, `site`, `latestSol`, `latestEarthDate`, `daysSinceLatest`, `sols`, `page`.

## nasa_neo_browse

**Browse the NeoWs asteroid catalog.** Page through the whole NeoWs near-Earth object catalog (about 40,000 objects, 20 per page): name, SPK-ID, size range and hazard and Sentry flags, without approach lists. Next: call nasa_neo_lookup(asteroid_id=...) for one object.

- Service: `neows`; transports: http, stdio; key: spends api.nasa.gov quota (NASA_MCP_NASA__API_KEY or DEMO_KEY).
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://api.nasa.gov/neo/rest/v1/neo/browse`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `page` | integer | no | `0` | >= 0; <= 100000 | Page number (0-based, NeoWs style). |
| `size` | integer | no | `20` | >= 1; <= 20 | Objects per page (NeoWs maximum 20). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `objects`, `page`.

## nasa_neo_feed

**Near-Earth objects passing Earth (NeoWs feed).** Near-Earth asteroids making close approaches to Earth in a window of up to 7 days (default: today + 6 days), from NASA NeoWs: name, SPK-ID, size range, hazard and Sentry flags, approach time, miss distance (km, lunar, au) and relative velocity. Sort by date, miss distance or size. Next: call nasa_neo_lookup(asteroid_id=...).

- Service: `neows`; transports: http, stdio; key: spends api.nasa.gov quota (NASA_MCP_NASA__API_KEY or DEMO_KEY).
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://api.nasa.gov/neo/rest/v1/feed`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `start_date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | First day (default today). |
| `end_date` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Last day (default start_date + 6; at most 7 days in all). |
| `hazardous_only` | boolean | no | `false` |  | Only potentially hazardous asteroids. |
| `sort` | `date` \| `miss_distance` \| `size` | no | `"date"` |  | Sort order. |
| `limit` | integer | no | `50` | >= 1; <= 300 | Most objects to return. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `window`, `elementCount`, `objects`, `page`.

## nasa_neo_lookup

**One near-Earth object (NeoWs lookup).** Look up one near-Earth object by JPL SPK-ID in NASA NeoWs: size range, hazard and Sentry flags, orbital elements and orbit class, and its close approaches to Earth and other bodies within a date range (default +/- 10 years). Next: call nasa_ssd_sbdb_lookup for full JPL orbit data.

- Service: `neows`; transports: http, stdio; key: spends api.nasa.gov quota (NASA_MCP_NASA__API_KEY or DEMO_KEY).
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://api.nasa.gov/neo/rest/v1/neo/{asteroid_id}`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `asteroid_id` | string | yes |  | pattern `^\d{1,10}$` | JPL SPK-ID (e.g. 3542519 or 2000433 for Eros). |
| `approaches_from` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Only approaches on or after this date (default 10 years ago). |
| `approaches_to` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Only approaches on or before this date (default 10 years ahead). |
| `max_approaches` | integer | no | `20` | >= 0; <= 200 | Most approaches to return. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `object`, `orbit`, `approachCountTotal`.

## nasa_osdr_files

**OSDR study data files.** List the data files of one OSDR study (metadata archives, raw and processed GeneLab data) with category, size and a download URL, optionally filtered by category. Next: give the user the URLs; large files should be fetched outside the chat.

- Service: `osdr`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://osdr.nasa.gov/osdr/data/osd/files/{n}`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `accession` | string | yes |  | pattern `^(OSD-)?\d{1,5}$` | OSD accession, e.g. OSD-87. |
| `category` | string \| null | no | `null` | len <= 80 | Only files whose category contains this text. |
| `limit` | integer | no | `50` | >= 1; <= 500 | Most files to return. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `accession`, `fileCount`, `files`.

## nasa_osdr_search

**Search NASA OSDR space-biology studies.** Search NASA's Open Science Data Repository (GeneLab and space-biology studies, plus federated GEO, PRIDE and MG-RAST indexes): accession, title, organism, spaceflight or ground study, mission, assay type and release date. Next: call nasa_osdr_study(accession=...) or nasa_osdr_files(accession=...).

- Service: `osdr`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://osdr.nasa.gov/osdr/data/search`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `term` | string | yes |  | len >= 1; len <= 100 | Search terms (e.g. 'mouse liver'). |
| `source_type` | `cgene` \| `nih_geo_gse` \| `ebi_pride` \| `mg_rast` | no | `"cgene"` |  | cgene = OSDR/GeneLab studies; or the federated GEO, PRIDE or MG-RAST indexes. |
| `offset` | integer | no | `0` | >= 0; <= 10000 | Index of the first hit. |
| `limit` | integer | no | `10` | >= 1; <= 25 | Hits per page (OSDR maximum 25). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `studies`, `page`.

## nasa_osdr_study

**One OSDR study.** ISA-Tab metadata of one OSDR study: title, description, release date, experimental factors, assays, organisms, investigators and publications (title, DOI, PubMed). Next: call nasa_osdr_files(accession=...) for downloadable data files.

- Service: `osdr`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://osdr.nasa.gov/osdr/data/osd/meta/{n}`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `accession` | string | yes |  | pattern `^(OSD-)?\d{1,5}$` | OSD accession, e.g. OSD-87 or 87. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `accession`, `title`, `description`, `releaseDate`, `factors`, `assays`, `organisms`, `people`, `publications`, `url`.

## nasa_ping

**Ping nasa-mcp.** Report the nasa-mcp version, MCP protocol version, transport, whether a personal api.nasa.gov key or DEMO_KEY is in use (never the key itself) and the remaining hourly quota. With check_upstream=true it makes one tiny live request per service and reports latency. Next: call nasa_list_services to see every service and its tools.

- Service: `core`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: none (local).

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `check_upstream` | boolean | no | `false` |  | Make one tiny live request per enabled service and report latency (spends 2 api.nasa.gov key requests: NeoWs and InSight). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `server`, `apiKey`, `services`, `upstream`.

## nasa_ssc_locations

**Spacecraft locations (SSCWeb).** Positions of up to 5 spacecraft over a time range (at most 2 days) from NASA's Satellite Situation Center, in GEO, GM, GSE, GSM, SM or GEI coordinates: X/Y/Z (km), latitude, longitude and radial distance, thinned to max_points. Next: compare with nasa_tle_get for Earth-orbiting satellites.

- Service: `sscweb`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://sscweb.gsfc.nasa.gov/WS/sscr/2/locations/{observatories}/{start},{end}/{coords}/`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `observatories` | array of string | yes |  | items >= 1; items <= 5 | Observatory ids from nasa_ssc_observatories. |
| `start` | string | yes |  |  | Start time, ISO 8601 UTC (e.g. 2026-11-01T00:00:00Z). |
| `end` | string | yes |  |  | End time, ISO 8601 UTC; at most 2 days after start. |
| `coordinates` | array of `geo` \| `gm` \| `gse` \| `gsm` \| `sm` \| `geitod` \| `geij2000` | no |  | items >= 1; items <= 3 | Coordinate systems: geo, gm, gse, gsm, sm, geitod, geij2000. |
| `max_points` | integer | no | `200` | >= 1; <= 2000 | Keep at most this many evenly spaced points per craft. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `locations`.

## nasa_ssc_observatories

**SSCWeb observatories (spacecraft).** List spacecraft (observatories) whose positions NASA's Satellite Situation Center can compute: id, name, ephemeris resolution and the time span covered. Filter by text or by a day with data. Next: call nasa_ssc_locations(observatories=[id], ...).

- Service: `sscweb`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://sscweb.gsfc.nasa.gov/WS/sscr/2/observatories`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `search` | string \| null | no | `null` | len <= 40 | Case-insensitive text in the id or name (e.g. 'mms'). |
| `active_on` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Only observatories with data that day. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `observatories`.

## nasa_ssd_close_approaches

**JPL close approaches (CNEOS CAD).** Asteroid and comet close approaches to Earth (or another body) from JPL's CNEOS close-approach data: designation, time, nominal distance in au, lunar distances and km, relative velocity and absolute magnitude. Defaults: the next 60 days within 0.05 au of Earth. Next: call nasa_ssd_sbdb_lookup or nasa_ssd_sentry for one object.

- Service: `ssd`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://ssd-api.jpl.nasa.gov/cad.api`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `date_min` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | First day (default today). |
| `date_max` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Last day (default date_min + 60 days). |
| `dist_max_au` | number | no | `0.05` | <= 1.0 | Largest nominal approach distance (au; 1 LD = 0.00257 au). |
| `body` | `Earth` \| `Moon` \| `Merc` \| `Venus` \| `Mars` \| `Juptr` \| `ALL` | no | `"Earth"` |  | Body approached (JPL short names). |
| `designation` | string \| null | no | `null` | len <= 40 | Only this object (e.g. 99942 or 2024 YR4). |
| `pha_only` | boolean | no | `false` |  | Only potentially hazardous asteroids. |
| `sort` | `date` \| `dist` \| `v-rel` \| `h` | no | `"date"` |  | Sort key. |
| `limit` | integer | no | `50` | >= 1; <= 500 | Most approaches to return. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `body`, `window`, `approaches`, `page`.

## nasa_ssd_fireballs

**Fireballs (bolides) reported by US government sensors.** Fireball (bolide) events detected by US government sensors, from JPL CNEOS: peak time, radiated energy (J), estimated impact energy (kt), location, altitude and velocity. Newest first; filter by date range, minimum energy or events with a location. Next: map the events or compare energies.

- Service: `ssd`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://ssd-api.jpl.nasa.gov/fireball.api`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `date_min` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | First day (default: no lower bound). |
| `date_max` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Last day (default: no upper bound). |
| `energy_min_kt` | number \| null | no | `null` | >= 0 | Smallest estimated impact energy (kilotons TNT). |
| `require_location` | boolean | no | `false` |  | Only events with a latitude/longitude. |
| `limit` | integer | no | `20` | >= 1; <= 500 | Most events to return (newest first). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `fireballs`, `page`.

## nasa_ssd_nhats

**NHATS human-accessible asteroids.** JPL NHATS (Near-Earth Object Human Space Flight Accessible Targets Study): asteroids reachable by round-trip missions within a delta-v and duration budget, with minimum delta-v and shortest trajectories, size and orbit-condition code. Next: call nasa_ssd_sbdb_lookup for one target.

- Service: `ssd`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://ssd-api.jpl.nasa.gov/nhats.api`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `designation` | string \| null | no | `null` | len <= 40 | One object: its NHATS trajectory summary. |
| `max_dv_km_s` | `4` \| `5` \| `6` \| `7` \| `8` \| `9` \| `10` \| `11` \| `12` | no | `12` |  | Largest total mission delta-v (km/s). |
| `max_duration_days` | `60` \| `90` \| `120` \| `150` \| `180` \| `210` \| `240` \| `270` \| `300` \| `330` \| `360` \| `390` \| `420` \| `450` | no | `450` |  | Longest round-trip mission (days). |
| `limit` | integer | no | `50` | >= 1; <= 500 | Most objects to return (list mode). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `mode`, `objects`, `page`.

## nasa_ssd_sbdb_lookup

**JPL Small-Body Database lookup.** Look up one asteroid or comet in the JPL Small-Body Database: full name, SPK-ID, orbit class, NEO/PHA flags, osculating orbital elements with units, MOID and (optionally) physical parameters and Earth close approaches. Ambiguous names return the candidate list. Next: call nasa_ssd_close_approaches(designation=...).

- Service: `ssd`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://ssd-api.jpl.nasa.gov/sbdb.api`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `designation` | string | yes |  | len >= 1; len <= 60 | Designation, number, name or SPK-ID (e.g. 433, Eros, 2024 YR4, 3542519). |
| `physical` | boolean | no | `true` |  | Include physical parameters (H, diameter, albedo...). |
| `close_approaches` | boolean | no | `false` |  | Include close-approach records (Earth). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `fullname`, `designation`, `spkid`, `kind`, `orbitClass`, `neo`, `pha`, `epochJd`, `moidAu`, `elements`, `physical`, `closeApproaches`.

## nasa_ssd_scout

**Scout: unconfirmed NEO candidates.** JPL Scout hazard assessment of unconfirmed objects on the Minor Planet Center's NEO Confirmation Page: NEO/PHA/impact scores, magnitude, arc, MOID and sky position. Candidates change hourly and disappear once designated. Next: call nasa_ssd_scout(object_name=...) for one object.

- Service: `ssd`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://ssd-api.jpl.nasa.gov/scout.api`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `object_name` | string \| null | no | `null` | len <= 20 | One NEOCP temporary designation (e.g. P21Eolp). |
| `limit` | integer | no | `50` | >= 1; <= 500 | Most objects to return (list mode). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `mode`, `objects`, `page`.

## nasa_ssd_sentry

**Sentry impact-risk monitoring.** JPL Sentry impact-risk data. Without a designation: objects on the current risk table with cumulative impact probability, Palermo and Torino scales and diameter. With one: its virtual impactors (date, probability, energy) or the date it was removed from the table. Next: call nasa_ssd_sbdb_lookup for the object's orbit.

- Service: `ssd`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://ssd-api.jpl.nasa.gov/sentry.api`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `designation` | string \| null | no | `null` | len <= 40 | One object (e.g. 101955 or 2023 DW): its virtual impactors. Default: the list of objects currently on the Sentry risk table. |
| `ps_min` | number \| null | no | `null` | >= -20; <= 5 | List mode: smallest cumulative Palermo scale. |
| `ip_min` | number \| null | no | `null` | <= 1 | List mode: smallest cumulative impact probability. |
| `h_max` | number \| null | no | `null` |  | List mode: largest absolute magnitude H. |
| `limit` | integer | no | `50` | >= 1; <= 500 | Most rows to return. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `mode`, `objects`, `virtualImpactors`, `removedOn`, `page`.

## nasa_techport_project

**One TechPort project.** Details of one NASA TechPort technology project: title, status, dates, program, lead organization, technology readiness levels (begin, current, end), primary taxonomy, plain-text description and benefits, and its TechPort page. Next: call nasa_techtransfer_search for related patents and software.

- Service: `techport`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://techport.nasa.gov/api/projects/{project_id}`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `project_id` | integer | yes |  | >= 1; <= 10000000 | TechPort project id. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `projectId`, `title`, `status`, `startDate`, `endDate`, `program`, `leadOrganization`, `trl`, `taxonomy`, `description`, `benefits`, `states`, `url`.

## nasa_techport_projects

**TechPort projects updated since a date.** List NASA TechPort technology project ids updated on or after a date (default the last 7 days), newest first, with their last-updated dates. TechPort's API lists ids only. Next: call nasa_techport_project(project_id=...) for details.

- Service: `techport`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://techport.nasa.gov/api/projects`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `updated_since` | string \| null | no | `null` | pattern `^\d{4}-\d{2}-\d{2}$` | Projects updated on or after this date (default 7 days ago). |
| `offset` | integer | no | `0` | >= 0 | Index of the first project id to return. |
| `limit` | integer | no | `100` | >= 1; <= 1000 | Most project ids to return. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `updatedSince`, `projects`, `page`.

## nasa_techtransfer_search

**NASA TechTransfer patents, software and spinoffs.** Search NASA's Technology Transfer portfolio: patents available to license, issued patents, free NASA software and Spinoff stories. Returns case number, title, plain-text description, category, NASA center and (software) release type and URL, by relevance. Next: open https://technology.nasa.gov/ to request a license.

- Service: `techtransfer`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://technology.nasa.gov/api/query/{category}/{query}`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `query` | string | yes |  | len >= 2; len <= 60; pattern `^[A-Za-z0-9 .\-]+$` | Search term. |
| `category` | `patent` \| `patent_issued` \| `software` \| `spinoff` | no | `"patent"` |  | patent (available to license), patent_issued, software, spinoff. |
| `offset` | integer | no | `0` | >= 0 | Index of the first result. |
| `limit` | integer | no | `10` | >= 1; <= 100 | Most results to return. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `category`, `items`, `page`.

## nasa_tle_get

**Two-line element set for one satellite.** The current two-line element set (TLE) of one satellite by NORAD catalog number (e.g. 25544 for the ISS), with its epoch, from the third-party TLE API. Next: propagate it with an SGP4 library; TLEs age quickly (days).

- Service: `tle`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://tle.ivanstanojevic.me/api/tle/{satellite_id}`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `satellite_id` | integer | yes |  | >= 1; <= 999999999 | NORAD id (ISS = 25544). |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `tle`.

## nasa_tle_search

**Search two-line element sets.** Search current two-line element sets (TLEs) of Earth satellites by name, from the third-party TLE API listed on api.nasa.gov (mirrored from CelesTrak). Returns NORAD id, name, epoch and both TLE lines for orbit propagation (e.g. SGP4). Next: call nasa_tle_get(satellite_id=...) for one satellite.

- Service: `tle`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://tle.ivanstanojevic.me/api/tle/`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `search` | string | yes |  | len >= 1; len <= 60 | Satellite name text, e.g. ISS. |
| `page` | integer | no | `1` | >= 1; <= 500 | Result page (1-based). |
| `page_size` | integer | no | `20` | >= 1; <= 100 | Items per page. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `satellites`, `page`.

## nasa_trek_list_layers

**Solar System Trek map layers.** Search equirectangular map mosaics of the Moon, Mars or Vesta from NASA's Solar System Treks (LRO, Kaguya, MRO HiRISE/CTX, Viking, Dawn...): layer uuid, title, mission, instrument, bounding box and resolution. Next: call nasa_trek_tile_url(body=..., uuid=...) for its WMTS tile URLs.

- Service: `trek`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://trek.nasa.gov/{body}/TrekServices/ws/index/eq/searchItems`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `body` | `moon` \| `mars` \| `vesta` | yes |  |  | moon, mars or vesta. |
| `search` | string \| null | no | `null` | pattern `^[A-Za-z0-9 _.\-]{1,60}$` | Text in the layer title or label (e.g. 'WAC', 'HiRISE', 'elevation'). |
| `offset` | integer | no | `0` | >= 0 | Index of the first layer. |
| `limit` | integer | no | `20` | >= 1; <= 100 | Most layers to return. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `body`, `layers`, `page`.

## nasa_trek_tile_url

**Trek layer WMTS tile URLs.** Resolve one Solar System Treks layer to its WMTS endpoint, capabilities URL, tile URL template, tile matrix set and a level-0 sample tile, ready for a web map (Leaflet, OpenLayers, QGIS). Level 0 is 2 columns by 1 row. Next: open sample_tile_url or load capabilities_url in a GIS.

- Service: `trek`; transports: http, stdio; key: none.
- Annotations: readOnly=true, destructive=false, idempotent=true, openWorld=true.
- Upstream: `https://trek.nasa.gov/{body}/TrekServices/ws/index/getLayerServices`, `https://trek.nasa.gov/tiles/{Body}/EQ/{layer}/1.0.0/WMTSCapabilities.xml`.

| Argument | Type | Required | Default | Bounds | Description |
| --- | --- | --- | --- | --- | --- |
| `body` | `moon` \| `mars` \| `vesta` | yes |  |  | moon, mars or vesta. |
| `uuid` | string | yes |  | pattern `^[0-9a-fA-F-]{36}$` | Layer uuid from nasa_trek_list_layers. |

Result fields: `resolved`, `notes`, `nextSteps`, `source`, `body`, `uuid`, `endpoint`, `capabilitiesUrl`, `layerId`, `tileTemplate`, `tileMatrixSet`, `formats`, `sampleTileUrl`.
