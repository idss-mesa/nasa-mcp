<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# Directory Update Log

## 2026-11-28

* **Creation**: [Mars rovers](providers/mars.md): Curiosity REMS and Perseverance MEDA weather, MMGIS rover positions, HiRISE/CTX orthoimages from the USGS Astrogeology STAC, and `nasa_mars_map`, which returns a GeoLibre web-map project of Mars. Counts updated to 40 tools over 17 services across the docs.
* **Update**: [Install](getting-started/install.md) rewritten as a reproducible new-machine walkthrough (uv, pinned release tag, `uv sync --frozen` with a uv-managed Python, offline and live checks, updating). [The api.nasa.gov key](getting-started/api-key.md) now explains how to get your own key, store it per machine (private file or macOS Keychain) and troubleshoot it. [Clients](getting-started/clients.md) adds a launcher that reads the key file at start-up so client configs hold no secret.

## 2026-11-27

* **Creation**: Established the nasa-mcp documentation bundle (OKF v0.2): root [index](index.md), this log, the Zensical configuration, the vendored OKF validator, the `llms.txt` generator and the post-build agent surface.
* **Creation**: [Getting started](getting-started/index.md) (with the [api.nasa.gov key](getting-started/api-key.md) guide and the generated settings table in [Configuration](getting-started/configuration.md)), [Tools](tools/index.md) (with the generated [Tool reference](tools/reference.md) and [Conventions](tools/conventions.md)), [Services](providers/index.md) (one page per service), [MCP protocol](mcp/index.md), [Deploy](deploy/index.md), [Develop](develop/index.md) and [About](about/index.md) sections.
* **Note**: Service facts were observed live on 2026-11-27 (RESEARCH.md): the api.nasa.gov DONKI route answered 404, TechTransfer redirected to its docs, the legacy APOD returned wrong content ahead of its 2026-12-01 retirement, and DEMO_KEY allowed 10 requests before a block of about 22 hours. Service pages carry `stale_after` dates.
* **Note**: NeoWs and InSight fixtures recorded with a personal key on 2026-11-28 (key values masked); see [Testing](develop/testing.md).
