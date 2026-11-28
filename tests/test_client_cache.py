# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Upstream client (allow-list, redirects, key placement, retries), cache and limiter."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import anyio
import httpx
import pytest

from nasa_mcp import USER_AGENT
from nasa_mcp.context import UpstreamStats
from nasa_mcp.errors import UpstreamError
from nasa_mcp.providers.catalog import SERVICES
from nasa_mcp.upstream.cache import TTLCache
from nasa_mcp.upstream.client import TokenPlacement, UpstreamClient
from nasa_mcp.upstream.ratelimit import Policy, RateLimiter
from tests.conftest import FakeSleep
from tests.fixture_router import TEST_TOKEN

Handler = Callable[[httpx.Request], httpx.Response]
SSD = "https://ssd-api.jpl.nasa.gov/fireball.api"
NEO = "https://api.nasa.gov/neo/rest/v1/feed"
HOSTS = {s.id: s.hosts for s in SERVICES.values()}
KEY_PLACEMENT = TokenPlacement("api_key", frozenset({"api.nasa.gov"}))


async def _no_sleep(seconds: float) -> None:
    del seconds


def make(handler: Handler, sleep: FakeSleep, token: str | None = None) -> UpstreamClient:
    """``sleep`` records the client's retry back-off only (the limiter has its own)."""
    return UpstreamClient(
        limiter=RateLimiter(sleep=_no_sleep),
        transport=httpx.MockTransport(handler),
        sleep=sleep,
        tokens={"neows": (token, KEY_PLACEMENT)} if token else None,
        provider_hosts=HOSTS,
    )


async def test_user_agent_is_generic(fake_sleep: FakeSleep) -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(200, json=[])

    client = make(handler, fake_sleep)
    await client.get("ssd", SSD)
    await client.aclose()
    assert seen[0].headers["user-agent"] == USER_AGENT
    assert USER_AGENT == "nasa-mcp/0.1.0 (+https://github.com/idss-mesa/nasa-mcp)"


@pytest.mark.parametrize(
    ("provider", "url"),
    [
        ("ssd", "https://example.com/x"),
        ("ssd", "http://ssd-api.jpl.nasa.gov/x"),
        ("ssd", "https://api.nasa.gov/x"),  # another service's host
        ("eonet", "https://ssd-api.jpl.nasa.gov/x"),
        ("nobody", "https://ssd-api.jpl.nasa.gov/x"),
    ],
)
async def test_host_allow_list(provider: str, url: str, fake_sleep: FakeSleep) -> None:
    client = make(lambda r: httpx.Response(200), fake_sleep)
    with pytest.raises(UpstreamError) as info:
        await client.get(provider, url)
    await client.aclose()
    assert info.value.kind == "host"


async def test_key_only_on_gateway_host_and_dropped_on_redirect(fake_sleep: FakeSleep) -> None:
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        if req.url.path == "/neo/rest/v1/feed":
            return httpx.Response(302, headers={"location": "https://api.nasa.gov/neo/rest/v1/b"})
        return httpx.Response(200, json={})

    client = make(handler, fake_sleep, token=TEST_TOKEN)
    await client.get("ssd", SSD, params={"api_key": "user-supplied"})
    await client.get("neows", NEO, params={"start_date": "2026-11-27"})
    await client.aclose()
    assert TEST_TOKEN not in seen[0]
    assert f"api_key={TEST_TOKEN}" in seen[1] and "start_date=2026-11-27" in seen[1]
    # redirect to the same host: the key is re-attached, the old query string is not re-sent
    assert seen[2].startswith("https://api.nasa.gov/neo/rest/v1/b?api_key=")
    assert "start_date" not in seen[2]
    assert client.identity("neows").startswith("tok:") and client.identity("ssd") == "anon"


async def test_rate_limit_headers_recorded(fake_sleep: FakeSleep) -> None:
    headers = {"x-ratelimit-limit": "1000", "x-ratelimit-remaining": "998"}
    client = make(lambda r: httpx.Response(200, json={}, headers=headers), fake_sleep, TEST_TOKEN)
    stats = UpstreamStats()
    await client.get("neows", NEO, stats=stats)
    await client.aclose()
    assert stats.as_meta()["apiNasaGovRateLimit"] == {"limit": 1000, "remaining": 998}


async def test_long_retry_after_is_not_waited(fake_sleep: FakeSleep) -> None:
    calls = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429, headers={"retry-after": "79000"}, json={"error": {}})

    client = make(handler, fake_sleep, TEST_TOKEN)
    with pytest.raises(UpstreamError) as info:
        await client.get("neows", NEO)
    await client.aclose()
    assert calls["n"] == 1 and info.value.status == 429 and info.value.retry_after_s == 79000
    assert fake_sleep.calls == []


async def test_redirect_to_other_host_refused(fake_sleep: FakeSleep) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://evil.example/steal"})

    client = make(handler, fake_sleep, token=TEST_TOKEN)
    with pytest.raises(UpstreamError) as info:
        await client.get("neows", NEO)
    await client.aclose()
    assert info.value.kind == "host" and TEST_TOKEN not in info.value.message


async def test_redirect_loop_and_missing_location(fake_sleep: FakeSleep) -> None:
    client = make(lambda r: httpx.Response(302, headers={"location": "/again"}), fake_sleep)
    with pytest.raises(UpstreamError, match="too many redirects"):
        await client.get("ssd", SSD)
    await client.aclose()
    client = make(lambda r: httpx.Response(302), fake_sleep)
    with pytest.raises(UpstreamError, match="without Location"):
        await client.get("ssd", SSD)
    await client.aclose()


async def test_429_honours_retry_after(fake_sleep: FakeSleep) -> None:
    calls = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"retry-after": "7"})
        return httpx.Response(200, json={"ok": True})

    client = make(handler, fake_sleep)
    stats = UpstreamStats()
    r = await client.get("ssd", SSD, stats=stats)
    await client.aclose()
    assert r.json() == {"ok": True}
    assert 7.0 in fake_sleep.calls and stats.requests == 2
    assert stats.as_meta()["byProvider"] == {"ssd": {"requests": 2, "cacheHits": 0}}


async def test_5xx_gives_up_after_three_attempts(fake_sleep: FakeSleep) -> None:
    calls = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(503, text="busy")

    client = make(handler, fake_sleep)
    with pytest.raises(UpstreamError) as info:
        await client.get("ssd", SSD)
    await client.aclose()
    assert calls["n"] == 3 and info.value.status == 503


@pytest.mark.parametrize(
    ("exc", "kind"),
    [(httpx.ConnectError("boom"), "transport"), (httpx.ReadTimeout("slow"), "timeout")],
)
async def test_transport_errors(exc: Exception, kind: str, fake_sleep: FakeSleep) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        raise exc

    client = make(handler, fake_sleep)
    with pytest.raises(UpstreamError) as info:
        await client.get("ssd", SSD)
    await client.aclose()
    assert info.value.kind == kind
    first, second = fake_sleep.calls  # 0.5 * 2^n + jitter in [0, 0.25], two retries
    assert 0.5 <= first <= 0.75 and 1.0 <= second <= 1.25


async def test_error_body_is_redacted(fake_sleep: FakeSleep) -> None:
    from nasa_mcp.logging import register_secret

    register_secret(TEST_TOKEN)
    client = make(lambda r: httpx.Response(400, text=f"bad api_key={TEST_TOKEN}"), fake_sleep,
                  token=TEST_TOKEN)  # fmt: skip
    with pytest.raises(UpstreamError) as info:
        await client.get("neows", NEO)
    await client.aclose()
    assert TEST_TOKEN not in info.value.message


async def test_cache_single_flight_stale_and_disk(tmp_path: Path) -> None:
    clock = {"t": 0.0}
    cache = TTLCache(max_entries=2, ttl_s=10, stale_if_error_s=100, disk_dir=str(tmp_path),
                     clock=lambda: clock["t"])  # fmt: skip
    calls = {"n": 0}

    async def fetch() -> dict[str, int]:
        calls["n"] += 1
        await anyio.sleep(0.01)
        return {"v": calls["n"]}

    async with anyio.create_task_group() as tg:
        for _ in range(5):
            tg.start_soon(cache.get_or_fetch, "k", fetch)
    assert calls["n"] == 1  # single flight
    value, hit = await cache.get_or_fetch("k", fetch)
    assert value == {"v": 1} and hit
    clock["t"] = 50.0  # expired, but inside stale-if-error

    async def boom() -> None:
        raise UpstreamError("transport", "down")

    value, hit = await cache.get_or_fetch("k", boom)
    assert value == {"v": 1}
    clock["t"] = 500.0
    with pytest.raises(UpstreamError):
        await cache.get_or_fetch("k", boom)
    fresh = TTLCache(max_entries=2, ttl_s=10_000, stale_if_error_s=0, disk_dir=str(tmp_path),
                     clock=lambda: clock["t"])  # fmt: skip
    assert fresh.peek("k") == {"v": 1}  # disk layer, read by another cache instance
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("c", 3)
    assert len(cache) <= 2  # LRU bound


async def test_rate_limiter_spaces_requests() -> None:
    sleeps: list[float] = []

    async def sleep(s: float) -> None:
        sleeps.append(s)

    limiter = RateLimiter(sleep=sleep, policies={"ssd": Policy(1.0, 1)})
    for _ in range(3):
        async with limiter.slot("ssd"):
            pass
    assert sum(sleeps) >= 1.0  # 1 req/s: the third request waited
