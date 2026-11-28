---
title: "The api.nasa.gov key"
description: "Which nasa-mcp tools spend api.nasa.gov quota, how an operator sets NASA_MCP_NASA__API_KEY, DEMO_KEY limits and key safety."
type: Guide
tags:
  - api-key
  - credentials
  - security
  - rate-limits
generated:
  by: "claude/opus-5.5"
  at: "2026-11-27T00:00:00Z"
sources:
  - id: design
    resource: "DESIGN.md"
    title: "nasa-mcp design"
    author: "team:nasa-mcp"
  - id: research
    resource: "RESEARCH.md"
    title: "nasa-mcp research notes (upstream services, 2026-11-27)"
    author: "team:nasa-mcp"
  - id: api-auth
    resource: "https://raw.githubusercontent.com/nasa/api-docs/gh-pages/assets/html/authentication.html"
    title: "api.nasa.gov authentication and rate limits"
    author: "team:nasa"
status: stable
stale_after: "2027-05-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# The api.nasa.gov key

Only two services go through the api.nasa.gov gateway and spend its quota:
[NeoWs](../providers/neows.md) (`nasa_neo_feed`, `nasa_neo_lookup`, `nasa_neo_browse`) and
[InSight](../providers/insight.md) (`nasa_insight_weather`). Every other tool calls its service's
own keyless host, so it works the same with or without a key.

## Getting and setting a key

1. Get a free key at [api.nasa.gov](https://api.nasa.gov/){target=_blank} (a name and an e-mail
   address are asked for).
2. Put it in the environment the server starts in, **never in a file in the repository**:

    ```bash
    export NASA_MCP_NASA__API_KEY=...   # from your own secret store
    nasa-mcp
    ```

    In an MCP client config, put it in the server's `env` block
    ([examples](clients.md)).
3. Check with `nasa_ping`: `apiKey.mode` is `personal`. The value is never shown.

The key is accepted **only** from `NASA_MCP_NASA__API_KEY`: not from YAML (an `api_key` there is a
configuration error), CLI flags, MCP tool arguments or HTTP headers. nasa-mcp never reads `.env`
files on its own.

## Quotas

| Key | Documented | Observed 2026-11-27 |
| --- | --- | --- |
| Personal key | 1,000 requests/hour, rolling, shared by every api.nasa.gov API | not tested |
| `DEMO_KEY` | 30 requests/hour and 50/day per IP | `X-RateLimit-Limit: 10`; after ten requests HTTP 429 with `Retry-After: 79518` (about 22 hours) |

Without a key the server falls back to `DEMO_KEY` (`nasa.demo_key_fallback`, default `true`), and
`nasa_ping` adds a note saying so. When the quota is exhausted, NeoWs and InSight tools return
`rate_limited` with `details.retryAfterS` at once: the server waits out a `Retry-After` of at most
10 seconds and reports anything longer. With `nasa.demo_key_fallback: false` no key is sent, and
api.nasa.gov answers `API_KEY_MISSING`, reported as `auth_required` naming the environment
variable.

Every result that touched api.nasa.gov carries the gateway's `X-RateLimit-Limit` and
`X-RateLimit-Remaining` in `_meta["io.nasa-mcp/upstream"].apiNasaGovRateLimit`
(`{"limit": ..., "remaining": ...}`), and `nasa_ping` reports the last values seen.

## Over HTTP

With `--transport http`, callers are anonymous. The operator's key is used only when
`NASA_MCP_NASA__ALLOW_KEY_IN_HTTP_MODE=true`; otherwise HTTP callers get DEMO_KEY even when a key
is set. Enabling it lends the operator's hourly quota to every caller of the endpoint.

## What the server does with the key

* It sends the key as the `api_key` query parameter **only to `api.nasa.gov`**, and drops it on
  any redirect to another host.
* URLs are redacted (`api_key=***`) before they reach logs, `source.endpoints`, error details,
  cache keys or test fixtures. NeoWs echoes the key inside its `links`; those are never returned.
* The value is registered with the log redactor at start-up; cache keys and rate-limit buckets use
  `tok:` plus the first 12 hex digits of its SHA-256.
* `--print-config` shows `***` (or `null` when unset).
