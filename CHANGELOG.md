# Changelog

All notable changes to nasa-mcp are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `mars` service (keyless): `nasa_mars_weather` (Curiosity REMS and Perseverance MEDA per-sol weather, newest
  first, with the feed's lag), `nasa_mars_rover_positions` (MMGIS current waypoints) and `nasa_mars_map`, which
  returns a GeoLibre project of Mars: a Mars basemap and ellipsoid, rover points with their latest weather in
  popups, Curiosity's traverse and optionally a HiRISE or CTX orthoimage (USGS Astrogeology STAC COGs) under each
  rover. 40 tools over 17 services.

## [0.1.0] - 2026-11-28

### Added

- Reproducible new-machine setup in the README and docs: a pinned release tag, `uv sync --frozen` with a
  uv-managed Python, getting and storing your own api.nasa.gov key, a client launcher that reads the key from a
  private file, and key troubleshooting.
- MCP 2026-07-28 server (stateless core, `mcp` 2.x low-level `Server`) with 37 tools over 16 NASA services:
  APOD, Asteroids NeoWs, DONKI, EPIC, InSight, TechTransfer, Solar System Treks, GIBS, EONET, the NASA Image and
  Video Library, JPL SSD/CNEOS, the NASA Exoplanet Archive, OSDR, SSCWeb, TechPort and the TLE API, plus
  `nasa_ping` and `nasa_list_services`; four static guides, a JSON service reference, two resource templates and
  three prompts (`nasa_asteroid_watch`, `nasa_exoplanet_profile`, `nasa_space_weather_briefing`).
- Direct upstream hosts where the api.nasa.gov gateway is broken or slow: DONKI via `ccmc.gsfc.nasa.gov/DONKI-API`,
  TechTransfer via `technology.nasa.gov/api`, APOD via the `science.nasa.gov` WordPress API, EPIC via
  `epic.gsfc.nasa.gov` and Trek via `trek.nasa.gov`. Only NeoWs and InSight use the api.nasa.gov key.
- api.nasa.gov key from the environment only (`NASA_MCP_NASA__API_KEY`), with DEMO_KEY fallback, an HTTP-mode
  opt-in, attachment to `api.nasa.gov` only, redaction everywhere and `X-RateLimit-*` surfaced in result `_meta`
  and `nasa_ping`; a 429 with a long `Retry-After` is reported at once as `rate_limited`.
- Per-service citation in every result (`source.citation`) and service caveats in `notes` (InSight frozen archive,
  TLE third-party host, APOD copyrights).
- Upstream guards: EONET category enum, Exoplanet TAP `maxrec` row caps and a SELECT-only ADQL tool, SSCWeb Jackson
  type-tag unwrapping, GIBS capabilities parsed with defusedxml and cached as a compact layer list, JPL SSD
  signature-version drift checks, APOD YYMMDD date conversion.
- In-memory TTL cache (default 1 h, static 1 day, archive 7 days; Scout uncached) with single-flight,
  stale-if-error and an optional disk layer; per-service politeness limits.
- stdio and stateless Streamable HTTP transports (`/mcp`, `/healthz`, `/readyz`).
- Hermetic tests on recorded fixtures (api.nasa.gov key values masked), MCP protocol tests (in-process, stdio
  subprocess, HTTP), `network`/`apikey`-marked live tests; OKF v0.2 documentation with `llms.txt` and
  `llms-full.txt`; Dockerfile (digest-pinned bases, non-root), docker-compose and CI workflows.

[Unreleased]: https://github.com/idss-mesa/nasa-mcp/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/idss-mesa/nasa-mcp/releases/tag/v0.1.0
