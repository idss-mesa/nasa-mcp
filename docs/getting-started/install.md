---
title: "Install nasa-mcp"
description: "Install nasa-mcp from a checkout with uv, as a uv tool, or as the container image, and check that it runs."
type: Guide
tags:
  - install
  - uv
  - docker
generated:
  by: "claude/opus-5.5"
  at: "2026-11-27T00:00:00Z"
sources:
  - id: design
    resource: "DESIGN.md"
    title: "nasa-mcp design"
    author: "team:nasa-mcp"
status: stable
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# Install nasa-mcp

Requirements: Python 3.11-3.13 and [uv](https://docs.astral.sh/uv/){target=_blank}. The runtime
dependencies are small (`mcp`, `httpx`, `pydantic`, `pyyaml`, `structlog`, `anyio`, `starlette`,
`uvicorn`, `jsonschema`, `defusedxml`); no image or geospatial library is needed, because media
tools return URLs.

## From a checkout (recommended)

```bash
git clone https://github.com/idss-mesa/nasa-mcp && cd nasa-mcp
uv sync --frozen            # installs exactly the hash-locked versions in uv.lock
uv run nasa-mcp --check
```

`--check` is an offline self-test (configuration, tool schemas); it prints `"ok": true`, the
version and the 37 tool names. `--check --live` adds one tiny live request.

The build backend (hatchling) is also hash-locked: it lives in the `build` dependency group of
`uv.lock`, and the Dockerfile and CI build with `--no-build-isolation` so no unhashed build
dependency is fetched.

## As a uv tool

```bash
uv tool install --from . nasa-mcp
nasa-mcp --version
```

## As a container

```bash
docker build -t nasa-mcp:local .
docker run --rm -i nasa-mcp:local nasa-mcp --transport stdio    # stdio
docker run --rm -p 127.0.0.1:8080:8080 nasa-mcp:local           # HTTP
```

The image runs as uid 10001, serves stateless Streamable HTTP on port 8080 by default, and has a
`HEALTHCHECK` on `/healthz`. Base images are pinned by digest. To use a personal key, pass it from
your environment (`-e NASA_MCP_NASA__API_KEY`); see [the api.nasa.gov key](api-key.md) for the
HTTP-mode rule.
