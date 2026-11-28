# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""``nasa://`` resources (DESIGN.md §10): static guides, the service reference and two
templates backed by tools."""

from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass
from importlib import resources as ir
from typing import TYPE_CHECKING, Any

from mcp import types as t

from nasa_mcp.errors import ToolError
from nasa_mcp.providers.catalog import services_reference

if TYPE_CHECKING:
    from nasa_mcp.server import NasaServer

META_KIND = "io.nasa-mcp/kind"
STATIC_TTL_MS = 86_400_000
DERIVED_TTL_MS = 3_600_000


@dataclass(frozen=True)
class StaticResource:
    uri: str
    name: str
    title: str
    description: str
    mime_type: str
    file: str | None = None


def _md(uri: str, name: str, title: str, description: str, file: str) -> StaticResource:
    return StaticResource(uri, name, title, description, "text/markdown", file)


STATIC: tuple[StaticResource, ...] = (
    _md("nasa://guide/overview", "overview", "nasa-mcp overview",
        "The NASA services nasa-mcp reaches, which tool to start with and what each returns.",
        "overview.md"),
    _md("nasa://guide/api-key", "api-key", "The api.nasa.gov key",
        "How an operator sets NASA_MCP_NASA__API_KEY, DEMO_KEY limits and the HTTP-mode rule.",
        "api-key.md"),
    _md("nasa://guide/rate-limits", "rate-limits", "Rate limits and caching",
        "api.nasa.gov hourly quotas, local politeness limits and the response cache.",
        "rate-limits.md"),
    _md("nasa://guide/citing", "citing", "Crediting NASA data",
        "NASA media and data usage guidelines and per-service citation text.", "citing.md"),
    StaticResource("nasa://reference/services", "services", "Service reference",
                   "Every service with hosts, key use, docs URL and citation (JSON).",
                   "application/json"),
)  # fmt: skip

TEMPLATES: tuple[tuple[str, str, str], ...] = (
    ("nasa://apod/{date}", "apod", "Astronomy Picture of the Day for one date (nasa_apod_get)."),
    ("nasa://neo/{asteroid_id}", "neo", "One near-Earth object by SPK-ID (nasa_neo_lookup)."),
)
_APOD_RE = re.compile(r"^nasa://apod/(?P<date>\d{4}-\d{2}-\d{2})$")
_NEO_RE = re.compile(r"^nasa://neo/(?P<id>\d{1,10})$")


@dataclass(frozen=True)
class ResourceContent:
    text: str
    mime_type: str
    ttl_ms: int


def list_resources() -> list[t.Resource]:
    return [
        t.Resource(
            uri=r.uri,
            name=r.name,
            title=r.title,
            description=r.description,
            mime_type=r.mime_type,
            meta={META_KIND: "static"},
        )
        for r in STATIC
    ]


def list_resource_templates() -> list[t.ResourceTemplate]:
    return [
        t.ResourceTemplate(
            uri_template=uri,
            name=name,
            description=desc,
            mime_type="application/json",
            meta={META_KIND: "derived"},
        )
        for uri, name, desc in TEMPLATES
    ]


def _static_text(res: StaticResource) -> str:
    if res.file:
        path = ir.files("nasa_mcp").joinpath(f"resources_static/{res.file}")
        return path.read_text("utf-8")
    return json.dumps(services_reference(), indent=1)


async def read_resource(uri: str, server: NasaServer) -> ResourceContent:
    for res in STATIC:
        if res.uri == uri:
            return ResourceContent(_static_text(res), res.mime_type, STATIC_TTL_MS)
    m = _APOD_RE.match(uri)
    if m:
        return await _derived(server, "nasa_apod_get", {"date": m["date"]})
    m = _NEO_RE.match(uri)
    if m:
        return await _derived(server, "nasa_neo_lookup", {"asteroid_id": m["id"]})
    known = [r.uri for r in STATIC] + [u for u, _, _ in TEMPLATES]
    raise ToolError(
        "not_found",
        f"Unknown resource {uri!r}.",
        details={"uri": uri, "didYouMean": difflib.get_close_matches(uri, known, n=3, cutoff=0.3)},
    )


async def _derived(server: NasaServer, tool: str, args: dict[str, Any]) -> ResourceContent:
    outcome = await server.call(tool, args)
    if outcome.is_error:
        err = outcome.payload.get("error", {})
        raise ToolError(
            err.get("code", "internal_error"),
            err.get("message", "failed"),
            details=err.get("details", {}),
        )
    return ResourceContent(
        json.dumps(outcome.payload, ensure_ascii=False), "application/json", DERIVED_TTL_MS
    )
