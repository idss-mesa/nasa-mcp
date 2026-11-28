# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Live tests (marker ``network``; run with ``pytest -m network``). Real upstream, no router."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from nasa_mcp.config import load_config
from nasa_mcp.server import NasaServer, create_server


@pytest.fixture
async def live_server() -> AsyncIterator[NasaServer]:
    server = create_server(load_config(), transport="stdio")  # picks up NASA_MCP_NASA__API_KEY
    yield server
    await server.aclose()
