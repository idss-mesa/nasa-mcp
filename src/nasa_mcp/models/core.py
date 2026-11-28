# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Models of ``nasa_ping`` and ``nasa_list_services``."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from nasa_mcp.models.common import NasaInput, NasaOutput, ToolResultBase


class PingInput(NasaInput):
    check_upstream: bool = Field(
        False,
        description="Make one tiny live request per enabled service and report latency "
        "(spends 2 api.nasa.gov key requests: NeoWs and InSight).",
    )


class ListServicesInput(NasaInput):
    service: str | None = Field(
        None, description="Only this service id (e.g. donki). Default: every service."
    )


class ServerInfo(NasaOutput):
    name: str
    version: str
    protocol_version: str
    transport: Literal["stdio", "http"]


class ApiKeyState(NasaOutput):
    mode: Literal["personal", "demo", "none"] = Field(
        description="personal = the operator's key; demo = DEMO_KEY; none = no key is sent."
    )
    env_var: str = Field(description="Where the operator sets the key.")
    rate_limit: dict[str, int] | None = Field(
        None, description="X-RateLimit-Limit / -Remaining from the last api.nasa.gov response."
    )


class UpstreamCheck(NasaOutput):
    service: str
    ok: bool
    latency_ms: float
    status: str


class PingOutput(ToolResultBase):
    server: ServerInfo
    api_key: ApiKeyState
    services: list[str] = Field(description="Enabled service ids.")
    upstream: list[UpstreamCheck] | None = None


class ServiceOut(NasaOutput):
    id: str
    name: str
    summary: str
    operator: str
    hosts: list[str]
    uses_api_key: bool
    docs_url: str
    citation: str
    tools: list[str]
    caveats: list[str]
    enabled: bool


class ListServicesOutput(ToolResultBase):
    services: list[ServiceOut]
