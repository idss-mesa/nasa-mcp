# nasa-mcp

An [MCP](https://modelcontextprotocol.io/) server (spec 2026-07-28, stateless core) that gives AI agents
read-only access to the NASA open data services listed on [api.nasa.gov](https://api.nasa.gov/): the Astronomy
Picture of the Day, near-Earth asteroids, space weather, Earth and planetary imagery, natural events, exoplanets,
space biology, spacecraft positions and NASA technology. 40 tools over 17 services; every result carries units,
redacted source URLs and the citation for its service.

Several api.nasa.gov gateway routes are broken, slow or retiring (November 2026), so nasa-mcp calls each service on
the host that works. Only NeoWs and InSight use the api.nasa.gov key; the other 15 services need no key.

| Service | Tools | Key | Host and notes |
| --- | --- | --- | --- |
| APOD | `nasa_apod_get` | no | science.nasa.gov (the legacy api.nasa.gov APOD retires 2026-12-01) |
| Asteroids NeoWs | `nasa_neo_feed`, `nasa_neo_lookup`, `nasa_neo_browse` | **yes** | api.nasa.gov; feed windows at most 7 days |
| DONKI space weather | `nasa_donki_events`, `nasa_donki_notifications` | no | ccmc.gsfc.nasa.gov (the gateway route returns 404) |
| EPIC Earth images | `nasa_epic_images`, `nasa_epic_available_dates` | no | epic.gsfc.nasa.gov; archive image URLs |
| InSight Mars weather | `nasa_insight_weather` | **yes** | api.nasa.gov; **frozen archive**, sols 675-681 (October 2020) |
| Mars rovers | `nasa_mars_weather`, `nasa_mars_rover_positions`, `nasa_mars_map` | no | mars.nasa.gov (Curiosity REMS, Perseverance MEDA, MMGIS positions) and stac.astrogeology.usgs.gov (HiRISE/CTX COGs); the map is a GeoLibre project |
| TechTransfer | `nasa_techtransfer_search` | no | technology.nasa.gov (the gateway redirects to its docs) |
| Solar System Treks | `nasa_trek_list_layers`, `nasa_trek_tile_url` | no | trek.nasa.gov; Moon, Mars, Vesta WMTS URLs |
| GIBS Earth imagery | `nasa_gibs_list_layers`, `nasa_gibs_snapshot_url` | no | gibs.earthdata.nasa.gov; WMS snapshot URLs built offline |
| EONET natural events | `nasa_eonet_events`, `nasa_eonet_categories` | no | eonet.gsfc.nasa.gov |
| Image and Video Library | `nasa_images_search`, `nasa_images_asset` | no | images-api.nasa.gov |
| JPL SSD / CNEOS | `nasa_ssd_close_approaches`, `nasa_ssd_fireballs`, `nasa_ssd_sentry`, `nasa_ssd_scout`, `nasa_ssd_nhats`, `nasa_ssd_sbdb_lookup` | no | ssd-api.jpl.nasa.gov |
| Exoplanet Archive | `nasa_exoplanet_search`, `nasa_exoplanet_query` | no | exoplanetarchive.ipac.caltech.edu (TAP/ADQL) |
| OSDR (GeneLab) | `nasa_osdr_search`, `nasa_osdr_study`, `nasa_osdr_files` | no | osdr.nasa.gov |
| SSCWeb | `nasa_ssc_observatories`, `nasa_ssc_locations` | no | sscweb.gsfc.nasa.gov; at most 2 days per call |
| TechPort | `nasa_techport_projects`, `nasa_techport_project` | no | techport.nasa.gov |
| TLE API | `nasa_tle_search`, `nasa_tle_get` | no | tle.ivanstanojevic.me: **third-party**, mirrors CelesTrak |

Plus `nasa_ping` and `nasa_list_services`.

* Dates are `YYYY-MM-DD` (UTC); numbers that upstream sends as strings are converted and their units named.
* Image, video and tile tools return **URLs**, never bytes.
* Long lists are paged and trimmed to a 50 KB result budget (200 KB hard cap).
* Errors are tool results `{"error": {code, message, details, hint}}`.

## Set up on a new machine

Works on macOS, Linux and Windows via WSL 2. You need `git` and [uv](https://docs.astral.sh/uv/); uv
downloads its own Python, and every dependency comes from the hash-locked `uv.lock`, so machines on
the same tag get identical environments. Full walkthrough:
[Install](https://idss-mesa.github.io/nasa-mcp/getting-started/install/).

**1. Install uv** (skip if `uv --version` works):

```bash
brew install uv                                     # macOS
curl -LsSf https://astral.sh/uv/install.sh | sh     # Linux / WSL (or: pip install --user uv)
```

**2. Clone a pinned release and build the locked environment:**

```bash
git clone https://github.com/idss-mesa/nasa-mcp.git ~/nasa-mcp && cd ~/nasa-mcp
git checkout v0.1.0                                 # omit to track main
uv sync --frozen --python 3.12 --managed-python
uv run nasa-mcp --check                             # offline self-test: "ok": true, 40 tools
```

**3. Get your own NASA API key** (free, about a minute; recommended):

1. Go to <https://api.nasa.gov/> and fill in the **Generate API Key** form (name and e-mail address).
2. The 40-character key appears on the page and is e-mailed to you.
3. Store it in a private file outside the repository. `read -rs` keeps it off the screen and out of
   your shell history; run these lines in one terminal:

```bash
mkdir -p ~/.config/nasa-mcp
read -rs -p "Paste your NASA API key, then Enter: " K; echo
printf 'NASA_MCP_NASA__API_KEY=%s\n' "$K" > ~/.config/nasa-mcp/env; unset K
chmod 600 ~/.config/nasa-mcp/env
```

Only NeoWs and InSight use the key. Without one, the server falls back to `DEMO_KEY`: documented at
30 requests/hour, observed at **10 per hour followed by a block of about 22 hours**. The other 15
services need no key. **Never commit the key or paste it into chats or issues**; if it leaks,
generate a new one.

**4. Verify live:**

```bash
set -a; . ~/.config/nasa-mcp/env; set +a
uv run nasa-mcp --check --live                      # "ok": true and ping.apiKey.mode == "personal"
```

**5. Connect a client.** The launcher reads the key file at start-up, so no client config holds
the key. In Claude Code:

```bash
claude mcp add nasa -s user -- \
  sh -c 'set -a; . "$HOME/.config/nasa-mcp/env"; set +a; exec uv run --frozen --directory "$HOME/nasa-mcp" nasa-mcp'
```

Claude Desktop (`claude_desktop_config.json`; use the absolute path that `command -v uv` prints,
because GUI apps often lack `uv` on their `PATH`):

```json
{
  "mcpServers": {
    "nasa": {
      "command": "/bin/sh",
      "args": ["-c", "set -a; . \"$HOME/.config/nasa-mcp/env\"; set +a; exec /ABSOLUTE/PATH/TO/uv run --frozen --directory \"$HOME/nasa-mcp\" nasa-mcp"]
    }
  }
}
```

Then ask the agent to call `nasa_ping`. Other options: Streamable HTTP
(`uv run nasa-mcp --transport http` serves `127.0.0.1:8080/mcp`) and Docker (`docker compose up
--build`). If `apiKey.mode` says `demo`, see
[troubleshooting](https://idss-mesa.github.io/nasa-mcp/getting-started/api-key/#troubleshooting).

### How the server handles the key

The key is read **only** from the environment variable `NASA_MCP_NASA__API_KEY`, never from YAML,
flags, tool arguments or HTTP headers. `.env` files are not loaded, and an `api_key` in the YAML
config is rejected. The key is sent only to `api.nasa.gov` and is redacted (`api_key=***`) in
URLs, logs, errors and test fixtures. Over HTTP the operator's key is used only with
`NASA_MCP_NASA__ALLOW_KEY_IN_HTTP_MODE=true`. `nasa_ping` reports which key is in use and the
remaining quota.

## Documentation

`docs/` is an Open Knowledge Format (OKF v0.2) bundle built with Zensical and published at
<https://idss-mesa.github.io/nasa-mcp/>; agents can read `docs/llms.txt` and `docs/llms-full.txt`. Start with
`docs/getting-started/install.md`. Design and decision register: `DESIGN.md`; verified upstream facts:
`RESEARCH.md`.

## Development

```bash
uv sync --extra dev
uv run ruff check src tests scripts && uv run ruff format --check src tests scripts
uv run mypy --strict src
uv run pytest                                    # hermetic (recorded fixtures, no network)
uv run pytest -m network tests/live              # live; NeoWs/InSight tests also carry -m apikey
uv run python scripts/record_fixtures.py check   # fixture sizes, hosts, no secrets
uv run python scripts/record_fixtures.py record  # re-record (uses NASA_MCP_NASA__API_KEY or DEMO_KEY)
```

Docs: `uv sync --extra docs`, then `scripts/gen_tools_reference.py`, `scripts/gen_config_reference.py`,
`scripts/gen_llms_txt.py`, `scripts/okf_validate.py docs` and `zensical build --strict` (see `AGENTS.md`).

## Status

Version 0.1.0, published at <https://github.com/idss-mesa/nasa-mcp>. Every tool, including the
api.nasa.gov ones, has been verified live and has recorded test fixtures.

## Licence

Code: MIT (see `LICENSE`; `NOTICE` credits code adapted from idss-mesa/neon-mcp via weather-station-mcp). Docs:
CC BY 4.0. Data returned by the server are **not** covered by the MIT licence: NASA material is generally not
copyrighted, but credit NASA and do not imply endorsement; APOD images are often copyrighted by their authors; the
Exoplanet Archive and GIBS ask for acknowledgements; TLE data come from a third-party service mirroring CelesTrak;
the REMS Mars weather file is "intended for outreach purposes only" (Centro de Astrobiologia); the HiRISE and CTX
products found through USGS Astrogeology are CC0-1.0. Every result's `source.citation` gives the credit line.
