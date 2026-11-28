# Agent guide — nasa-mcp

This repository holds **nasa-mcp**, a [Model Context Protocol](https://modelcontextprotocol.io/)
server (MCP 2026-07-28, stateless core) for the NASA open data services listed on api.nasa.gov,
and its documentation. The server is Python 3.11+ on the `mcp` 2.x SDK: package `nasa_mcp` under
`src/`, console script `nasa-mcp`, tests under `tests/`. `docs/` is an **Open Knowledge Format
(OKF) v0.2 bundle** built with [Zensical](https://zensical.org): every content page carries YAML
frontmatter with `type`, `title`, `description`, `tags`, provenance (`generated`, `sources`) and
lifecycle (`status`, `stale_after`). Section `index.md` files are OKF directory listings (no
frontmatter); `docs/log.md` is the dated change log. Conventions follow idss-mesa/neon-mcp and
the sibling weather-station-mcp (DESIGN.md D1).

## Reading the corpus

- `docs/llms.txt` — linked outline of every page; `docs/llms-full.txt` — the whole corpus.
- `DESIGN.md` — the design and decision register (D1-D27, open items O1-O6); `RESEARCH.md` —
  what each upstream service actually did when probed on 2026-11-27 (§18: implications).
- Pages without a `verified:` key are unverified; `status: draft` pages need review.
- For NASA *data*, do not read the docs: run the server and call its tools.

## Commands

```bash
uv sync --extra dev                           # runtime + dev extras from uv.lock
uv run pytest                                 # hermetic tests (recorded fixtures; no network)
uv run pytest -m network tests/live -s        # live tests (keyless services)
uv run pytest -m "network and apikey" tests/live   # NeoWs/InSight live tests (spend key quota)
uv run ruff check src tests scripts && uv run ruff format --check src tests scripts
uv run mypy --strict src
uv run python scripts/record_fixtures.py check
uv run nasa-mcp --check                       # offline self-test; --check --live adds a request

uv sync --extra docs                          # zensical
uv run python scripts/okf_validate.py docs    # OKF conformance (0 errors required)
uv run python scripts/gen_tools_reference.py  # regenerate docs/tools/reference.md
uv run python scripts/gen_config_reference.py # regenerate the settings table
uv run python scripts/gen_llms_txt.py         # regenerate docs/llms.txt and docs/llms-full.txt
uv run zensical build --clean --strict        # must print "No issues found"
```

## Rules

1. **The api.nasa.gov key stays in the environment.** It comes only from
   `NASA_MCP_NASA__API_KEY` (a `SecretStr`); YAML `api_key`/`token` is a config error. It is sent
   only to `api.nasa.gov` (the service's `key_hosts`), never across a redirect to another host,
   and is redacted (`api_key=***`) from URLs, logs, errors, cache keys and fixtures. Over HTTP it
   is used only with `nasa.allow_key_in_http_mode`. Never write a key value anywhere.
2. **Use the host that works.** Only NeoWs and InSight go through api.nasa.gov. DONKI, APOD,
   TechTransfer, EPIC and Trek use their direct hosts (DESIGN.md D7-D11). A new service gets its
   hosts in `providers/catalog.py` (the allow-list) and a quirk note in its tool module docstring
   pointing to RESEARCH.md.
3. **Validate before calling.** Upstreams that ignore bad filters (EONET, TechPort, DONKI, EPIC)
   get enums, date checks and mandatory limits on our side. Exoplanet row caps use TAP `maxrec`.
4. **URLs, not bytes.** Image, video, tile and file tools return URLs; never download media.
5. **Every result cites.** `source.citation` comes from the catalogue; service caveats
   (`result_notes`) go into `notes` and survive the budget.
6. **Tests stay hermetic.** Upstream calls go through `tests/fixture_router.py`; a test that makes
   an unrouted request fails. Live tests carry `network` (and `apikey` when they spend
   api.nasa.gov quota). New fixtures come from `scripts/record_fixtures.py record` and must pass
   `check`; synthetic fixtures are labelled `origin: synthetic`.
7. **Every tool** has a hermetic test in `tests/tools/`, a live test in `tests/live/test_live.py`
   and an entry in `tests/helpers.EVERY_TOOL_CALL` (enforced by `tests/test_integration_meta.py`).
8. **Docs**: every content page has OKF frontmatter; index pages have none; add a `docs/log.md`
   entry for substantive changes; regenerate the reference, configuration table and llms files
   and commit them (CI fails on drift). Never add `verified:`. Service pages live in
   `docs/providers/` (the nav calls the section "Services").
9. **Source files** start with SPDX lines; Python is PEP 8 with full type hints (`mypy --strict`).
10. Commit subjects start with `FIX:`, `FEATURE:`, `REFACTOR:`, `DOCS:`, `CLEANUP:`, `MODERNIZE:` or
    `UPDATE:`; bodies say what, why and how it was tested.
