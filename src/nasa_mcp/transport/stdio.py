# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""stdio transport: one user, logs on stderr, MCP framing alone on stdout."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mcp.server.stdio import stdio_server

if TYPE_CHECKING:
    from nasa_mcp.server import NasaServer


async def serve_stdio(server: NasaServer) -> None:
    """Serve until stdin closes. The SDK loop is dual-era (legacy handshake or 2026-07-28)."""
    mcp_server = server.build_mcp_server()
    try:
        async with stdio_server() as (read_stream, write_stream):
            await mcp_server.run(
                read_stream, write_stream, mcp_server.create_initialization_options()
            )
    finally:
        await server.aclose()
