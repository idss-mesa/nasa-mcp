# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Shared dependencies of every provider and the cached fetch helpers (DESIGN.md §7, §9).

Tool handlers call :func:`get_json` / :func:`get_text`; they never touch ``httpx``. Cache
keys are ``service|url|sorted-params`` and never include the API key (responses do not
depend on which key fetched them).
"""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import urlencode

from nasa_mcp.errors import UpstreamError

if TYPE_CHECKING:
    from nasa_mcp.config import Config
    from nasa_mcp.context import ToolContext
    from nasa_mcp.upstream.cache import TTLCache
    from nasa_mcp.upstream.client import UpstreamClient

KeyMode = Literal["personal", "demo", "none"]
TTLClass = Literal["default", "static", "archive", "none"]


def utc_today() -> dt.date:
    return dt.datetime.now(dt.UTC).date()


@dataclass
class Deps:
    client: UpstreamClient
    config: Config
    caches: dict[str, TTLCache]
    key_mode: KeyMode
    today: Callable[[], dt.date] = utc_today


def cache_key(service: str, url: str, params: Mapping[str, Any] | None) -> str:
    query = urlencode(sorted((k, str(v)) for k, v in (params or {}).items()))
    return f"{service}|{url}?{query}"


async def _fetch(
    ctx: ToolContext,
    service: str,
    url: str,
    *,
    params: Mapping[str, Any] | None,
    headers: Mapping[str, str] | None,
    ttl: TTLClass,
    as_json: bool,
) -> Any:
    deps = ctx.deps

    async def fetch() -> Any:
        response = await deps.client.get(
            service, url, params=params, headers=headers, stats=ctx.stats
        )
        if not as_json:
            return response.text
        try:
            return response.json()
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise UpstreamError(
                "parse",
                "expected JSON, got " + (response.headers.get("content-type") or "no content type"),
                provider=service,
                host=response.request.url.host,
            ) from None

    if ttl == "none":
        return await fetch()
    key = cache_key(service, url, params) + ("" if as_json else "#text")
    value, hit = await deps.caches[ttl].get_or_fetch(key, fetch)
    if hit:
        ctx.stats.record_hit(service)
        ctx.stats.record_endpoint(service, url)
    return value


async def get_json(
    ctx: ToolContext,
    service: str,
    url: str,
    *,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    ttl: TTLClass = "default",
) -> Any:
    """GET ``url`` for ``service`` and decode JSON (cached by ``ttl`` class)."""
    return await _fetch(ctx, service, url, params=params, headers=headers, ttl=ttl, as_json=True)


async def get_text(
    ctx: ToolContext,
    service: str,
    url: str,
    *,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    ttl: TTLClass = "default",
) -> str:
    """GET ``url`` for ``service`` and return the body as text (cached by ``ttl`` class)."""
    text: str = await _fetch(
        ctx, service, url, params=params, headers=headers, ttl=ttl, as_json=False
    )
    return text
