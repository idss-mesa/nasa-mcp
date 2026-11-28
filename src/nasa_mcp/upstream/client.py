# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""The one upstream HTTP client (DESIGN.md §7, §8).

* one ``httpx.AsyncClient`` per process, ``follow_redirects=False``; redirects are followed
  manually, one hop at a time, only to hosts on the calling provider's allow-list;
* GET only (every NASA endpoint used is a read-only GET);
* the api.nasa.gov key is attached as ``api_key`` only to the calling service's key hosts and
  is never carried to another host on a redirect; URLs are redacted before they are logged
  or recorded; ``X-RateLimit-*`` headers from api.nasa.gov are copied into the call stats;
* retries: 429 honours a ``Retry-After`` of at most 10 s (longer = quota exhausted, reported
  at once); 5xx and transport errors back off ``0.5*2^n`` +
  jitter; at most 3 attempts; timeouts connect 10 s / read 60 s; a generic User-Agent (D-UA).
"""

from __future__ import annotations

import random
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from urllib.parse import urljoin, urlsplit

import anyio
import httpx
import structlog

from nasa_mcp import USER_AGENT
from nasa_mcp.errors import UpstreamError
from nasa_mcp.providers.base import API_GATEWAY_HOST
from nasa_mcp.upstream.ratelimit import RateLimiter
from nasa_mcp.upstream.redact import redact_text, redact_url, token_identity

if TYPE_CHECKING:
    from nasa_mcp.context import UpstreamStats

MAX_ATTEMPTS = 3
MAX_REDIRECTS = 5
#: Longest ``Retry-After`` the client waits out before retrying a 429 (seconds).
MAX_RETRY_WAIT_S = 10.0

log = structlog.get_logger("nasa_mcp.http")


@dataclass(frozen=True)
class TokenPlacement:
    """Where a provider's token goes: a query parameter, only on ``hosts``."""

    param: str
    hosts: frozenset[str]


def _log_query(params: Mapping[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in (params or {}).items():
        if key.lower() in ("token", "api_key", "apikey", "access_token"):
            continue
        if key in ("lat", "lon", "latitude", "longitude"):
            try:
                out[key] = round(float(value), 3)
            except (TypeError, ValueError):
                out[key] = "?"
        else:
            out[key] = str(value)[:80]
    return out


class UpstreamClient:
    def __init__(
        self,
        *,
        limiter: RateLimiter,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
        tokens: Mapping[str, tuple[str, TokenPlacement]] | None = None,
        provider_hosts: Mapping[str, frozenset[str]],
    ) -> None:
        self._limiter = limiter
        self._sleep = sleep or anyio.sleep
        self._tokens = dict(tokens or {})
        self._hosts = dict(provider_hosts)
        self._client = httpx.AsyncClient(
            transport=transport,
            follow_redirects=False,
            timeout=httpx.Timeout(60.0, connect=10.0),
            limits=httpx.Limits(max_connections=8),
            headers={"User-Agent": USER_AGENT},
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    def identity(self, provider: str) -> str:
        entry = self._tokens.get(provider)
        return token_identity(entry[0] if entry else None)

    def _check_host(self, provider: str, url: str) -> str:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        allowed = self._hosts.get(provider, frozenset())
        if parts.scheme != "https" or host not in allowed:
            raise UpstreamError(
                "host",
                f"refusing to contact a host outside the {provider} allow-list ({host or 'none'})",
                provider=provider,
                host=host,
            )
        return host

    def _with_token(
        self, provider: str, host: str, params: Mapping[str, Any] | None
    ) -> dict[str, Any] | None:
        entry = self._tokens.get(provider)
        if entry is None:
            return dict(params) if params is not None else None
        token, placement = entry
        out = dict(params or {})
        out.pop(placement.param, None)
        if host in placement.hosts:
            out[placement.param] = token
        return out

    async def get(
        self,
        provider: str,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        stats: UpstreamStats | None = None,
    ) -> httpx.Response:
        """GET with redirects, retries and limits; raises :class:`UpstreamError` on failure."""
        return await self._request(
            provider, "GET", url, params=params, headers=headers, stats=stats
        )

    async def _request(
        self,
        provider: str,
        method: str,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        stats: UpstreamStats | None = None,
    ) -> httpx.Response:
        if stats is not None:
            stats.record_endpoint(provider, redact_url(url.split("?", 1)[0]))
        current_url = url
        current_params: Mapping[str, Any] | None = params
        for _hop in range(MAX_REDIRECTS + 1):
            host = self._check_host(provider, current_url)
            send_params = self._with_token(provider, host, current_params)
            response = await self._attempts(
                provider, method, current_url, send_params, headers, host, stats
            )
            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("location")
                if not location:
                    raise UpstreamError(
                        "status",
                        "redirect without Location",
                        provider=provider,
                        status=response.status_code,
                        host=host,
                    )
                current_url = urljoin(str(response.request.url), location)
                # The token is re-attached only if the next hop is one of the provider's
                # hosts (``_with_token``); the original query string is never re-sent.
                current_params = None
                continue
            if response.status_code >= 400:
                text = response.text[:300] if response.content else ""
                raise UpstreamError(
                    "status",
                    redact_text(text) or f"HTTP {response.status_code}",
                    provider=provider,
                    status=response.status_code,
                    host=host,
                    retry_after_s=_retry_after(response),
                )
            return response
        raise UpstreamError(
            "status", "too many redirects", provider=provider, host=urlsplit(url).hostname
        )

    async def _attempts(
        self,
        provider: str,
        method: str,
        url: str,
        params: Mapping[str, Any] | None,
        headers: Mapping[str, str] | None,
        host: str,
        stats: UpstreamStats | None,
    ) -> httpx.Response:
        last_exc: Exception | None = None
        kind = "transport"
        identity = self.identity(provider)
        for attempt in range(1, MAX_ATTEMPTS + 1):
            started = time.monotonic()
            try:
                async with self._limiter.slot(provider, identity):
                    if stats is not None:
                        stats.record_request(provider)
                    response = await self._client.request(
                        method, url, params=params, headers=headers
                    )
            except httpx.TimeoutException as exc:
                last_exc = exc
                kind = "timeout"
            except httpx.TransportError as exc:
                last_exc = exc
                kind = "transport"
            else:
                log.info(
                    "upstream.http",
                    provider=provider,
                    host=host,
                    method=method,
                    path=urlsplit(url).path,
                    query=_log_query(params),
                    status=response.status_code,
                    ms=round((time.monotonic() - started) * 1000, 1),
                    attempt=attempt,
                )
                if stats is not None and host == API_GATEWAY_HOST:
                    stats.record_rate_limit(
                        _int_header(response, "x-ratelimit-limit"),
                        _int_header(response, "x-ratelimit-remaining"),
                    )
                if response.status_code == 429 and attempt < MAX_ATTEMPTS:
                    wait = _retry_after(response)
                    if wait is not None and wait > MAX_RETRY_WAIT_S:
                        # An hourly/daily quota is exhausted: report now instead of waiting.
                        return response
                    await self._sleep(wait or 0.5 * 2 ** (attempt - 1))
                    continue
                if response.status_code >= 500 and attempt < MAX_ATTEMPTS:
                    await self._sleep(_backoff(attempt))
                    continue
                return response
            if attempt < MAX_ATTEMPTS:
                await self._sleep(_backoff(attempt))
        raise UpstreamError(
            "timeout" if kind == "timeout" else "transport",
            type(last_exc).__name__ if last_exc else "unknown",
            provider=provider,
            host=host,
        )


def _backoff(attempt: int) -> float:
    return float(0.5 * 2 ** (attempt - 1) + random.uniform(0, 0.25))  # noqa: S311 - jitter only


def _retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("retry-after")
    if raw is None:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        return None


def _int_header(response: httpx.Response, name: str) -> int | None:
    raw = response.headers.get(name)
    try:
        return int(raw) if raw is not None else None
    except ValueError:
        return None
