# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Service descriptors (DESIGN.md §5).

Every NASA service nasa-mcp reaches is described by one :class:`Service`: the hosts it may
contact (the HTTP allow-list), whether the api.nasa.gov key is attached and on which hosts,
its local politeness policy, documentation, citation text and caveats. ``providers/`` is the
only package that knows an upstream URL or format.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

#: Every service id, in the order ``nasa_list_services`` reports them.
PROVIDER_IDS: tuple[str, ...] = (
    "apod",
    "neows",
    "donki",
    "epic",
    "insight",
    "mars",
    "techtransfer",
    "trek",
    "gibs",
    "eonet",
    "images",
    "ssd",
    "exoplanet",
    "osdr",
    "sscweb",
    "techport",
    "tle",
)

#: The api.nasa.gov gateway (api.data.gov / api-umbrella): the key goes in ``api_key``.
API_GATEWAY_HOST = "api.nasa.gov"
DEMO_KEY = "DEMO_KEY"

Operator = Literal["NASA", "NASA/JPL", "NASA/Caltech-IPAC", "third-party"]


@dataclass(frozen=True)
class Service:
    id: str
    name: str
    summary: str
    operator: Operator
    hosts: frozenset[str]
    docs_url: str
    citation: str
    #: Hosts that receive the api.nasa.gov key as ``api_key`` (empty: no key is ever sent).
    key_hosts: frozenset[str] = frozenset()
    rps: float = 2.0
    concurrency: int = 2
    #: Caveats every result from this service carries (stale data, third-party host...).
    result_notes: tuple[str, ...] = ()
    #: A cheap GET used by ``nasa_ping(check_upstream=true)``.
    ping_url: str | None = None
    ping_params: tuple[tuple[str, str], ...] = ()

    @property
    def uses_api_key(self) -> bool:
        return bool(self.key_hosts)
