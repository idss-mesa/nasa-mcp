# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Local politeness limits, one bucket per (provider, identity) (DESIGN.md §6).

Most NASA services publish no rate limit, and api.nasa.gov's hourly quota is enforced by the
gateway, so the server applies its own politeness policy: a token bucket (rate, burst 1) plus
a concurrency semaphore per bucket.
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass

import anyio


@dataclass(frozen=True)
class Policy:
    rate_per_s: float
    concurrency: int


DEFAULT_POLICY = Policy(2.0, 2)


class _Bucket:
    def __init__(self, policy: Policy) -> None:
        self.interval = 1.0 / policy.rate_per_s
        self.next_at = 0.0
        self.lock = anyio.Lock()
        self.sem = anyio.Semaphore(policy.concurrency)


class RateLimiter:
    def __init__(
        self,
        *,
        sleep: Callable[[float], Awaitable[None]] | None = None,
        clock: Callable[[], float] | None = None,
        policies: Mapping[str, Policy] | None = None,
        default: Policy = DEFAULT_POLICY,
    ) -> None:
        self._sleep = sleep or anyio.sleep
        self._clock = clock or time.monotonic
        self._policies = dict(policies or {})
        self._default = default
        self._buckets: dict[tuple[str, str], _Bucket] = {}

    def _bucket(self, provider: str, identity: str) -> _Bucket:
        key = (provider, identity)
        bucket = self._buckets.get(key)
        if bucket is None:
            bucket = _Bucket(self._policies.get(provider, self._default))
            self._buckets[key] = bucket
        return bucket

    @asynccontextmanager
    async def slot(self, provider: str, identity: str = "anon") -> AsyncIterator[None]:
        bucket = self._bucket(provider, identity)
        async with bucket.sem:
            async with bucket.lock:
                now = self._clock()
                wait = bucket.next_at - now
                bucket.next_at = max(now, bucket.next_at) + bucket.interval
            if wait > 0:
                await self._sleep(wait)
            yield
