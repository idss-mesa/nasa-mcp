<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# nasa-mcp research notes

Date: 2026-11-27. Purpose: record what the upstream NASA (and NASA-adjacent) web services actually do
today, so the nasa-mcp server can be ported against real behaviour rather than the published docs.
Sixteen services were probed live from one host with curl, User-Agent
`nasa-mcp/0.1.0 (+https://github.com/idss-mesa/nasa-mcp)`.

Section numbering: §1 is the api.nasa.gov key; §2-§17 are services 1-16 of the brief in the same order; §18 is the implications.

Labels: **[seen]** = observed live on 2026-11-27 (UTC evening; server clocks already read
2026-11-28 ~01:40Z); **[doc]** = read in official documentation (URL given); **[inferred]** = a reading
that was not verified; **[not run]** = not tested. Trimmed response samples were kept in a local
scratch directory (`.../scratchpad/samples/<provider>/`) that is not part of this repository.

Key used: **DEMO_KEY** (no personal key was found in `~/.config/nasa-mcp/env`). Key values are not
recorded anywhere in this file or in the samples. Only about 10 requests went through
`api.nasa.gov`; everything else used the upstream hosts directly.

Doc sources: the api.nasa.gov page is rendered by JavaScript. Its content is in
`https://github.com/nasa/api-docs` branch `gh-pages`: `assets/html/authentication.html` (rate
limits) and `assets/json/apis.json` (one `html_template` per API, 16 APIs). Below, "api-docs" means
`https://raw.githubusercontent.com/nasa/api-docs/gh-pages/assets/json/apis.json` [doc].

---

## 1. api.nasa.gov key and rate limits

| Item | Value | Label |
|---|---|---|
| Registered key default | 1,000 requests/hour per key, across all api.nasa.gov APIs; rolling window; exceeding it blocks the key for an hour | [doc] api-docs `assets/html/authentication.html` |
| DEMO_KEY | 30 requests/hour per IP and 50 requests/day per IP | [doc] same file |
| DEMO_KEY as observed | `X-RateLimit-Limit: 10` on every api.nasa.gov response; `X-RateLimit-Remaining` went 9, 8, 7, 7, 5, 4, 3, 2, 1, 1, 0 | [seen] |
| Over limit | HTTP 429, `Retry-After: 79518` (about 22 h), body `{"error":{"code":"OVER_RATE_LIMIT","message":"You have exceeded your rate limit. ..."}}` | [seen] |
| No key | HTTP 403 `{"error":{"code":"API_KEY_MISSING","message":"No api_key was supplied. Get one at https://api.nasa.gov:443"}}`; no rate-limit headers | [seen] |
| Gateway | `via: https/1.1 api-umbrella`; headers `X-RateLimit-Limit`/`X-RateLimit-Remaining` exposed via CORS | [seen] |
| Exceptions | `/mars-wmts/` and `/vesta-wmts/` answered without a key (302 to S3, no rate-limit headers) | [seen] |
| InSight backend | "no more than 2000 hits [per hour] for each individual IP" | [doc] api-docs, Insight entry |

Notes:
- DEMO_KEY is far tighter than documented: 10 requests and then a block of about 22 hours [seen].
  Two requests (NeoWs browse and an EPIC archive image) did not lower `Remaining`. These were probably
  cache hits [inferred].
- Several api.nasa.gov responses echo the key back inside the body (NeoWs `links.self/next/previous`)
  [seen]. The server must redact `api_key=` from every upstream URL before it returns, logs or caches it.

---

## 2. APOD (Astronomy Picture of the Day)

### 2.1 New endpoint: `https://science.nasa.gov/wp-json/wp/v2/apod-basic`

api-docs says: "As of September 10, 2026 this API has been migrated to use the new WordPress API ...
The legacy APOD API will be taken offline December 1, 2026" and "concept_tags, hd, and thumbs are now
disabled" [doc] api-docs APOD entry. The documented parameters (`date`, `start_date`, `end_date`,
`count` ≤ 25, `api_key`) do **not** match the live service.

Live schema: `OPTIONS` on the route returns
`args: page (int, default 1), per_page (int, default 25), date_from (string), date_to (string)` [seen].

| Parameter | Behaviour | Label |
|---|---|---|
| (none) | newest first, 25 items, 279,794 B (each item embeds a full HTML page) | [seen] |
| `per_page` | 1-25. Values above 25 (26, 30, 50, 100, 500) silently return 25. `0` and `-1` return 1 | [seen] |
| `page` | 1-based. Out of range (`page=99999`) → `200 []`. Non-numeric (`page=abc`) → ignored | [seen] |
| `date_from`, `date_to` | **YYMMDD** format (e.g. `261101`). `YYYY-MM-DD`, `YYYYMMDD`, ISO datetime and `YYYY/MM/DD` all fail with 400 | [seen] |
| two-digit year | 95-99 → 1995-1999, 00-26 → 2000s (`991230..000102` gave 1999-12-30 to 2000-01-02) | [seen] |
| range order | results newest first. `date_from > date_to` → `200 []` with `X-WP-Total: 0` | [seen] |
| `date`, `start_date`, `end_date`, `count`, `thumbs` | silently ignored (returns the default newest 25) | [seen] |
| `api_key` | not needed; ignored if sent | [seen] |
| Headers | `X-WP-Total: 11480`, `X-WP-TotalPages` (by `per_page`), `cache-control: max-age=60`, no CORS allow-origin for `*` | [seen] |

Single-day routes [seen]:
- `GET /apod-basic/{YYMMDD}`: one object (not a list). Missing day → 404
  `{"code":"apod_basic_not_found","message":"APOD not found.","data":{"status":404}}` (e.g. 950617; the
  archive has early gaps).
- `GET /apod-basic/{YYMMDD}/html` → `text/plain` body holding a standalone HTML page (7 KB).

Error shape (bad date) [seen]: HTTP 400
`{"code":"rest_invalid_param","message":"Invalid parameter(s): date_from","data":{"status":400,"params":{"date_from":"Invalid parameter."},"details":[]}}`.

Item fields [seen]: `date` (YYYY-MM-DD), `post_id` (int), `title`, `permalink`, `media_type`
(`image`|`video`), `explanation` (HTML, prefixed `<strong>Explanation:</strong>`, ends with
"Tomorrow's picture: ..."), `credit` and `copyright` (HTML with `<a>` tags; often identical),
`alt`, `url`, `hdurl`, `basic_html` (full HTML page), `basic_html_url`.

Quirks [seen]:
- `url` is the **article page** (same as `permalink`), not the image. The image is `hdurl`
  (`https://assets.science.nasa.gov/dynamicimage/...jpg?w=3828&h=3798&fit=clip`).
- For `media_type: video`, `hdurl` is a still PNG. The MP4 appears only in `basic_html` as
  `<video><source src="https://assets.science.nasa.gov/content/dam/.../*.mp4">`.
- Old entries (e.g. 1995-06-20) have a generic placeholder `hdurl` (`.../news-thumbnail.png`).
- `basic_html` makes up about 90 % of the payload. Drop it.

### 2.2 Legacy `https://api.nasa.gov/planetary/apod` (offline 2026-12-01)

- Works with an api_key. `date=2026-11-25&thumbs=true` → 200 [seen]. But the content was **wrong**:
  `title: "NASA Science"`, `url`/`hdurl` = the NASA logo PNG, and `explanation` = the text of the
  2026-11-27 entry. Fields: `date, explanation, hdurl, media_type, service_version ("v1"), title, url`
  (no `copyright`, no `thumbnail_url` despite `thumbs=true`) [seen].
- Field differences, legacy → new: `service_version`, `concept_tags`, `thumbnail_url` gone. New:
  `post_id`, `permalink`, `credit`, `alt`, `basic_html`, `basic_html_url`. `url` changes meaning (image →
  page). `explanation` changes from plain text to HTML. `count` (random) has no equivalent
  [seen + doc api-docs].

---

## 3. NeoWs (`https://api.nasa.gov/neo/rest/v1`)

| Endpoint | Params | Label |
|---|---|---|
| `/feed` | `start_date`, `end_date` (YYYY-MM-DD; end defaults to start+7 d); max span 7 days | [doc] api-docs; [seen] |
| `/neo/{id}` | SPK-ID (e.g. 3542519, 2217628) | [doc]; [seen] |
| `/neo/browse` | `page` (0-based), `size` | [seen] |

Responses [seen]:
- feed: `{element_count, links{next,previous,self}, near_earth_objects{"YYYY-MM-DD":[neo,...]}}`.
  2026-11-27..28 → 13 objects, 15 KB. The date keys are not sorted (`2026-11-28` came before `2026-11-27`).
- neo object: `id`, `neo_reference_id`, `name`, `nasa_jpl_url`, `absolute_magnitude_h`,
  `estimated_diameter{kilometers|meters|miles|feet:{estimated_diameter_min,max}}`,
  `is_potentially_hazardous_asteroid`, `is_sentry_object`, `close_approach_data[]` with
  `close_approach_date`, `close_approach_date_full` ("2026-Nov-28 02:47"), `epoch_date_close_approach`
  (ms), `relative_velocity{kilometers_per_second,...}` and `miss_distance{astronomical,lunar,kilometers,miles}`
  (**numbers as strings**), `orbiting_body`.
- `/neo/{id}` and browse add `designation`, `orbital_data{...}` (strings, e.g. `eccentricity ".3355"`,
  `orbit_class{orbit_class_type,...}`) and the **full** close-approach history: 3542519 has 282
  approaches from 1900 to 2200 and a 121 KB body, including approaches to `Merc`, `Venus`, etc.
- browse: `{links, page{size, number, total_elements: 63158, total_pages}, near_earth_objects[]}`.
- `links.*` URLs are `http://` and contain `api_key=<key>`.

Errors [seen]: 8-day feed → 400
`{"code":400,"error_message":"Date Format Exception - Expected format (yyyy-mm-dd) - The Feed date limit is only 7 Days","http_error":"400 BAD_REQUEST","request":"http://api.nasa.gov/rest/v1/feed?..."}`.
Bad id → [not run] (quota).

---

## 4. DONKI (space weather)

**The api.nasa.gov proxy is broken.** `GET https://api.nasa.gov/DONKI/FLR?startDate=...&endDate=...`
→ 404 `{"timestamp":"...","status":404,"error":"Not Found","path":"/DONKI-API/get/FLR/"}` [seen]. The
gateway rewrites to a trailing-slash path that the new backend rejects: the same 404 appears when
calling the backend directly with a trailing slash [seen].

The old direct host `https://kauai.ccmc.gsfc.nasa.gov/DONKI/WS/get/...` timed out (IPv4 and IPv6,
60 s) [seen]. DONKI now lives under `https://ccmc.gsfc.nasa.gov/DONKI/` (Next.js UI). Its API
reference is a Scalar page backed by an OpenAPI 3.0.1 spec at
`https://ccmc.gsfc.nasa.gov/DONKI/api/openapi/` (title "DONKI-API", version 2.0, server
`https://ccmc.gsfc.nasa.gov/DONKI-API`) [doc + seen].

**Working base URL: `https://ccmc.gsfc.nasa.gov/DONKI-API/get/{type}`. No key; no trailing slash** [seen].

Endpoints and params from the spec [doc `.../DONKI/api/openapi/`]:

| Path | Params (default) |
|---|---|
| `CME` | `startDate`, `endDate` (**required** in the spec; no dates → 400), `mostAccurateOnly` (false), `completeEntryOnly` (false), `speed` (0), `halfAngle` (0), `catalog` (ALL), `keyword` (NONE), `feature` (ALL), `version` (Latest) |
| `CMEAnalysis` (+ `CMEAnalysis.txt`) | dates, `mostAccurateOnly` (true), `completeEntryOnly` (true), `speed`, `halfAngle`, `catalog`, `keyword`, `feature`, `version` |
| `GST`, `MPC`, `RBE`, `HSS` | dates, `catalog` (ALL), `version` |
| `IPS` | dates, `location` (ALL), `catalog` (ALL), `version` |
| `FLR` | dates, `catalog` (M2M_CATALOG), `class` (ALL), `version` |
| `SEP` | dates, `catalog` (M2M_CATALOG), `version` |
| `WSAEnlilSimulations` | dates |
| `notifications` | dates, `type` (ALL) |
| `event` | `activityID`, `version` (both required) |
| `CME/url` | `activityID` |

Dates use `yyyy-MM-dd`. Default range = the last 30 days [doc api-docs]. `FLR` with no dates returned
2026-11-05..2026-11-27 [seen].

Observed [seen]:
- FLR 2026-11-20..27 → 5 items: `flrID, catalog, instruments[{displayName}], beginTime, peakTime,
  endTime` (`"2026-11-26T04:58Z"`), `classType` ("B6.4"), `sourceLocation` ("S12E90"), `activeRegionNum`,
  `note, link, linkedEvents[{activityID}], sentNotifications, submissionTime, versionId`.
- CME 2026-11-24..27 → 30 items, 59 KB: `activityID, catalog, startTime, instruments, sourceLocation,
  activeRegionNum, note, morphologyKeywords, sourceSignatureKeywords, generalNoteKeywords,
  cmeAnalyses[{isMostAccurate, time21_5, latitude, longitude, halfAngle (deg), speed (km/s), type,
  featureCode, measurementTechnique, enlilList, ...}], linkedEvents, sentNotifications, link,
  submissionTime, versionId`.
- notifications → `messageType, messageID, messageURL, messageIssueTime, linkedEvents, messageBody`
  (Markdown-ish text). Here `linkedEvents` is a **string** holding a Python-repr list
  (`"[{'activityID': ...}]"`).
- WSAEnlilSimulations → `simulationID, modelCompletionTime, au, cmeInputs, estimatedShockArrivalTime,
  isEarthGB, isEarthMinorImpact, rmin_re, kp_18/90/135/180, estimatedDuration, impactList,
  simulationOutputLinks, link`.
- **Empty result: HTTP 200 body `[]`** (GST for November 2026).
- **Bad date (`startDate=2026-13-40`) is silently ignored** and returns the default range (200), not a 400.
- CME without dates → 400 `{"timestamp":...,"status":400,"error":"Bad Request","path":"/DONKI-API/get/CME"}`.
- The response header `x-rate-limit-remaining: 119` appeared via the gateway, which points to a backend limit [inferred].

---

## 5. EPIC (DSCOVR Earth images)

Direct host `https://epic.gsfc.nasa.gov/api/...` works with **no key**, CORS `*` [seen]. Via
api.nasa.gov the API is `https://api.nasa.gov/EPIC/api/...` [doc api-docs]. Its JSON endpoint was
[not run] (quota ran out: 429).

| Path | Result [seen] |
|---|---|
| `/api/natural` | latest day (2026-11-25), 12 images, list of objects |
| `/api/natural/date/YYYY-MM-DD` | 2026-11-20 → 13 images |
| `/api/natural/all` | 3,696 objects `{"date":"YYYY-MM-DD"}`, **newest first**, 81 KB |
| `/api/natural/available` | 3,696 plain strings, **oldest first** (2015-06-13 … 2026-11-25), 48 KB |
| `/api/enhanced` | latest enhanced day is 2026-11-23 (lags natural); `image` prefix `epic_RGB_` vs `epic_1b_` |
| `/api/natural/date/2026-13-40`, `/date/2010-01-01` | `200 []` (no error for a bad or out-of-range date) |

Image object [seen]: `identifier` ("20261125001751"), `caption`, `image` ("epic_1b_20261125001751"),
`version` ("04"), `date` ("2026-11-25 00:13:03"; differs from the time in `identifier`),
`centroid_coordinates{lat,lon}`, `dscovr_j2000_position{x,y,z}`, `lunar_j2000_position`,
`sun_j2000_position` (km [inferred]), `attitude_quaternions{q0..q3}`, plus a duplicate `coords{...}` block.

Archive URL pattern (all 200, no key) [seen]:
`https://epic.gsfc.nasa.gov/archive/{natural|enhanced}/{YYYY}/{MM}/{DD}/{png|jpg|thumbs}/{image}.{png|jpg}`.
Example sizes: png 3.4 MB, jpg 256 KB, thumbs jpg 6.8 KB. `thumbs` uses `.jpg`. The date in the
path comes from `date`/`identifier` [seen]. Through api.nasa.gov
(`/EPIC/archive/...?api_key=`) the thumbnail also returned 200 `image/jpeg` [seen], but that path uses quota.

---

## 6. InSight Mars weather (`https://api.nasa.gov/insight_weather/?feedtype=json&ver=1.0`)

- 200, 36.5 KB [seen]. Top-level keys: the sol numbers `"675"…"681"`, `sol_keys`, `validity_checks`.
- **Frozen**: sols 675-681, `First_UTC` 2020-10-19. The mission ended in December 2022. The docs say
  "(Last Updated: 3/30/2021)" and "significant missing data" [doc api-docs].
- Per sol: `AT` (air temperature, °C [doc]), `HWS` (horizontal wind speed, m/s [doc]), `PRE` (pressure, Pa
  [doc]), each `{av, ct, mn, mx}`. Also `WD` (wind-direction histogram keyed "0"-"15" plus
  `most_common`, each `{compass_degrees, compass_point, compass_right, compass_up, ct}`),
  `First_UTC`, `Last_UTC`, `Month_ordinal`, `Season`, `Northern_season`, `Southern_season`.
  [seen keys; units from the InSight PDF linked in api-docs, not re-read: [doc] (inferred)].
- `validity_checks`: per sol and sensor `{sol_hours_with_data[], valid}`, plus `sol_hours_required`
  and `sols_checked` [seen].

---

## 7. TechTransfer (`https://api.nasa.gov/techtransfer` → `https://technology.nasa.gov/api`)

- `https://api.nasa.gov/techtransfer/patent/?engine&api_key=...` → **302 to `https://technology.nasa.gov/api/`**
  (the doc page; the query is lost) [seen]. Treat as dead.
- Working direct host, no key: `https://technology.nasa.gov/api/query/{patent|software|spinoff}/{term}` [seen]
  (`/api/api/patent/{term}` also answered the same [seen]). CORS allows only `https://technology.nasa.gov`.
  Other categories documented: `patent_issued` [doc api-docs].
- Response: `{results[[13 positional values]], count, total, perpage: 10, page: 0}`. **All matches are returned**
  despite `perpage: 10` (patent "engine" 32, software "orbit" 39, spinoff "water" 211 rows / 198 KB) [seen].
  `?page=1` on patent/engine changed the result to `count 72` with `page` still 0. Paging semantics are unclear [seen].
- Row layout (all 13 entries in every row seen) [seen]:

| idx | patent | software | spinoff |
|---|---|---|---|
| 0 | id (case no., e.g. `LEW-TOPS-168`) | internal id (hex) | internal id (hex) |
| 1 | case number | case number (`GSC-15728-1`) | spinoff id (`GSFC-SO-252`) |
| 2 | title (HTML `<span class="highlight">`) | title (HTML) | title (HTML) |
| 3 | abstract/description (HTML, long) | description | description |
| 4 | case number again | case number again | id again |
| 5 | category ("Power Generation and Storage") | category ("aeronautics") | category |
| 6 | "" | release type ("Open Source") | "" |
| 7 | "" | "" | "" |
| 8 | "" | URL (e.g. sourceforge) | "" |
| 9 | center ("GRC") | center ("GSFC") | center |
| 10 | image URL or "" | "" | "" |
| 11 | "" | "" | "" |
| 12 | relevance score (float) | score | score |

  The meanings of idx 6-8 and 11 for patents are not determined [inferred from the three samples only].

---

## 8. Trek WMTS (Moon / Mars / Vesta)

api-docs lists `https://api.nasa.gov/mars-wmts/catalog/{layer}/1.0.0/WMTSCapabilities.xml` (23 Mars
layers) and `https://api.nasa.gov/vesta-wmts/catalog/{layer}/...` (7 Vesta layers). For the Moon it
points to `https://trek.nasa.gov/tiles/apidoc/trekAPI.html?body=moon` [doc api-docs].

api.nasa.gov route [seen]:
- The Mars capabilities request → 302 to a pre-signed S3 URL
  (`data-nasa-bucket-production.s3.us-east-1.amazonaws.com/datasets/public/mars.data/catalog/...`,
  `X-Amz-Expires=3600`) after **30.5 s**. The S3 document (7.8 KB) is valid WMTS. Its `ResourceURL`
  template points back to `https://api.nasa.gov/mars-wmts/catalog/<layer>/1.0.0//{Style}/...jpg`
  (note the `//`).
- vesta-wmts without a key → same 302-to-S3 pattern in 0.5 s.
- A Mars **tile** via api.nasa.gov (`.../default/default028mm/0/0/0.jpg`) **timed out after 60 s**.
- `https://api.nasa.gov/mars-wmts/catalog/` → 404 "File does not exist". There is no layer index.

trek.nasa.gov (works, fast, CORS `*`) [seen]:
- Capabilities: `https://trek.nasa.gov/tiles/{Moon|Mars|Vesta}/EQ/{layer}/1.0.0/WMTSCapabilities.xml`
  (Moon LRO_WAC_Mosaic_Global_303ppd_v02 7.2 KB in 0.08 s; Mars Mars_Viking_MDIM21_ClrMosaic_global_232m
  200). Vesta `global_LAMO` is 404 at trek.nasa.gov: the layer names differ from the api.nasa.gov ones.
- Tile: `https://trek.nasa.gov/tiles/Moon/EQ/LRO_WAC_Mosaic_Global_303ppd_v02/1.0.0/default/default028mm/0/0/0.jpg`
  → 200 image/jpeg 49 KB in 0.1 s. Level 0 = 2 columns × 1 row [doc trekAPI.html].
- Layer list (Solr JSON) built by the doc page's JS from `https://trek.nasa.gov/tiles/apidoc/config/config.json`:
  `https://trek.nasa.gov/{moon|mars|vesta}/TrekServices/ws/index/eq/searchItems?start=0&rows=N&facetKeys=itemType|serviceTypes&facetValues=product|Mosaic`
  → `response.numFound` Moon 1,238, Mars 222, Vesta 15. Each doc has `title, productLabel, item_UUID,
  bbox ("W,S,E,N"), projection, resolution, description, serviceTypes, mission, instrument` (no endpoint).
  For polar projections use `/index/polar/` [doc config.json].
- Endpoint per layer: `https://trek.nasa.gov/{body}/TrekServices/ws/index/getLayerServices?uuid={item_UUID}`
  → docs `{serviceType:"Mosaic", protocol:"WMTS", endPoint:"https://trek.nasa.gov/tiles/Vesta/EQ/VestaHAMOLAMOBlend.eq", layerId}`
  (plus an ArcGIS ImageServer entry). `{endPoint}/1.0.0/WMTSCapabilities.xml` → 200 [seen].
- Tile extension (`.png`/`.jpg`) varies by layer. Read it from `ResourceURL` [doc + seen].

---

## 9. GIBS (Earth imagery)

- `https://gibs.earthdata.nasa.gov/wmts/epsg4326/best/1.0.0/WMTSCapabilities.xml` → 200,
  **5,327,868 B uncompressed / 178,267 B gzip**, 8.3 s, **1,332 `<Layer>`** and 1,339 `<TileMatrixSet>`
  elements [seen]. Each layer has a `Title`, `Identifier`, colormap/legend links, a `Time` dimension
  (`<Default>`, `<Value>start/end/period</Value>`), a `TileMatrixSetLink` (e.g. `2km`, `250m`), a `Format`,
  and `ResourceURL` templates
  `https://gibs.earthdata.nasa.gov/wmts/epsg4326/best/{Layer}/default/{Time}/{TileMatrixSet}/{TileMatrix}/{TileRow}/{TileCol}.png` [seen].
- WMS snapshot [seen]:
  `https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=MODIS_Terra_CorrectedReflectance_TrueColor&CRS=EPSG:4326&BBOX=30,-120,40,-105&WIDTH=600&HEIGHT=400&FORMAT=image/jpeg&TIME=2026-11-20`
  → 200 JPEG 600×400, 74 KB, 0.6 s. With WMS 1.3.0 and EPSG:4326 the BBOX order is **lat,lon**
  (`minLat,minLon,maxLat,maxLon`) [inferred from the OGC 1.3.0 axis order; the image looked right by size only].
- WMS error: unknown layer → **HTTP 200** `text/xml` `<ServiceExceptionReport><ServiceException code="LayerNotDefined">...`
  [seen]. Check the Content-Type, not the status.
- Lighter metadata [seen]: `https://gibs.earthdata.nasa.gov/layer-metadata/v1.0/{Identifier}.json`
  (e.g. MODIS_Terra_CorrectedReflectance_TrueColor: 2 KB; keys `title, subtitle, ongoing, measurement,
  retentionPeriod, daynight, conceptIds[], orbitTracks, orbitDirection, layerPeriod`). The directory
  index `.../layer-metadata/v1.0/` is an HTML list of 1,354 links (160 KB). There is no aggregate JSON.
  Worldview's `wv.json` is a possible aggregate [not run].

---

## 10. EONET v3 (`https://eonet.gsfc.nasa.gov/api/v3`)

- No key. `X-RateLimit-Limit: 60` was seen once, but was not seen on later calls [seen].
- **Content-Type is inconsistent**: sometimes `application/rss+xml` for a JSON body (`/events`,
  `/categories`, `/sources`, `/events/geojson`), sometimes `application/json` [seen]. Parse the body as JSON whatever the header says.
- `/events` params [seen working]: `status` (open|closed|all), `limit`, `days`, `category` (id),
  `bbox=minLon,maxLat,maxLon,minLat` (as in the EONET docs: upper-left then lower-right, e.g.
  `-125,49,-66,24`) [doc https://eonet.gsfc.nasa.gov/docs/v3, not re-read: (inferred)], `start`, `end` (YYYY-MM-DD), `source`.
- Response: `{title, description, link, events[]}`. Event = `{id ("EONET_26661"), title, description,
  link, closed (null|ISO), categories[{id,title}], sources[{id,url}], geometry[{magnitudeValue,
  magnitudeUnit ("acres"), date, type ("Point"|"Polygon"), coordinates [lon,lat]}]}` [seen].
- `/events/geojson` → `FeatureCollection` [seen].
- `/categories` → 13: drought, dustHaze, earthquakes, floods, landslides, manmade, seaLakeIce,
  severeStorms, snow, tempExtremes, volcanoes, waterColor, wildfires. Each has `link`, `description`,
  `layers` [seen].
- `/sources` → 33 `{id, title, source, link}` [seen].
- Empty: `category=volcanoes&status=all&days=60` → `200 {"events": []}` [seen].
- **Danger**: an unknown `category=notacat` or a malformed `start=2026-99-01` is silently ignored. The
  server returned **all 7,260 events, 5.0 MB, 17 s** [seen]. Validate on the client and always send `limit`.

---

## 11. NASA Image and Video Library (`https://images-api.nasa.gov`)

- No key, CORS `*` [seen].
- `/search`: `q`, `media_type` (image|video|audio), `year_start`, `year_end`, `page` (1-based),
  `page_size` (1000 worked: 1.9 MB) [seen]. Also documented: `center, description, keywords,
  location, nasa_id, photographer, title` [doc https://images.nasa.gov/docs/images.nasa.gov_api_docs.pdf, not re-read: (inferred)].
- Response: `{collection:{version "1.1", href, items[], metadata{total_hits}, links[{rel:"next"|"prev", href}]}}`.
  Item = `{href (collection.json), data[{nasa_id, title, description, center, date_created, keywords[],
  media_type, album[]...}], links[{href, rel ("preview"|"alternate"|"canonical"), render, width, height, size}]}` [seen].
- **Result window max 10,000**: `page=100&page_size=100` → 200, `page=101&page_size=100` → 400
  `{"reason":"Maximum number of search results have been displayed. Please refine your search."}` [seen].
- No `q` → 400 `{"reason":"Expected 'q' text search parameter or other keywords."}` [seen].
- `/asset/{nasa_id}` → `collection.items[{href}]` (`~orig/~large/~medium/~small/~thumb.jpg`, `metadata.json`).
  The hrefs are **`http://`**; the `links` in search are `https://` [seen]. Some video ids and hrefs contain spaces [seen].
- `/metadata/{nasa_id}` → `{"location":"https://images-assets.nasa.gov/image/<id>/metadata.json"}`. That file holds
  62 `AVAIL:*` / EXIF-like keys [seen].
- `/captions/{nasa_id}` → video: `{"location":".../<id>.vtt"}`. Image: 400
  `{"reason":"Captions require video; got mediatype=image"}` [seen].
- Unknown id → 404 `{"reason":"No AssetDB records for nasaid=..."}` [seen].

---

## 12. JPL SSD/CNEOS (`https://ssd-api.jpl.nasa.gov`)

All endpoints: no key, JSON, `signature{source, version}` in every response [seen]. Docs:
`https://ssd-api.jpl.nasa.gov/doc/{cad,fireball,sentry,scout,nhats,sbdb}.html` [doc, linked from error `moreInfo`].

| API | Signature version | Shape [seen] |
|---|---|---|
| `cad.api` | 1.5 | columnar: `count` (int), `total`, `fields[11]` = `des, orbit_id, jd, cd, dist, dist_min, dist_max, v_rel, v_inf, t_sigma_f, h`, `data[[str,...]]` |
| `fireball.api` | 1.2 | columnar: `count` (**string**), `fields[9]` = `date, energy, impact-e, lat, lat-dir, lon, lon-dir, alt, vel`, `data` (nulls allowed) |
| `sentry.api` | 2.0 | summary mode: `count` "2259", `data[{des, fullname, id, ip, ps_cum, ps_max, ts_max, n_imp, range, diameter, h, v_inf, last_obs, last_obs_jd}]` (**objects**, 592 KB); `des=29075` → `{summary{...}, data[{date, ip, ps, ts, energy, sigma_vi}]}` |
| `scout.api` | 1.3 | `count` "28", `data[{objectName, neoScore, phaScore, ieoScore, moid, caDist, H, Vmag, ra, dec, rate, unc, nObs, arc, tEphem, lastRun, ...}]` (objects) |
| `nhats.api` | 1.3 | `count` "7233", `data[{des, fullname, h, min_size, max_size, occ, min_dv{dv,dur}, min_dur{dv,dur}, n_via_traj, obs_start, obs_end, obs_mag, ...}]` (objects, 2.6 MB unfiltered) |
| `sbdb.api` | 1.3 | `{object{des, fullname, shortname, spkid, kind, neo, pha, orbit_class{code,name}, orbit_id, prefix}, orbit{epoch, elements[{name,label,title,value,sigma,units}], moid, condition_code, ...}, phys_par[...] (with phys-par=1), signature}` |

- CAD units: `dist*` in au, `v_rel`/`v_inf` in km/s, `cd` = "2026-Nov-27 04:33" TDB, `t_sigma_f` = "00:02" /
  "< 00:01" [doc cad.html (inferred)]. Defaults: `date-min=now`, `date-max=+60d`, `dist-max=0.05`
  (no params → 24 rows, 2026-11-28 … 2027-01-23) [seen count; defaults doc (inferred)]. Key params:
  `date-min, date-max, dist-min, dist-max, h-min, h-max, des, body, sort, limit, pha, nea, comet, neo, fullname` [doc (inferred)].
  `limit=3` → `count 3, total 16` [seen].
- All values are **strings** except some ints (`count` in cad, `nObs`, `n_imp`) [seen].
- Errors [seen]:
  - bad value → 400 `{"code":"400","message":"invalid value specified for query parameter 'date-min': invalid month (13) ...","moreInfo":"https://ssd-api.jpl.nasa.gov/doc/cad.html"}`
  - unknown param → 400 `{"code":"400","message":"one or more query parameter was not recognized",...}` (strict; do not pass extra params)
  - sbdb not found → **HTTP 200** `{"code":"200","message":"specified object was not found","moreInfo":...}`
  - sbdb ambiguous (`sstr=Hal*`) → **HTTP 300** `{"message":"specified query matched more than one object","list":[{pdes,name},...]}`
  - sentry removed object (`des=99942`, Apophis) → 200 `{"removed":"2021-02-21 08:22:28","error":"specified object removed",...}`

---

## 13. Exoplanet Archive TAP (`https://exoplanetarchive.ipac.caltech.edu/TAP/sync`)

- `GET ?query=<ADQL>&format=json` → JSON **array of row objects**. Numbers are JSON numbers, ~2.3 s
  per query even for tiny ones [seen]. `format=csv` → `text/plain` CSV with a header row [seen].
- `pscomppars` columns checked [seen]: `pl_name, hostname, disc_year (int), discoverymethod, pl_orbper
  (days), pl_rade (Earth radii), pl_bmasse (Earth masses), pl_eqt (K), sy_dist (pc), ra, dec (deg)`
  [units doc https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html (inferred)].
  `count(*)` = **6,473** planets [seen].
- Row limit: `select top N ...` works, but **TOP is applied before ORDER BY**. `top 3 ... where
  disc_year=2024 order by pl_name` returned Gliese 12 b, TOI-1758 b, TOI-6130 b, whereas the true
  first three are 2MASS J0359…, 2MASS J1101…, 2MASS J1155… [seen]. The TAP `maxrec=N` parameter
  limits correctly **after** ordering [seen]. Use `maxrec`.
- Error: invalid column → **HTTP 400** `application/xml` VOTable
  `<INFO name="QUERY_STATUS" value="ERROR">ORA-00904: 'PL_NME': invalid identifier</INFO>`, even with
  `format=json` [seen].

---

Addendum (2026-11-27, [seen]): the archive's web application firewall answers **HTTP 403** to
a query containing `is not null` (`... and sy_dist is not null`); the same query with
`sy_dist > 0` returns 200. nasa-mcp filters nulls with `>= 0` on the numeric sort column.

## 14. OSDR (`https://osdr.nasa.gov/osdr/data`)

All three work, no key [seen]. CORS `access-control-allow-origin: osdr.nasa.gov` only.
- `/search?term=...&type=cgene&from=0&size=N` → Elasticsearch shape `{took, timed_out, _shards,
  hits{total, max_score, hits[{_index, _id, _score, _source{Accession ("OSD-209"), "Study Title",
  "Study Description", organism[], "Material Type", "Data Source Type", Mission{Name,Start Date,End Date},
  "Study Public Release Date" (epoch s), ...}}]}}`. The keys contain spaces [seen]. Without `type`, the
  results mix external sources (`ebi_pride`, etc.): "mouse liver" → 1,657 hits vs 43 for `type=cgene` [seen].
- `/osd/meta/{n}` → `{hits, input, study{"OSD-87":{ISA-JSON investigation: comments, ontologySourceReferences,
  people, publications, studies[{title, description, assays, factors, protocols, materials, ...}], version}}}`,
  51 KB [seen].
- `/osd/files/{n}` (ranges `87-88` allowed) → `{hits, input, page_number (1-based), page_size (25),
  page_total, studies{"OSD-87":{file_count, study_files[{category, file_name, file_size (B), date_created
  (epoch s float), remote_url ("/geode-py/ws/studies/OSD-87/download?source=datamanager&file=..."),
  restricted, visible}]}}, success, total_hits, valid_input}` [seen]. `remote_url` is relative to `https://osdr.nasa.gov`.
- Not found: `/osd/meta/999999` → **200** `{"hits":0,"input":"999999","study":{},"success":true}` [seen].
- `page=0` on files returned `hits 0` and empty `studies` despite `total_hits 2`. Use 1-based pages [seen].

---

## 15. SSCWeb REST (`https://sscweb.gsfc.nasa.gov/WS/sscr/2`)

Doc: `https://sscweb.gsfc.nasa.gov/WebServices/REST/` [doc].
- `GET /observatories` with `Accept: application/json` → 200, 101 KB, **327 observatories** [seen]. Without
  the Accept header it returns `application/xml` [seen].
- **JSON is Jackson type-tagged**: every object is `["java.class.Name", {...}]` and every list is
  `["java.util.ArrayList", [...]]`, e.g.
  `["gov.nasa.gsfc.sscweb.schema.ObservatoryResponse",{"Observatory":["java.util.ArrayList",[["...ObservatoryDescription",{"Id":"ace","Name":"ACE","Resolution":720,"StartTime":["javax.xml.datatype.XMLGregorianCalendar","1997-08-25T17:48:00.000+00:00"],...}]]]}]` [seen]. A generic "untag" function is needed.
- Locations: `GET /locations/{obs[,obs]}/{start},{end}/{coords[,coords]}/` with basic ISO 8601
  (`20261127T000000Z`). Coordinate systems: `geo, gm, gse, gsm, sm, geitod, geij2000` (default gse).
  Optional `?resolutionFactor=N` [doc]. Example `/locations/iss/20261127T000000Z,20261127T000300Z/geo,gse/`
  → `Result.Data[{Id, Coordinates[{CoordinateSystem, X[], Y[], Z[] (km), Latitude[], Longitude[], LocalTime[]}],
  Time[], RadialLength[]}]`, 1-minute ISS samples [seen]. `POST /locations`, `/graphs`, `/conjunctions` take XML/JSON request entities [doc].
- Errors: invalid satellite → **HTTP 200** with `Result.StatusCode "ERROR"`, `StatusSubCode "INVALID_SATELLITE"`,
  `StatusText ["Invalid satellite name 'notasat'"]` [seen]. HTTP 429/503 come with `Retry-After` [doc].

---

## 16. Techport (`https://techport.nasa.gov/api`)

- **No auth needed** for reads [seen]. `GET /api` returns an OpenAPI 3.0.0 spec (v4.5.3, 88 KB) that
  declares a `bearerAuth` JWT scheme, but no operation requires it [seen].
- `/api/projects?updatedSince=YYYY-MM-DD` → `{projects[{projectId, lastUpdated, favorited, detailedFunding}], totalCount}`
  (2026-11-20 → 39) [seen]. `updatedSince` is "required" in the spec, but **omitting it returns every project id
  (1.9 MB)** [seen].
- `/api/projects/{id}` → `{projectId, project{title, startDate, endDate, program{...}, description (HTML),
  benefits, status, trlBegin/Current/End, leadOrganization, otherOrganizations, projectContacts,
  primaryTx, technologyOutcomes, primaryImage, libraryItems, states, ...}}` (17792: 66 KB) [seen].
- Unknown id → 404 `{"code":404,"message":"Object not found - No object associated with the provided ID.","redirect":true}` [seen].
- Search: `/api/projects/search?query=solar%20sail` → `{results[full project objects], stats, total: 184,
  offset: 0, spellingSuggestions}`, **all hits in one response (1.1 MB)** [seen]. A wrong parameter name
  (`searchQuery=`) was ignored and returned **all 21,230 projects, 116 MB** [seen]. Always cap the download size.
- The api.nasa.gov `/techport` proxy was [not run].

---

## 17. TLE API (`https://tle.ivanstanojevic.me/api/tle`)

Not a NASA host. It is listed in api-docs ("TLE API") [doc].
- https works. `/api/tle?search=ISS` → **301** to `/api/tle/?search=ISS` (HTML meta-refresh body).
  Use the trailing slash [seen].
- `/api/tle/?search=ISS&page=1&page-size=2` → Hydra JSON-LD `{@context, @id, @type "Tle[]", totalItems: 29,
  member[{@id, @type, satelliteId, name, date (ISO), line1, line2}], parameters{search, sort ("popularity"),
  sort-dir ("desc"), page, page-size}, view{first, next, last}}` [seen].
- `page-size` max 100. `200` → 400 `{"response":{"message":"[page-size] This value should be less than or equal to 100."}}` [seen].
- `/api/tle/25544` → single object (`ISS (ZARYA)`, epoch 2026-11-27T09:29:25+00:00) [seen]. Unknown → 404
  `{"response":{"message":"Unable to find record with id 99999999"}}` [seen].
- Response times about 0.6-1.3 s [seen].

---

## 18. Implications for nasa-mcp

**Dead or broken upstream (as of 2026-11-27):**
1. **DONKI via api.nasa.gov**: 404 on every type (trailing-slash rewrite). Call
   `https://ccmc.gsfc.nasa.gov/DONKI-API/get/{type}` directly (no key, never add a trailing slash).
   kauai.ccmc is unreachable. Validate dates on the client, because the server ignores bad ones. Always
   send `startDate`/`endDate` (required for CME). Parse `notifications[].linkedEvents` from a Python-repr string.
2. **TechTransfer via api.nasa.gov**: 302 to the docs page. Use `https://technology.nasa.gov/api/query/{kind}/{term}`.
   Map the 13-element rows to named fields per kind. Strip `<span class="highlight">`. Paginate client-side.
3. **Legacy APOD** goes offline 2026-12-01 and already returns wrong content. Do not use it.
4. **InSight weather**: frozen at sols 675-681 (Oct 2020). Expose it as an archival snapshot (or drop it) and
   say so in the tool description.
5. **api.nasa.gov mars-wmts/vesta-wmts**: 30 s redirects, 60 s tile timeouts, no index. Use trek.nasa.gov.

**APOD (new WordPress endpoint):** convert the user's `YYYY-MM-DD` to `YYMMDD` for `date_from`/`date_to`
(or `/apod-basic/{YYMMDD}` for one day; map 404 to "no APOD for this date"). Clamp `per_page` to 1..25 and paginate
with `X-WP-TotalPages`. The earliest date is 1995-06-16, and there are gaps. Emulate `count` (random)
client-side, e.g. random `page` with `per_page=1` from `X-WP-Total`. Return `hdurl` as the image URL. For
videos, pull the `<video><source src>` from `basic_html`. Strip HTML from `explanation`, `credit` and
`copyright`, then drop `basic_html`. No api_key.

**Key handling:** use the api.nasa.gov key only for NeoWs, InSight and optionally EPIC. Redact `api_key=...`
from every echoed URL (NeoWs `links`). Surface 429 `OVER_RATE_LIMIT` with `Retry-After` as a rate-limit error.
Warn the operator at start-up when running on DEMO_KEY: in practice that is about 10 requests per IP per ~22 h.

**Prefer keyless direct hosts:** EPIC → `epic.gsfc.nasa.gov/api` and `/archive/...` (no quota). DONKI →
ccmc. TechTransfer → technology.nasa.gov. Trek → trek.nasa.gov. This leaves only NeoWs and InSight
depending on api.nasa.gov.

**Size and timeout guards (several services ignore bad filters and return everything):**
- EONET: unknown category or bad date → all 7,260 events, 5 MB. Validate `category` against `/categories`
  (cache it), validate dates, and always send `limit`.
- Techport: a wrong or missing parameter → 116 MB or 1.9 MB. Cap the response bytes (streaming read with a
  limit) and trim search results client-side.
- GIBS capabilities: 5.3 MB XML. Fetch with gzip, parse once, cache for hours, and index layers
  (Identifier, Title, time range, TileMatrixSet, format). Use `layer-metadata/v1.0/{id}.json` for details.
- NHATS (2.6 MB) and Sentry summary (0.6 MB) unfiltered: pass filters and truncate.
- NeoWs `/neo/{id}`: up to ~300 close approaches. Filter to Earth and a window by default.
- Images: `page * page_size <= 10000`. Default `page_size` around 25. Rewrite `http://` asset hrefs to https.

**Error mapping (non-standard):**
- JPL SBDB: HTTP 200 with `message` "not found" → not_found. HTTP 300 with `list` → an ambiguous error that
  carries the candidate list. JPL rejects unknown params with 400, so send only the documented ones.
- SSCWeb: HTTP 200 with `StatusCode: "ERROR"` → map `StatusSubCode`. Always send `Accept: application/json`
  and recursively untag `["java.class", value]` pairs.
- GIBS WMS: HTTP 200 + `text/xml` ServiceException → error. Verify the image Content-Type.
- Exoplanet TAP: HTTP 400 VOTable XML even for `format=json`. Extract the `QUERY_STATUS` INFO text.
  Use `maxrec` rather than `TOP` when ordering. Allow ~3 s per query.
- OSDR: `hits: 0` with 200 → not_found.
- EPIC: `200 []` for a bad or missing date → "no imagery for date". Use `/natural/available` to suggest dates.
- EONET: parse JSON regardless of the `application/rss+xml` Content-Type.

**Other quirks to encode:** TLE needs the `/api/tle/` trailing slash (else a 301 with an HTML body) and
`page-size <= 100`. NeoWs feed span ≤ 7 days (split longer ranges or reject them). EPIC enhanced lags natural by
about 2 days. Numbers arrive as strings in NeoWs and JPL. Convert them, and say what the units are.

## 19. Mars rover feeds and USGS Astrogeology STAC (probed 2026-11-28)

**Weather.** `GET https://mars.nasa.gov/rss/api/?feed=weather&category=msl&feedtype=json&ver=1.0` [seen]:
200, `application/json`, 1,730,689 B, CORS `Access-Control-Allow-Origin: *`. Top level `descriptions`
(EN/ES texts, including Centro de Astrobiologia's disclaimer that the file "is intended for outreach purposes
only") and `soles`: 4,745 records, newest first (first sol 4995, 2026-08-25; last 2012-08-07). Every value is a
string; missing values are `"--"` (28 sols have no `min_temp`). Fields: `sol`, `terrestrial_date`, `ls`, `season`
("Month 12"), `min_temp`, `max_temp`, `pressure`, `pressure_string`, `abs_humidity`, `wind_speed`,
`wind_direction` (all `"--"` in the sample), `atmo_opacity`, `sunrise`, `sunset`, `local_uv_irradiance_index`,
`min_gts_temp`, `max_gts_temp`. Pressure is in pascals per `pressure_desc_en`; temperatures carry no unit label
and are degC [inferred from the values, e.g. -71/-5, and NASA's weather pages]. `category=mars2020` [seen]: 1,368
B, key `sols`, seven records oldest first (sols 1127-1133, 2024-04-21 to 2024-04-27), numbers as numbers,
`"--"` for gaps; the feed has not updated since.

**Positions.** `GET https://mars.nasa.gov/mmgis-maps/MSL/Layers/json/MSL_waypoints_current.json` [seen]: 544 B,
one GeoJSON point (sol 5082, lon 137.3885, lat -4.8264, `elev_geoid` -3468.79, `dist_km` 38.35, `RMC` "127_0");
no CORS header. `M20/Layers/json/M20_waypoints_current.json` [seen]: 939 B, one point (sol 2022, lon 77.2332, lat
18.4356). `MSL/Layers/json/MSL_traverse.json` [seen]: 1,358,781 B, 1,318 MultiLineString features (26,586
vertices). `M20/Layers/json/m20_traverse.json` returned 403 [seen].

**Imagery.** `GET https://stac.astrogeology.usgs.gov/api/collections` [seen]: 18 collections, 5 for Mars.
`/collections/{id}/items?bbox=W,S,E,N&limit=N` returns items newest first with a `next` link on an
execute-api host (not followed). `mro_hirise_uncontrolled_observations` (CC0-1.0, doi:10.5066/P944DLP8): RED and
COLOR observations as COGs (asset `image`), 0.25-0.5 m GSD; the collection says they "are not photogrammetrically
controlled". 38 items cover Curiosity's position and 18 Perseverance's. `mro_ctx_controlled_usgs_dtms`
(CC0-1.0, doi:10.5066/P9JKVWR3): CTX DTMs controlled to MOLA with `orthoimage`, `dem`, `hillshade` COG assets;
item `gsd` is the DEM's (20 m) and `datetime` a product date (2023-04-18T12:00:00Z). `mro_hirise_socet_dtms`:
2 controlled HiRISE DTMs cover Curiosity's position, none Perseverance's. COGs are on
`astrogeo-ard.s3-us-west-2.amazonaws.com`, which answers range requests with `Access-Control-Allow-Origin: *`.
Their CRS is an IAU Mars equirectangular WKT with no EPSG code.

**GeoLibre** (geolibre 3.11.0 on PyPI; hosted viewer web.geolibre.app) [seen]: a project with
`basemapStyleUrl: "geolibre://basemap/mars-basemap-v0-2"` (or `mars-viking-mdim21`,
`mars-shaded-colour-mola-elevation`, `mars-hillshade`) and `preferences.map.ellipsoidId: "mars"` opens on a Mars
globe; minimal `geojson` layers (id, name, type, visible, opacity, metadata, source, geojson, style, popup) load
with defaults filled in; a `cog` layer pointing at a HiRISE COG draws in place. A COG DTM as
`preferences.map.terrainSource` is refused: "COG terrain requires a GeoTIFF with a supported EPSG projection".
geolibre-mcp's `create_project` / `set_basemap` accept only http(s) style URLs or Earth basemap names, so they
cannot select a Mars basemap.
