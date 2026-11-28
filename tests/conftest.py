# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Shared fixtures: hermetic router, config, server factory (fixed "today")."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

import pytest
from pydantic import SecretStr

from nasa_mcp.config import Config
from nasa_mcp.logging import forget_secrets
from nasa_mcp.server import NasaServer, create_server
from tests.fixture_router import FixtureRouter
from tests.helpers import TODAY


class FakeSleep:
    def __init__(self) -> None:
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


@pytest.fixture(autouse=True)
def _isolate() -> Iterator[None]:
    yield
    forget_secrets()


@pytest.fixture
def router() -> Iterator[FixtureRouter]:
    r = FixtureRouter()
    yield r
    assert not r.unexpected, f"unexpected upstream calls: {r.unexpected}"


@pytest.fixture
def fake_sleep() -> FakeSleep:
    return FakeSleep()


@pytest.fixture
def config() -> Config:
    return Config()


@pytest.fixture
async def make_server(
    config: Config, router: FixtureRouter, fake_sleep: FakeSleep
) -> AsyncIterator[Callable[..., NasaServer]]:
    servers: list[NasaServer] = []

    def _make(
        *,
        transport: str = "stdio",
        token: str | None = None,
        config: Config | None = None,
        **_: Any,
    ) -> NasaServer:
        cfg = (config or base).model_copy(deep=True)
        if token:
            cfg.nasa.api_key = SecretStr(token)
        server = create_server(
            cfg,
            transport=transport,  # type: ignore[arg-type]
            http_transport=router.transport,
            sleep=fake_sleep,
            today=lambda: TODAY,
        )
        servers.append(server)
        return server

    base = config
    yield _make
    for s in servers:
        await s.aclose()


@pytest.fixture
async def server(make_server: Callable[..., NasaServer]) -> NasaServer:
    return make_server()


@pytest.fixture
async def http_server(make_server: Callable[..., NasaServer]) -> NasaServer:
    return make_server(transport="http")
