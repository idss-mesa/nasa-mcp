# CLAUDE.md

Guidance for Claude Code in this repository. Read `AGENTS.md` first; it holds the commands and
rules. This file adds what is specific to working with Claude.

## What this is

nasa-mcp: an MCP 2026-07-28 server (Python, `mcp` 2.x low-level `Server`) that gives AI agents
read-only access to 17 NASA open data services (40 tools). `src/nasa_mcp/server.py` is the only
module that imports the SDK server API; tools are registered with `registry.register_tool` and are
`async (args, ctx) -> OutputModel`. The service catalogue (`providers/catalog.py`) is the HTTP
allow-list and holds each service's citation and caveats.

## Facts to keep straight

- Only NeoWs (`nasa_neo_*`) and InSight (`nasa_insight_weather`) use the api.nasa.gov key. Every
  other service is called on its own keyless host.
- The api.nasa.gov gateway is broken or slow for several services (RESEARCH.md §18): DONKI returns
  404 (use `ccmc.gsfc.nasa.gov/DONKI-API`, no trailing slash), TechTransfer redirects to its docs
  (use `technology.nasa.gov/api`), the legacy APOD retires 2026-12-01 and already returns wrong
  content (use `science.nasa.gov/wp-json/wp/v2/apod-basic` with YYMMDD dates), Trek's `mars-wmts`
  takes 30 s (use `trek.nasa.gov`). EPIC uses `epic.gsfc.nasa.gov` to save quota.
- DEMO_KEY is documented at 30/hour and 50/day but was observed at **10/hour** followed by a
  block of about 22 hours. A 429 with `Retry-After` over 10 s is reported at once as
  `rate_limited`.
- Several upstreams ignore bad filters and return everything: EONET (unknown category -> 7,260
  events, 5 MB), TechPort (no `updatedSince` -> 1.9 MB; wrong search parameter -> 116 MB), DONKI
  and EPIC (bad dates). Validate inputs locally.
- Exoplanet: use TAP `maxrec`, never `TOP` (applied before `ORDER BY`).
- InSight is a frozen archive (sols 675-681, October 2020); TLE is a third-party host. Every
  result says so.

## Working rules

- Run tests and checks with `uv run` or `.venv/bin/...`; never install into the system Python.
- Do not make network requests in hermetic tests; use the fixture router. Keep live requests
  small, and remember each NeoWs/InSight live test spends api.nasa.gov quota (`-m apikey`).
- Never write an API key value anywhere (code, docs, fixtures, logs, commit messages); use
  placeholders such as `<your-api-key>`. The key comes only from `NASA_MCP_NASA__API_KEY`.
- Never put credentials, personal names, e-mail addresses or local paths into upstream requests
  or tracked files; the User-Agent is the generic
  `nasa-mcp/<version> (+https://github.com/idss-mesa/nasa-mcp)`.
- Report only what was run and seen; label inferences.
- Do not create GitHub repositories, push or open pull requests unless the owner asks.
