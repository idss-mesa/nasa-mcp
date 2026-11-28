# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""nasa-mcp: an MCP server for NASA open data APIs (api.nasa.gov and its listed services)."""

__version__ = "0.1.0"

#: Generic User-Agent (DESIGN.md D-UA): no owner name, e-mail address or local path.
USER_AGENT = f"nasa-mcp/{__version__} (+https://github.com/idss-mesa/nasa-mcp)"

__all__ = ["USER_AGENT", "__version__"]
