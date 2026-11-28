# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""``nasa_ping`` and ``nasa_list_services`` (DESIGN.md §4.1)."""

from __future__ import annotations

import time

from mcp.types import LATEST_PROTOCOL_VERSION

from nasa_mcp import __version__
from nasa_mcp.config import API_KEY_ENV
from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError, UpstreamError
from nasa_mcp.models.core import (
    ApiKeyState,
    ListServicesInput,
    ListServicesOutput,
    PingInput,
    PingOutput,
    ServerInfo,
    ServiceOut,
    UpstreamCheck,
)
from nasa_mcp.providers.base import PROVIDER_IDS
from nasa_mcp.providers.catalog import SERVICES
from nasa_mcp.registry import get_registered_tools, register_tool
from nasa_mcp.tools._common import DEMO_NOTE


def enabled_services(ctx: ToolContext) -> list[str]:
    off = set(ctx.config.services.disabled)
    return [s for s in PROVIDER_IDS if s not in off]


async def check_upstream(ctx: ToolContext) -> list[UpstreamCheck]:
    """One tiny live request per enabled service with a ping URL."""
    out: list[UpstreamCheck] = []
    for sid in enabled_services(ctx):
        svc = SERVICES[sid]
        if not svc.ping_url:
            continue
        started = time.monotonic()
        try:
            await ctx.deps.client.get(
                sid, svc.ping_url, params=dict(svc.ping_params), stats=ctx.stats
            )
            status, ok = "ok", True
        except UpstreamError as exc:
            status, ok = f"{exc.kind}:{exc.status or ''}".rstrip(":"), False
        except ToolError as exc:  # pragma: no cover - defensive
            status, ok = exc.code, False
        out.append(
            UpstreamCheck(
                service=sid,
                ok=ok,
                latency_ms=round((time.monotonic() - started) * 1000, 1),
                status=status,
            )
        )
    return out


@register_tool(
    "nasa_ping",
    title="Ping nasa-mcp",
    description=(
        "Report the nasa-mcp version, MCP protocol version, transport, whether a personal "
        "api.nasa.gov key or DEMO_KEY is in use (never the key itself) and the remaining hourly "
        "quota. With check_upstream=true it makes one tiny live request per service and reports "
        "latency. Next: call nasa_list_services to see every service and its tools."
    ),
    input_model=PingInput,
    output_model=PingOutput,
    surface="core",
    endpoints=[],
)
async def nasa_ping(args: PingInput, ctx: ToolContext) -> PingOutput:
    upstream = await check_upstream(ctx) if args.check_upstream else None
    mode = ctx.deps.key_mode
    notes = [DEMO_NOTE] if mode == "demo" else []
    if mode == "personal":
        notes.append("A personal api.nasa.gov key is configured (value never shown).")
    return PingOutput(
        server=ServerInfo(
            name="nasa-mcp",
            version=__version__,
            protocol_version=LATEST_PROTOCOL_VERSION,
            transport=ctx.transport,
        ),
        api_key=ApiKeyState(
            mode=mode, env_var=API_KEY_ENV, rate_limit=dict(ctx.stats.rate_limit) or None
        ),
        services=enabled_services(ctx),
        upstream=upstream,
        notes=notes,
        next_steps=["nasa_list_services()", "nasa_apod_get()"],
    )


@register_tool(
    "nasa_list_services",
    title="List NASA services and tools",
    description=(
        "List every NASA service nasa-mcp reaches (APOD, NeoWs, DONKI, EPIC, InSight, "
        "TechTransfer, Trek, GIBS, EONET, Image Library, JPL SSD, Exoplanet Archive, OSDR, "
        "SSCWeb, TechPort, TLE) with its hosts, whether it uses the api.nasa.gov key, docs URL, "
        "citation, caveats and tool names. No network call. "
        "Next: call one of the listed tools."
    ),
    input_model=ListServicesInput,
    output_model=ListServicesOutput,
    surface="core",
    endpoints=[],
)
async def nasa_list_services(args: ListServicesInput, ctx: ToolContext) -> ListServicesOutput:
    ids = list(PROVIDER_IDS)
    if args.service is not None:
        if args.service not in SERVICES:
            raise ToolError(
                "invalid_argument",
                f"Unknown service {args.service!r}.",
                details={"reason": "unknown_service", "valid": ids},
            )
        ids = [args.service]
    off = set(ctx.config.services.disabled)
    tools = get_registered_tools(transport=ctx.transport)
    services = []
    for sid in ids:
        svc = SERVICES[sid]
        services.append(
            ServiceOut(
                id=sid,
                name=svc.name,
                summary=svc.summary,
                operator=svc.operator,
                hosts=sorted(svc.hosts),
                uses_api_key=svc.uses_api_key,
                docs_url=svc.docs_url,
                citation=svc.citation,
                tools=[t.name for t in tools if t.surface == sid],
                caveats=list(svc.result_notes),
                enabled=sid not in off,
            )
        )
    return ListServicesOutput(
        services=services,
        notes=[
            "Services marked uses_api_key share one api.nasa.gov hourly quota.",
            "Image and map tools return URLs; fetch them with your own client if needed.",
        ],
        next_steps=["nasa_apod_get()", "nasa_neo_feed()", "nasa_donki_events(event_type='FLR')"],
    )
