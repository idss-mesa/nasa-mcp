<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# nasa-mcp design

Status: design for v0.1.0, written 2026-11-27 together with the code; it records what was built and why.
The repository is to be published as `idss-mesa/nasa-mcp` (docs at <https://idss-mesa.github.io/nasa-mcp/>); it
was created and pushed on 2026-11-28 (O2).

It is based on:

- `RESEARCH.md` (**R**): about 200 live requests to the sixteen services on 2026-11-27, with the api.nasa.gov
  key rules (R §1), one section per service (R §2-§17) and the implications (R §18).
- the sibling design `weather-station-mcp/DESIGN.md` (**WD**) and the conventions of idss-mesa/neon-mcp (**NM**),
  wherever the question is the same, so the siblings share layout, config, error model, tests and docs.

Labels:

- **[seen]**: observed in R, in WD/NM, or while building.
- **[doc]**: read in official upstream documentation.
- **[inferred]**: a reading or assumption that has not been verified.
- **[decision]**: a design choice made here; each is listed in §19.
- **[not run]**: nobody has tested it yet.

---

## 0. Purpose, scope, non-goals

nasa-mcp is an MCP server that gives AI agents read-only access to the NASA open data services listed on
[api.nasa.gov](https://api.nasa.gov/): pictures, asteroids, space weather, Earth and planetary imagery, natural
events, exoplanets, space biology, spacecraft positions and NASA technology. Every result says where it came from,
in what units, and how to credit it.

The api.nasa.gov page lists sixteen APIs [doc, R preamble]. In late 2026 several of its gateway routes are broken,
slow or about to retire (R §18), so nasa-mcp calls each service on the host that actually works and uses the
api.nasa.gov key only where there is no alternative.

In scope (v0.1):

- 40 tools over 17 services (§4, §5), plus `nasa_ping` and `nasa_list_services`
- a service catalogue with hosts, key use, docs, citation and caveats (`nasa_list_services`, `nasa://reference/services`)
- image, video and map tools that return **URLs**, never bytes
- per-service citation text in every result (`source.citation`)
- resources and prompts (§10)

Non-goals (v0.1):

- Downloading or proxying images, tiles, videos or data files. The client fetches URLs itself.
- Write operations of any kind. Every upstream call is a GET.
- NASA Earthdata / CMR search and anything that needs an Earthdata login (O3).
- Orbit propagation (SGP4) or ephemeris computation: TLEs and SSCWeb positions are returned as published.
- Re-hosting or caching media beyond the in-memory response cache.
- MCP sampling, roots, logging/setLevel, SSE, sessions, tasks and elicitation (WD §2).

## 1. Names and package layout

| Item | Value |
|---|---|
| Distribution / CLI | `nasa-mcp` (bare `nasa-mcp` = stdio) |
| Python package | `nasa_mcp` |
| Tool names | `^nasa_[a-z_]+$`, pattern `nasa_<service>_<action>`, enforced at import by `register_tool` [decision D2] |
| URI scheme | `nasa://` |
| `_meta` keys | `io.nasa-mcp/surface`, `.../endpoints`, `.../providers`, `.../usesApiKey`, `.../upstream`, `.../kind` |
| Env vars | `NASA_MCP_<SECTION>__<FIELD>` (`__` descends one level; lists are comma-separated) |
| api.nasa.gov key | `NASA_MCP_NASA__API_KEY`, environment only (§8) |
| User-Agent | `nasa-mcp/{__version__} (+https://github.com/idss-mesa/nasa-mcp)`. No owner name, e-mail address or local path [decision D20]. |

Service tokens in tool names are short: `neo` (NeoWs), `ssc` (SSCWeb); the others equal the service id.

Layout (WD §1, with one service catalogue in place of per-provider packages):

```
pyproject.toml uv.lock LICENSE NOTICE .gitignore .env.example config.yaml.example CHANGELOG.md
README.md CLAUDE.md AGENTS.md DESIGN.md RESEARCH.md zensical.toml Dockerfile docker-compose.yml
.github/workflows/{ci,docs}.yml
scripts/{okf_validate,gen_llms_txt,postbuild_agent_surface}.py   (vendored from neon-mcp, ruff-excluded)
scripts/{gen_tools_reference,gen_config_reference,record_fixtures,make_synthetic_fixtures}.py
docs/**                                    OKF v0.2 bundle
src/nasa_mcp/
  __init__.py __main__.py config.py errors.py logging.py context.py registry.py
  server.py                                 the ONLY module that imports the MCP SDK server API
  instructions.py resources.py prompts.py resources_static/*.md
  models/common.py models/core.py           ToolResultBase, Page, Source, Resolved, BBox
  providers/
    base.py        Service descriptor, PROVIDER_IDS, API_GATEWAY_HOST, DEMO_KEY
    catalog.py     the 17 services: hosts (= HTTP allow-list), key hosts, docs, citation, caveats, ping
    deps.py        per-process dependencies handed to tools (client, caches, key mode, clock)
  upstream/
    client.py      one httpx.AsyncClient, host allow-list, manual redirects, key placement, retries
    ratelimit.py   token bucket per service
    cache.py       TTL+LRU, single-flight, stale-if-error, optional disk layer
    redact.py      URL and text redaction (api_key and token-like parameters)
  tools/__init__.py _common.py core.py apod.py neows.py donki.py epic.py insight.py techtransfer.py
        trek.py gibs.py eonet.py images.py ssd.py exoplanet.py osdr.py sscweb.py techport.py tle.py
  transport/{stdio,streamable_http,healthz}.py
tests/  (see §14)
```

Rule: `providers/catalog.py` and the tool modules are the only code that knows an upstream URL; each tool module's
docstring records its upstream quirks with a pointer into R.

## 2. MCP spec, SDK and features

As WD §2 [decision D1]:

- Spec 2026-07-28, stateless core; `protocolVersion` from `mcp.types.LATEST_PROTOCOL_VERSION`, never a literal.
- `mcp>=2.0,<3`, low-level `mcp.server.Server`; `uv.lock` pins the newest 2.x at build time.
- Python `>=3.11` (classifiers 3.11-3.13), hatchling (hash-locked in the `build` dependency group).
- Runtime dependencies: `httpx`, `pydantic>=2.7`, `pyyaml`, `structlog`, `anyio`, `starlette`, `uvicorn`,
  `jsonschema`, and `defusedxml` for the WMTS capabilities documents (§5, D22).
- Dev extras: pytest, pytest-asyncio, pytest-cov, hypothesis, jsonschema, ruff, mypy, types-PyYAML. Docs extra
  `zensical`.

| MCP feature | Use |
|---|---|
| Tools | 40 tools (§4), sorted by name; all available on both transports |
| Structured output | every tool declares a 2020-12 `outputSchema`; the result is the same compact JSON as `TextContent` and `structuredContent` |
| Annotations | all four hints plus `title` on every tool; all tools are read-only, non-destructive, idempotent and open-world |
| Resources | 4 static guides, 1 JSON reference, 2 templates (§10) |
| Prompts | 3 (§10) |
| Cache hints | `public`: `tools/list` 5 min, resources 1 h, `prompts/list` 24 h, `server/discover` 5 min |
| Pagination | offset/limit (or the upstream's page/size) inputs plus `page` in the result |
| Elicitation, progress, sampling, roots, logging, SSE, sessions, tasks | not used; CI greps `src/` and fails on any |

## 3. Data model the server encodes

### 3.1 Envelope

Every output model subclasses `ToolResultBase` [decision D4]:

```json
{"resolved": [{"field": "date", "input": "", "value": "2026-11-27"}],
 "notes": ["..."],
 "nextSteps": ["nasa_neo_lookup(asteroid_id=...)"],
 "source": {"endpoints": ["https://api.nasa.gov/neo/rest/v1/feed?start_date=...&api_key=***"],
            "via": "neows", "cached": false, "derived": ["..."],
            "citation": "NASA Asteroids NeoWs, data from the JPL Center for Near-Earth Object Studies ..."},
 "...": "tool-specific fields",
 "page": {"total": 13, "returned": 13, "offset": 0, "limit": 50, "truncated": false,
          "nextOffset": null, "truncatedReason": null}}
```

- `resolved` records every default the server filled in (a date window, a collection, a coordinate system).
- `notes` carry service caveats from the catalogue (`result_notes`): InSight's frozen archive, TLE's third-party
  host, APOD copyrights. They are never dropped by the budget.
- `source.endpoints` are **redacted** URLs (§8). `source.citation` is filled from the service catalogue.
- Outputs are camelCase; inputs are snake_case with `extra="forbid"`.

### 3.2 Dates, times and units

- Inputs take dates as `YYYY-MM-DD` (UTC) and convert to each upstream's format: YYMMDD for APOD (R §2.1),
  `yyyy-MM-dd` for DONKI, basic ISO 8601 (`20261127T000000Z`) for SSCWeb (R §15).
- Services that ignore bad dates (DONKI, EPIC, EONET: R §4, §5, §10) are guarded by validating every date before
  the request.
- Numbers that arrive as strings (NeoWs, JPL SSD: R §3, §12) are converted to numbers. Each numeric field name or
  description states its unit (`missDistanceKm`, `relativeVelocityKmS`, `distAu`, `vRelKmS`, `windSpeedMS`,
  `pressurePa`).
- JPL close-approach times are TDB as published (R §12); fields say so.

### 3.3 URLs, not bytes

Image, video, tile and data-file tools return URLs [decision D22]: APOD `imageUrl`/`videoUrl`, EPIC archive URLs,
Image Library renditions, GIBS WMS and Worldview URLs, Trek tile templates, OSDR download URLs. `http://` hrefs from
upstream (Image Library assets, NeoWs links: R §3, §11) are rewritten to `https://`.

## 4. Tools

### 4.0 Common rules (as WD §4.0)

- Registration `@register_tool(name, title, description, input_model, output_model, surface, endpoints, ...)`;
  descriptions at most 600 characters, ending `Next: ...` [decision D3].
- Inputs: pydantic, `extra="forbid"`, every field described; unknown fields -> `invalid_argument` listing valid
  names. Categories, event types, collections, bodies and projections are enums, because several upstreams ignore
  unknown values and return everything (R §10, §16).
- Every data tool sets `source.citation` from the catalogue [decision D4].
- Result `_meta`: `io.nasa-mcp/upstream = {requests, cacheHits, apiNasaGovRateLimit?}` (the last only when an
  api.nasa.gov response was seen; D16).
- Size: 50 000 B result budget with `fit_to_budget` trimming the declared list from the tail
  (`page.truncatedReason="budget"`, a `nextSteps` line); 200 000 B hard cap (`result_too_large`) [decision D5].
- Errors (WD, daymet-mcp's 14 codes): `invalid_argument`, `not_found`, `auth_required`, `upstream_forbidden`,
  `rate_limited`, `upstream_error`, `upstream_unavailable`, `feature_unavailable`, `not_available_in_http_mode`,
  `query_too_large`, `result_too_large`, `download_limit_exceeded`, `unknown_tool`, `internal_error`. They are tool
  results (`isError: true`) whose text is `{error: {code, message, details, hint?}}`, with no `structuredContent`.
- Per-tool wall clock: `limits.tool_timeout_s` (90 s) -> `upstream_unavailable` (`reason: timeout`).

### 4.1 Core: `nasa_ping`, `nasa_list_services`

- `nasa_ping`: version, `protocolVersion`, transport, `apiKey {mode: personal|demo|none, envVar, rateLimit}` (never
  the value), and with `check_upstream=true` one tiny request per enabled service (the catalogue's `ping_url`) with
  latency. That spends two key requests (NeoWs, InSight).
- `nasa_list_services`: the catalogue (§5) with tool names. No network call.

### 4.2 Tool catalogue

| Service | Tools |
|---|---|
| apod | `nasa_apod_get` |
| neows | `nasa_neo_feed`, `nasa_neo_lookup`, `nasa_neo_browse` |
| donki | `nasa_donki_events`, `nasa_donki_notifications` |
| epic | `nasa_epic_images`, `nasa_epic_available_dates` |
| insight | `nasa_insight_weather` |
| techtransfer | `nasa_techtransfer_search` |
| trek | `nasa_trek_list_layers`, `nasa_trek_tile_url` |
| gibs | `nasa_gibs_list_layers`, `nasa_gibs_snapshot_url` |
| eonet | `nasa_eonet_events`, `nasa_eonet_categories` |
| images | `nasa_images_search`, `nasa_images_asset` |
| ssd | `nasa_ssd_close_approaches`, `nasa_ssd_fireballs`, `nasa_ssd_sentry`, `nasa_ssd_scout`, `nasa_ssd_nhats`, `nasa_ssd_sbdb_lookup` |
| exoplanet | `nasa_exoplanet_search`, `nasa_exoplanet_query` |
| osdr | `nasa_osdr_search`, `nasa_osdr_study`, `nasa_osdr_files` |
| sscweb | `nasa_ssc_observatories`, `nasa_ssc_locations` |
| techport | `nasa_techport_projects`, `nasa_techport_project` |
| tle | `nasa_tle_search`, `nasa_tle_get` |
| core | `nasa_ping`, `nasa_list_services` |

Inputs, bounds and result fields are generated into `docs/tools/reference.md` from the registry.

### 4.3 Per-service rules

- **APOD** (R §2): `science.nasa.gov/wp-json/wp/v2/apod-basic` [decision D9]. One day uses `/apod-basic/{YYMMDD}`
  (404 -> `not_found` "no APOD for this date"); a range uses `date_from`/`date_to` in YYMMDD with `page` and
  `per_page=25`, newest first. `imageUrl` comes from `hdurl` (the upstream `url` is the article page); a video's MP4
  is read from `basic_html`, which is then dropped (about 90 % of the payload). HTML is stripped from
  `explanation`, `credit` and `copyright`. Earliest date 1995-06-16; the archive has gaps.
- **NeoWs** (R §3): feed windows at most 7 days (refused locally above that); numbers converted from strings;
  `nasa_neo_lookup` filters the full approach history (up to ~300 rows) to a window (default +/- 10 years) and
  `max_approaches`; echoed `links` (which contain the key) are never returned.
- **DONKI** (R §4): `ccmc.gsfc.nasa.gov/DONKI-API/get/{type}`, no trailing slash [decision D7]. Dates are always
  sent (CME requires them) and validated locally. An empty body and `[]` both mean "no events". Notification
  `linkedEvents` arrives as a Python-repr string and is parsed. Each type's id and time fields map onto one event shape.
- **EPIC** (R §5): `epic.gsfc.nasa.gov`, keyless [decision D10]. `200 []` for a bad or missing day -> a note and
  the nearest available dates. Archive URLs are built from the image name and its date.
- **InSight** (R §6): the frozen feed (sols 675-681, October 2020); every result carries `frozen: true` and the
  catalogue note [decision D23].
- **TechTransfer** (R §7): `technology.nasa.gov/api/query/{category}/{term}` [decision D8]. All matches come back
  at once as 13-element positional rows; they are mapped to named fields per category, HTML highlight spans are
  stripped and pages are cut locally.
- **Trek** (R §8): `trek.nasa.gov` Solr layer search, `getLayerServices`, then the layer's WMTS capabilities for the
  tile template [decision D11]. Never tiles.
- **GIBS** (R §9): the 5.3 MB capabilities document per projection is parsed once with defusedxml and cached for a
  day as a compact layer list; WMS GetMap and Worldview URLs are built offline. WMS 1.3.0 with EPSG:4326 uses
  lat,lon axis order [inferred, R §9] [decision D22].
- **EONET** (R §10): categories are a fixed enum of the 13 ids, `limit` is always sent, the body is parsed as JSON
  whatever the Content-Type says [decision D19].
- **Image Library** (R §11): `page * page_size <= 10 000` is enforced locally; asset hrefs rewritten to https.
- **JPL SSD** (R §12): only documented parameters are sent (JPL rejects unknown ones with 400); columnar
  `fields`/`data` are zipped into objects; `signature.version` majors are checked (drift -> `upstream_error`);
  SBDB "not found" with HTTP 200 -> `not_found`; HTTP 300 -> `invalid_argument` with the candidate list; Sentry
  "removed" -> `removedOn`. Scout is never cached (D24).
- **Exoplanet Archive** (R §13): TAP `/TAP/sync`, `format=json`; row caps with TAP `maxrec`, never `TOP`, because
  `TOP` is applied before `ORDER BY`. The raw ADQL tool takes one `SELECT`, lowers a larger `TOP n` to the cap
  (`limits.adql_max_rows`, 500) and maps the 400 VOTable `QUERY_STATUS` text to `invalid_argument` [decision D18].
- **OSDR** (R §14): `type=cgene` by default; 1-based file pages; `hits: 0` with 200 -> `not_found`; relative
  `remote_url` made absolute.
- **SSCWeb** (R §15): `Accept: application/json` always; Jackson `["java.class", value]` tags are removed
  recursively before parsing; `Result.StatusCode "ERROR"` with HTTP 200 -> `invalid_argument` with the
  `StatusSubCode` in `details.status`; at most
  5 observatories and 2 days per call, thinned to `max_points` [decision D21].
- **TechPort** (R §16): `updatedSince` is always sent (omitting it returns every project id, 1.9 MB); the free-text
  search endpoint (1.1 MB per query, 116 MB with a wrong parameter) is not exposed in v0.1.
- **TLE** (R §17): the `/api/tle/` trailing slash, `page-size <= 100`; every result carries the third-party note
  [decision D23].

### 4.4 Tools considered and deferred

- APOD `count` (random pictures): emulation by random page is possible (R §18) but not built in v0.1.
- TechPort free-text search and SSCWeb conjunctions/graphs: large or POST-only (R §15, §16).
- api.nasa.gov `vesta-wmts`/`mars-wmts` layer names: Trek's own catalogue replaces them (R §8).

## 5. Services

Each service is one `Service` record in `providers/catalog.py`: `id`, `name`, `summary`, `operator`, `hosts` (the
HTTP allow-list), `key_hosts` (hosts that receive the api.nasa.gov key), `docs_url`, `citation`, `rps`,
`concurrency`, `ping_url`, `result_notes`.

| Id | Host(s) | api.nasa.gov key | Why this host | R |
|---|---|---|---|---|
| `apod` | `science.nasa.gov` | no | legacy api.nasa.gov APOD retires 2026-12-01 and already returns wrong content | §2 |
| `neows` | `api.nasa.gov` | **yes** | no other public host | §3 |
| `donki` | `ccmc.gsfc.nasa.gov` | no | gateway `/DONKI` returns 404 for every type | §4 |
| `epic` | `epic.gsfc.nasa.gov` | no | keyless; saves quota | §5 |
| `insight` | `api.nasa.gov` | **yes** | no other public host | §6 |
| `techtransfer` | `technology.nasa.gov` | no | gateway redirects to the docs page and drops the query | §7 |
| `trek` | `trek.nasa.gov` | no | gateway `mars-wmts` takes 30 s to redirect to S3; tiles time out | §8 |
| `gibs` | `gibs.earthdata.nasa.gov` | no | not on the gateway | §9 |
| `eonet` | `eonet.gsfc.nasa.gov` | no | not on the gateway | §10 |
| `images` | `images-api.nasa.gov`, `images-assets.nasa.gov` | no | not on the gateway | §11 |
| `ssd` | `ssd-api.jpl.nasa.gov` | no | not on the gateway | §12 |
| `exoplanet` | `exoplanetarchive.ipac.caltech.edu` | no | not on the gateway | §13 |
| `osdr` | `osdr.nasa.gov` | no | not on the gateway | §14 |
| `sscweb` | `sscweb.gsfc.nasa.gov` | no | not on the gateway | §15 |
| `techport` | `techport.nasa.gov` | no | reads need no auth; the gateway proxy was not run | §16 |
| `tle` | `tle.ivanstanojevic.me` | no | third-party host listed on api.nasa.gov | §17 |

Only NeoWs and InSight depend on api.nasa.gov [decision D6]. `services.disabled` hides a service's tools.

## 6. Limits

| Limit | Value | Why |
|---|---|---|
| Result budget / hard cap | 50 000 B / 200 000 B, fixed | reference convention (WD §6) |
| Per-tool wall clock | 90 s (`limits.tool_timeout_s`, <= 600) | Exoplanet TAP ~2.3 s per query, GIBS capabilities 8.3 s [seen] |
| ADQL rows | 500 (`limits.adql_max_rows`, <= 5000) | bounded TAP results |
| NeoWs feed window | 7 days | upstream 400 above that [seen] |
| DONKI notifications window | 30 days | |
| SSCWeb | 5 observatories, 2 days, `max_points` <= 2000 | 1-minute samples [seen] |
| Image Library | `page <= 100`, `page_size <= 100` | upstream 10 000-result window [seen] |
| TLE `page_size` | 100 | upstream 400 above [seen] |
| HTTP request body (hosted) | 1 MiB | reference convention |

**Politeness [decision D27].** Only api.nasa.gov publishes limits (R §1). Local policy, one token bucket per
service: 2 req/s and 2 in flight by default; JPL SSD, the Exoplanet Archive and SSCWeb 1 req/s and 1 in flight.
Operators override per service with `rate.overrides.<id>`.

Retry: a 429 with `Retry-After` <= 10 s is retried after that wait; a longer one is reported at once as
`rate_limited` with `details.retryAfterS` [decision D17], because the DEMO_KEY block is about 22 h (R §1). 5xx and
transport errors back off `0.5*2^n` + jitter, at most 3 attempts.

## 7. Upstream client

- One `httpx.AsyncClient`, `follow_redirects=False`; redirects followed one hop at a time (at most 5), only to hosts
  in the calling service's allow-list, HTTPS only. A hop elsewhere is refused (`upstream_error`, `reason: host`).
- GET only [decision D26].
- Timeouts: connect 10 s, read 60 s. Test seams for transport, clock and sleep.
- httpx and httpcore loggers forced to WARNING (they print full URLs) (NM).

## 8. Credentials

One env-only key: `NASA_MCP_NASA__API_KEY` (pydantic `SecretStr`) [decision D12].

- **Not accepted from** CLI flags, MCP arguments or HTTP headers. An `api_key` or `token` key in the YAML `nasa`
  section is a value-free `ConfigError` (exit 2).
- **Fallback:** with no key, `DEMO_KEY` is sent (`nasa.demo_key_fallback`, default true) [decision D13]. Documented
  as 30 requests/hour and 50/day per IP; observed on 2026-11-27 as `X-RateLimit-Limit: 10` and, after ten requests,
  HTTP 429 with `Retry-After: 79518` (about 22 h) (R §1). `nasa_ping` and the `nasa://guide/api-key` resource say
  this. With the fallback off, NeoWs and InSight calls go out keyless and api.nasa.gov answers 403
  `API_KEY_MISSING` -> `auth_required` naming the env var.
- **Hosted HTTP:** the operator's key is used over HTTP only when `nasa.allow_key_in_http_mode` is true; otherwise
  HTTP callers get DEMO_KEY [decision D14]. Enabling it lends the operator's quota to every anonymous caller.
- **Placement:** the key is attached as the `api_key` query parameter only to `api.nasa.gov` (the services'
  `key_hosts`) and is removed from any redirect hop to another host [decision D15].
- **Redaction** (`upstream/redact.py`): parameters named like `token|api_key|apikey|access_token|apitoken` are
  masked (`***`) before a URL reaches logs, `source.endpoints`, error `details`, cache keys or fixture names; the
  same pattern is applied to free text (NeoWs echoes `api_key=` inside `links`, R §1). The key value is registered
  with the structlog redactor.
- **Identity:** cache keys and rate buckets use `"tok:" + sha256(value)[:12]`, never the value (NM `auth.py`).
- **`--print-config`** shows `"***"` or `null`.
- **Rate-limit visibility:** `X-RateLimit-Limit`/`-Remaining` from api.nasa.gov are copied into result `_meta`
  `io.nasa-mcp/upstream.apiNasaGovRateLimit` and reported by `nasa_ping` [decision D16].

## 9. Caching

TTL+LRU in memory (`cache.max_entries`, 2048), single-flight per key, stale-if-error 24 h, optional gzip-JSON disk
layer (`cache.disk_dir`) [decision D24]. The cache never changes values.

| Class | TTL | Used for |
|---|---|---|
| `default` | 1 h | current data: feeds, latest images, searches, current-window DONKI |
| `static` | 1 day | catalogues, capabilities, object lookups (EONET categories, GIBS layers, SSCWeb observatories, SBDB, NHATS, Trek, TechPort projects, InSight) |
| `archive` | 7 days | past-dated, immutable records: an old APOD, a past EPIC day, a past DONKI window, Image Library assets |
| none | - | Scout (`nasa_ssd_scout`): candidates change hourly |

Results report `source.cached` and `_meta .../upstream.cacheHits`.

## 10. Resources, prompts, instructions

| URI | Kind | Content |
|---|---|---|
| `nasa://guide/overview` | static md | services, tools, key use, conventions |
| `nasa://guide/api-key` | static md | setting `NASA_MCP_NASA__API_KEY`, DEMO_KEY limits, HTTP-mode rule, redaction |
| `nasa://guide/rate-limits` | static md | api.nasa.gov quotas, local politeness, retries, cache classes |
| `nasa://guide/citing` | static md | NASA media guidelines and per-service exceptions |
| `nasa://reference/services` | static json | the catalogue (§5) |
| `nasa://apod/{date}` | template | -> `nasa_apod_get` |
| `nasa://neo/{asteroid_id}` | template | -> `nasa_neo_lookup` |

Unknown URI -> `-32602` with `data={"code":"not_found","didYouMean":[...]}`.

Prompts (prefixed, one user message, arguments validated):

- `nasa_asteroid_watch(start_date)`: NeoWs feed for a week, hazard flags, Sentry status, CAD cross-check.
- `nasa_exoplanet_profile(planet)`: parameters with units, Image Library search, comparison with Solar System
  planets, archive credit.
- `nasa_space_weather_briefing(days?)`: DONKI notifications plus FLR/CME/GST events, plain-language summary.

`SERVER_INSTRUCTIONS` (<= 1 200 chars) names the services and the tool pattern, says dates are UTC `YYYY-MM-DD`,
that image and tile tools return URLs, that only `neo` and `insight` spend the key quota, and to credit
`source.citation`.

## 11. Transports

As WD §11 [decision D1]:

- **stdio** default; logs to stderr; a test asserts stdout carries only protocol framing.
- **Stateless Streamable HTTP** at `/mcp`: body cap 1 MiB; `/healthz` `{"status":"ok","version",
  "protocolVersion","transport":"http"}`; `/readyz` (nothing is prewarmed, so it is ready at once);
  `GET`/`DELETE /mcp` -> 405; DNS-rebinding protection via `public_base_url`, `allowed_hosts`, `allowed_origins`.
- **No OAuth/OIDC**; anonymous read-only access. The key stays DEMO_KEY over HTTP unless the operator opts in (§8).
  Access control, when needed, is a reverse proxy (`docs/deploy/security.md`).
- **Docker:** two-stage `python:3.13-slim` and pinned `uv`, both by digest; uid 10001; HTTP on `0.0.0.0:8080` by env;
  `HEALTHCHECK /healthz`; compose publishes `127.0.0.1:8080:8080` only, with a read-only root file system.

## 12. Configuration

Precedence **CLI flag > env > YAML (`--config`) > defaults**; `.env` is not loaded automatically; `--check` (offline
config and schema self-test), `--check --live` (one live request), `--print-config` (redacted), `--version`. Config
errors are value-free, exit 2. The settings table in `docs/getting-started/configuration.md` is generated.

| Section | Fields (defaults) |
|---|---|
| `server` | `transport` (stdio), `host` (127.0.0.1), `port` (8080), `public_base_url`, `allowed_hosts`, `allowed_origins`, `dns_rebinding_protection` (true), `json_response` (true), `log_level` (INFO), `instructions_extra` |
| `nasa` | `api_key` (**env only**), `demo_key_fallback` (true), `allow_key_in_http_mode` (false) |
| `services` | `disabled` ([]) |
| `cache` | `max_entries` (2048), `ttl_s.default` (3600), `ttl_s.static` (86400), `ttl_s.archive` (604800), `stale_if_error_s` (86400), `disk_dir` (null) |
| `rate` | `default` {rps 2.0, concurrency 2}, `overrides` per service |
| `limits` | `max_result_bytes` (50000, fixed), `hard_max_result_bytes` (200000, fixed), `tool_timeout_s` (90), `adql_max_rows` (500) |

## 13. Logging

structlog: console renderer on stderr (stdio), JSON with `request_id` (HTTP). Events: `upstream.http {service,
host, path, status, ms, attempt}` with redacted query strings; `tool.call {tool, ms, ok, code, result_bytes,
upstream_requests, cache_hits, request_id}`. `redact_secrets` masks credential-like keys and the registered key
value; httpx/httpcore at WARNING.

## 14. Testing

Hermetic by default: `addopts = "-ra -m 'not network'"`. Markers: `network` (all live tests) and `apikey` (spends
api.nasa.gov quota; uses `NASA_MCP_NASA__API_KEY` or DEMO_KEY; combine with `network`) [decision D25].

1. **Recorded fixtures (offline).**
   - `tests/fixture_router.py`: an `httpx.MockTransport` that replays fixtures, records calls and **fails on any
     unrouted request**.
   - `tests/fixtures/<host>/<path>_<status>_<hash>.json` with `manifest.json` (`key, status, contentType,
     transform, origin, recordedOn`). `scripts/record_fixtures.py record` runs `tests.helpers.RECORDED_CALLS`
     through the real server with a recording transport, halves the largest JSON list until a file fits 48 KB,
     reduces the GIBS capabilities to a few layers, and keeps `origin: "synthetic"` entries. `check` (CI): each
     file <= 64 KB, total <= 2 MB, allow-listed hosts, GET only, no credential headers, no `api_key`-like
     parameters, no registered secret in any file.
   - 55 recorded fixtures (2026-11-27/28) across 16 hosts, including NeoWs and InSight recorded with a personal
     key. NeoWs echoes the key in `links.*` URLs, so the recorder masks `api_key=` values and registered secrets
     before writing and refuses any file that still contains the key. Without a personal key, keyed calls are
     skipped; `scripts/make_synthetic_fixtures.py` can rebuild synthetic stand-ins from saved samples.
2. **Tool tests** (`tests/tools/`): every tool through the fixture router, including the quirk paths (DONKI empty
   body, EPIC `[]`, SBDB 200-not-found and 300-ambiguous, SSCWeb typed JSON and 200 errors, TAP 400 VOTable,
   EONET Content-Type).
3. **MCP client contract tests** (in-memory SDK pair, ASGI harness, real stdio subprocess):
   `tests/test_spec_conformance_2026_07_28.py` (sorted, size-bounded `tools/list`; 2020-12 schemas;
   `structuredContent` validates against `outputSchema`; text equals structured; annotations and `_meta`; cache
   hints; `server/discover`; statelessness; host allow-list; unknown arguments -> `invalid_argument`).
4. **Client and cache tests**: key placement only on api.nasa.gov, never on cross-host redirects; redaction;
   429 short and long `Retry-After`; stale-if-error; single-flight.
5. **Config tests**: YAML `api_key` refused value-free; env precedence; `--print-config` redaction.
6. **Live tests (`network`, `apikey`)**: one per tool, small volume; NeoWs and InSight tests also carry `apikey`.
   Never on pull requests.
7. `test_integration_meta.py`: every tool has a unit test and a live test. `test_docs_generation.py`: generated
   docs in sync, OKF valid, `llms.txt` lists every page. `test_no_local_paths.py`. Coverage `fail_under = 85`,
   `mypy --strict`, ruff `E,F,I,UP,B,SIM,S,RUF`, line length 100.

## 15. Docs, CI, release

As WD §15: OKF v0.2 bundle under `docs/`, Zensical `--strict`, neon frontmatter rules (never `verified:`;
`stale_after` on service pages, whose facts change), `docs/log.md`, generated `tools/reference.md` and config table,
committed `docs/llms.txt` and `docs/llms-full.txt` with a drift check. Sections: getting-started (install,
quickstart, clients, configuration, api-key), tools (reference, conventions, resources-and-prompts), services (one
page per service, in `docs/providers/`), mcp, deploy, develop, about (ai-agents, citing, license). CI files
`ci.yml` and `docs.yml` are written, **not pushed**.

## 16. Licence and data terms

- **Code:** MIT, `license-files = ["LICENSE", "NOTICE"]`, SPDX lines on every source file
  (`SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam`, `SPDX-License-Identifier: MIT`), as the siblings; the holder is
  an open owner decision (O1). `NOTICE` credits the neon-mcp-derived modules and vendored scripts. **Docs:** CC BY 4.0.
- **Data returned by the server are not covered by the MIT licence.** Stated in `docs/about/license.md`, `NOTICE`
  and the README:
  - NASA material is generally not copyrighted in the US; credit NASA and do not imply endorsement (NASA media
    guidelines).
  - **APOD** images are often copyrighted by their authors (`credit`/`copyright` fields).
  - **Image and Video Library** items can contain third-party material.
  - **Exoplanet Archive** asks for its acknowledgement and the table DOI; **GIBS** asks for its acknowledgement;
    **OSDR** studies are cited by accession and DOI.
  - **TLE API** is a third-party service (Ivan Stanojević), mirroring CelesTrak; not NASA data.
  - Committed fixtures are small extracts with source URL and fetch date in the manifest.

## 17. How agents use it

1. Start with `nasa_list_services` (or the `nasa://guide/overview` resource), then call a service's tools.
2. Follow `nextSteps`; read `notes` (they carry the frozen-archive and third-party caveats).
3. Show URLs to the user rather than fetching images; credit with `source.citation`.
4. On `rate_limited` from NeoWs or InSight with DEMO_KEY, tell the user that the operator can set
   `NASA_MCP_NASA__API_KEY`; the other 15 services are unaffected.

## 18. Implementation order (as built)

1. Scaffold from weather-station-mcp (pyproject, config, errors, logging, registry, server adapter, `nasa_ping`,
   conformance tests).
2. Service catalogue, upstream client with key placement and redaction, caches.
3. Keyless services in R order with recorded fixtures; NeoWs and InSight first with synthetic, then recorded fixtures.
4. Resources, prompts, instructions.
5. Docs bundle, `llms.txt`, CI files, Dockerfile.

## 19. Decision register

| Id | Decision | Basis |
|---|---|---|
| D1 | Architecture adapted from weather-station-mcp / idss-mesa/neon-mcp (MIT): low-level `mcp` SDK 2.x `Server`, MCP 2026-07-28 stateless core, stdio plus stateless Streamable HTTP at `/mcp` | WD D2; NM |
| D2 | Tool names `nasa_<service>_<action>` (`^nasa_[a-z_]+$`), URI scheme `nasa://` | WD D1 pattern |
| D3 | Descriptions at most 600 characters, ending with `Next:` | WD §4.0 |
| D4 | Result envelope `resolved`/`notes`/`nextSteps`/`source`; `source.citation` filled per service from the catalogue | WD §4.0; NASA media guidelines; R §13 (archive acknowledgement) |
| D5 | Result budget 50 KB with list trimming; 200 KB hard cap | WD §6 |
| D6 | Only NeoWs and InSight use the api.nasa.gov key; every other service on its own keyless host | R §1 (DEMO_KEY 10/h), R §18 |
| D7 | DONKI via `ccmc.gsfc.nasa.gov/DONKI-API`, no trailing slash; the gateway returns 404 | R §4 |
| D8 | TechTransfer via `technology.nasa.gov/api`; the gateway redirects to its docs | R §7 |
| D9 | APOD via `science.nasa.gov/wp-json/wp/v2/apod-basic` (`page`/`per_page`, YYMMDD `date_from`/`date_to`); the legacy endpoint retires 2026-12-01 and already returns wrong content | R §2 |
| D10 (D-EPIC) | EPIC via `epic.gsfc.nasa.gov`: keyless, saves quota | R §5 |
| D11 | Trek via `trek.nasa.gov`; the api.nasa.gov `mars-wmts` route takes 30 s to redirect to S3 and tiles time out | R §8 |
| D12 | The key is a `SecretStr` from the environment only (`NASA_MCP_NASA__API_KEY`); YAML `api_key`/`token` is rejected | WD D4; daymet §8 |
| D13 | DEMO_KEY fallback; documented 30/hour and 50/day, observed 10/hour then a ~22 h block; said in `nasa_ping` and the guide | R §1 |
| D14 | Over HTTP the operator's key is used only with `nasa.allow_key_in_http_mode` | WD §8 (Synoptic rule) |
| D15 | Key attached only to `api.nasa.gov`, never across redirects to other hosts; `api_key` redacted in URLs, logs, errors and fixtures | R §1 (key echoed in NeoWs `links`), R §3 |
| D16 | `X-RateLimit-*` headers surfaced in result `_meta` `io.nasa-mcp/upstream.apiNasaGovRateLimit` and in `nasa_ping` | R §1 |
| D17 | 429 with `Retry-After` > 10 s reported at once as `rate_limited` instead of waited out | R §1 (`Retry-After: 79518`) |
| D18 | Exoplanet rows capped with TAP `maxrec`, not `TOP` (applied before `ORDER BY`); raw ADQL tool is SELECT-only with a row cap | R §13 |
| D19 | EONET categories are an enum; `limit` always sent | R §10 (unknown category -> all 7,260 events, 5 MB) |
| D20 (D-UA) | Generic User-Agent `nasa-mcp/<ver> (+https://github.com/idss-mesa/nasa-mcp)` | safety rules; WD D20 |
| D21 | SSCWeb: Jackson type tags unwrapped recursively; `Accept: application/json`; HTTP-200 `StatusCode: ERROR` -> `invalid_argument` with `StatusSubCode` | R §15 |
| D22 | GIBS capabilities (5.3 MB) parsed with defusedxml, cached a day as a compact layer list; GIBS and Trek tools (and every media tool) return URLs, never bytes | R §8, §9 |
| D23 | InSight is a frozen archive (sols 675-681, Oct 2020) and every result says so; TLE is a third-party host and every result says so | R §6, §17 |
| D24 | Caches: default 1 h, static 1 day, archive 7 days, stale-if-error 1 day; Scout not cached | R §12 (Scout changes hourly) |
| D25 | Recorded fixtures under `tests/fixtures` (NeoWs/InSight recorded with a personal key, `api_key` values masked); `record_fixtures.py check` enforces no secrets; live markers `network` and `apikey` | R §1; WD D19 |
| D26 | GET only; per-service host allow-list; manual redirects | WD §7 |
| D27 | Local politeness 2 req/s c2; JPL SSD, Exoplanet Archive, SSCWeb 1 req/s c1 | R §12, §13, §15 (no published limits; TAP ~2.3 s per query) |
| D28 | `mars` service: rover weather (REMS, MEDA), MMGIS positions and USGS STAC HiRISE/CTX lookup; `nasa_mars_map` **returns** a GeoLibre project document (Mars basemap, Mars ellipsoid, popups) and writes no file, so the server stays read-only and needs no geolibre dependency; clients save it or pass it to geolibre-mcp `export_html`. The USGS STAC host is in the `mars` allow-list; COGs are returned as URLs, never read | R §19 |

## 20. Open questions and things not run

- **O1** MIT copyright holder (shared with the siblings). Owner decision.
- **O2** Resolved 2026-11-28: public repository `idss-mesa/nasa-mcp`; GitHub Pages at
  `https://idss-mesa.github.io/nasa-mcp/` (Pages must be enabled in the repo settings).
- **O3** Whether to add NASA CMR / Earthdata search (granule and collection discovery) in a later version, and how
  to handle Earthdata login if a tool ever needs it.
- **O4** Resolved 2026-11-28: NeoWs and InSight fixtures recorded with a personal key (key values masked).
- **O5** InSight after the legacy-API retirements: keep the frozen archive or drop the tool if api.nasa.gov removes
  the route.
- **O6** TechTransfer paging semantics (`page=1` changed the result set, R §7) and the meaning of patent row
  indices 6-8 and 11 [inferred from three samples].
- [not run] The api.nasa.gov EPIC JSON route and the TechPort proxy (quota ran out, R §5, §16); NeoWs bad-id
  response (R §3).
- [inferred] GIBS WMS 1.3.0 EPSG:4326 BBOX axis order lat,lon (image checked by size only, R §9); EONET bbox order
  (R §10); EPIC position units in km (R §5).
