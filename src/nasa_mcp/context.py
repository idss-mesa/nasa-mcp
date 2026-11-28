# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Per-call context handed to every tool handler."""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from nasa_mcp.config import Config
    from nasa_mcp.providers.deps import Deps

TransportName = Literal["stdio", "http"]

current_request_id: ContextVar[str | None] = ContextVar("nasa_mcp_request_id", default=None)


@dataclass
class ProviderStats:
    requests: int = 0
    cache_hits: int = 0


@dataclass
class UpstreamStats:
    """What one call cost upstream (result ``_meta`` ``io.nasa-mcp/upstream``)."""

    requests: int = 0
    cache_hits: int = 0
    endpoints: list[str] = field(default_factory=list)
    by_provider: dict[str, ProviderStats] = field(default_factory=dict)
    #: Last ``X-RateLimit-Limit`` / ``X-RateLimit-Remaining`` seen from api.nasa.gov.
    rate_limit: dict[str, int] = field(default_factory=dict)

    def _p(self, provider: str) -> ProviderStats:
        return self.by_provider.setdefault(provider, ProviderStats())

    def record_endpoint(self, provider: str, endpoint: str) -> None:
        self._p(provider)
        if endpoint not in self.endpoints:
            self.endpoints.append(endpoint)

    def record_request(self, provider: str) -> None:
        self.requests += 1
        self._p(provider).requests += 1

    def record_hit(self, provider: str) -> None:
        self.cache_hits += 1
        self._p(provider).cache_hits += 1

    def record_rate_limit(self, limit: int | None, remaining: int | None) -> None:
        if limit is not None:
            self.rate_limit["limit"] = limit
        if remaining is not None:
            self.rate_limit["remaining"] = remaining

    @property
    def providers(self) -> list[str]:
        return list(self.by_provider)

    def as_meta(self) -> dict[str, Any]:
        meta: dict[str, Any] = {
            "requests": self.requests,
            "cacheHits": self.cache_hits,
            "byProvider": {
                k: {"requests": v.requests, "cacheHits": v.cache_hits}
                for k, v in self.by_provider.items()
            },
        }
        if self.rate_limit:
            meta["apiNasaGovRateLimit"] = dict(self.rate_limit)
        return meta


@dataclass(frozen=True)
class ToolContext:
    config: Config
    deps: Deps
    transport: TransportName
    tool_name: str
    stats: UpstreamStats
    request_id: str | None = None
