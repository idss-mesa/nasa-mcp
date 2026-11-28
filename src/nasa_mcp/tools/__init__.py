# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Importing this package registers every tool (side effect)."""

from nasa_mcp.tools import (
    apod,
    core,
    donki,
    eonet,
    epic,
    exoplanet,
    gibs,
    images,
    insight,
    mars,
    neows,
    osdr,
    sscweb,
    ssd,
    techport,
    techtransfer,
    tle,
    trek,
)

__all__ = [
    "apod",
    "core",
    "donki",
    "eonet",
    "epic",
    "exoplanet",
    "gibs",
    "images",
    "insight",
    "mars",
    "neows",
    "osdr",
    "sscweb",
    "ssd",
    "techport",
    "techtransfer",
    "tle",
    "trek",
]
