# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""The MCP adapter — the only module that imports the MCP SDK server API.

Targets the MCP 2026-07-28 stateless core via the low-level ``mcp.server.Server`` with
constructor callbacks (SDK 2.x). Adapted from idss-mesa/neon-mcp ``server.py`` (MIT):

* ``tools/list`` is sorted, fixed per transport, public cache hint; every schema declares
  JSON Schema 2020-12;
* ``tools/call`` returns compact JSON as text *and* ``structuredContent`` plus
  ``io.nasa-mcp/upstream`` result ``_meta`` (the SDK adds ``serverInfo``); an error
  result (``isError``) carries its ``{"error": ...}`` JSON as text only, never as
  ``structuredContent``, which must match the success-shaped ``outputSchema``.
"""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any, Literal

import structlog
from mcp import types as t

from nasa_mcp import __version__
from nasa_mcp.config import Config
from nasa_mcp.context import ToolContext, UpstreamStats, current_request_id
from nasa_mcp.errors import ToolError
from nasa_mcp.logging import register_secret
from nasa_mcp.providers.base import DEMO_KEY
from nasa_mcp.registry import ToolSpec, get_registered_tools, get_tool, invoke

if TYPE_CHECKING:
    import httpx
    from mcp.server import Server

    from nasa_mcp.providers.deps import Deps, KeyMode
    from nasa_mcp.upstream.client import UpstreamClient

JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
TOOLS_LIST_TTL_MS = 300_000
RESOURCES_LIST_TTL_MS = 3_600_000
PROMPTS_LIST_TTL_MS = 86_400_000
DISCOVER_TTL_MS = 300_000

META_SURFACE = "io.nasa-mcp/surface"
META_ENDPOINTS = "io.nasa-mcp/endpoints"
META_PROVIDERS = "io.nasa-mcp/providers"
META_USES_API_KEY = "io.nasa-mcp/usesApiKey"
META_UPSTREAM = "io.nasa-mcp/upstream"

SERVER_DESCRIPTION = (
    "NASA open data APIs: APOD, near-Earth objects, space weather (DONKI), EPIC Earth imagery, "
    "EONET natural events, the Image and Video Library, JPL small-body data, the Exoplanet "
    "Archive, GIBS and Trek map tiles, OSDR, SSCWeb, TechPort, TechTransfer and TLEs."
)

log = structlog.get_logger("nasa_mcp.server")


@dataclass
class CallOutcome:
    payload: dict[str, Any]
    is_error: bool
    stats: UpstreamStats


def dumps(payload: Any) -> str:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False)


def compact_schema(schema: Any, keywords: tuple[str, ...]) -> Any:
    """Drop string-valued annotation keywords (a property *named* ``title`` survives)."""
    if isinstance(schema, dict):
        return {
            k: compact_schema(v, keywords)
            for k, v in schema.items()
            if not (k in keywords and isinstance(v, str))
        }
    if isinstance(schema, list):
        return [compact_schema(v, keywords) for v in schema]
    return schema


class NasaServer:
    """Process-wide server object; one per transport deployment."""

    def __init__(
        self,
        config: Config,
        *,
        transport: Literal["stdio", "http"],
        client: UpstreamClient,
        deps: Deps,
    ) -> None:
        self.config = config
        self.transport: Literal["stdio", "http"] = transport
        self.client = client
        self.deps = deps
        self.readiness: Literal["ready", "warming", "degraded"] = "ready"

    @property
    def tools(self) -> list[ToolSpec]:
        return get_registered_tools(
            transport=self.transport, disabled=self.config.services.disabled
        )

    @staticmethod
    def input_schema(spec: ToolSpec) -> dict[str, Any]:
        raw = spec.input_model.model_json_schema(by_alias=True, mode="validation")
        schema: dict[str, Any] = dict(compact_schema(raw, ("title",)))
        schema["$schema"] = JSON_SCHEMA_DIALECT
        return schema

    @staticmethod
    def output_schema(spec: ToolSpec) -> dict[str, Any]:
        raw = spec.output_model.model_json_schema(by_alias=True, mode="serialization")
        schema: dict[str, Any] = dict(compact_schema(raw, ("title", "description")))
        schema["$schema"] = JSON_SCHEMA_DIALECT
        return schema

    def tool_definitions(self) -> list[t.Tool]:
        out: list[t.Tool] = []
        for spec in self.tools:
            meta: dict[str, Any] = {
                META_SURFACE: spec.surface,
                META_ENDPOINTS: list(spec.endpoints),
                META_USES_API_KEY: spec.uses_api_key,
                META_PROVIDERS: [] if spec.surface == "core" else [spec.surface],
            }
            out.append(
                t.Tool(
                    name=spec.name,
                    title=spec.title,
                    description=spec.description,
                    input_schema=self.input_schema(spec),
                    output_schema=self.output_schema(spec),
                    annotations=t.ToolAnnotations(
                        title=spec.title,
                        read_only_hint=spec.read_only,
                        destructive_hint=spec.destructive,
                        idempotent_hint=spec.idempotent,
                        open_world_hint=spec.open_world,
                    ),
                    meta=meta,
                )
            )
        return out

    def tool_context(self, name: str, stats: UpstreamStats, request_id: str | None) -> ToolContext:
        return ToolContext(
            config=self.config,
            deps=self.deps,
            transport=self.transport,
            tool_name=name,
            stats=stats,
            request_id=request_id,
        )

    async def call(
        self, name: str, args: Mapping[str, Any] | None = None, *, request_id: str | None = None
    ) -> CallOutcome:
        """Run one tool call in-process (the adapter, resources, tests and ``--check``)."""
        stats = UpstreamStats()
        started = time.monotonic()
        request_id = request_id or current_request_id.get() or uuid.uuid4().hex[:16]
        try:
            spec = get_tool(name)
        except KeyError:
            err = ToolError(
                "unknown_tool",
                f"No tool named {name!r}.",
                details={"name": name, "available": [s.name for s in self.tools]},
            )
            return CallOutcome(err.to_payload(), True, stats)
        try:
            payload = await invoke(spec, args, self.tool_context(name, stats, request_id))
            outcome = CallOutcome(payload, False, stats)
        except ToolError as exc:
            outcome = CallOutcome(exc.to_payload(), True, stats)
        except Exception:
            log.exception("tool.crash", tool=name, request_id=request_id)
            err = ToolError(
                "internal_error",
                "The tool failed unexpectedly; the error was logged on the server.",
                details={"correlationId": request_id},
            )
            outcome = CallOutcome(err.to_payload(), True, stats)
        log.info(
            "tool.call",
            tool=name,
            ms=round((time.monotonic() - started) * 1000, 1),
            ok=not outcome.is_error,
            code=(outcome.payload.get("error") or {}).get("code") if outcome.is_error else None,
            result_bytes=len(dumps(outcome.payload)),
            upstream_requests=stats.requests,
            cache_hits=stats.cache_hits,
            providers=stats.providers,
            request_id=request_id,
        )
        return outcome

    # ------------------------------------------------------------------ MCP

    def build_mcp_server(self) -> Server[Any]:
        from mcp.server import Server
        from mcp.server.caching import CacheHint
        from mcp.shared.exceptions import MCPError

        from nasa_mcp import prompts as prompt_mod
        from nasa_mcp import resources as resource_mod
        from nasa_mcp.instructions import SERVER_INSTRUCTIONS

        async def _on_list_tools(_ctx: Any, _params: Any = None) -> t.ListToolsResult:
            return t.ListToolsResult(tools=self.tool_definitions())

        async def _on_call_tool(ctx: Any, params: t.CallToolRequestParams) -> t.CallToolResult:
            rid = current_request_id.get() or (
                str(ctx.request_id) if getattr(ctx, "request_id", None) is not None else None
            )
            outcome = await self.call(params.name, params.arguments, request_id=rid)
            # An error result carries its JSON only as text: structuredContent must match the
            # tool's outputSchema, which describes the success shape, and clients such as the
            # TypeScript SDK (1.32.2) reject a non-matching one even when isError is set.
            return t.CallToolResult(
                content=[t.TextContent(type="text", text=dumps(outcome.payload))],
                structured_content=None if outcome.is_error else outcome.payload,
                is_error=outcome.is_error,
                meta={META_UPSTREAM: outcome.stats.as_meta()},
            )

        async def _on_list_resources(_ctx: Any, _params: Any = None) -> t.ListResourcesResult:
            return t.ListResourcesResult(resources=resource_mod.list_resources())

        async def _on_list_resource_templates(
            _ctx: Any, _params: Any = None
        ) -> t.ListResourceTemplatesResult:
            return t.ListResourceTemplatesResult(
                resource_templates=resource_mod.list_resource_templates()
            )

        async def _on_read_resource(
            _ctx: Any, params: t.ReadResourceRequestParams
        ) -> t.ReadResourceResult:
            uri = str(params.uri)
            try:
                content = await resource_mod.read_resource(uri, self)
            except ToolError as exc:
                data: dict[str, Any] = {"code": exc.code}
                for key in ("didYouMean", "uri", "reason"):
                    if key in exc.details:
                        data[key] = exc.details[key]
                raise MCPError(t.INVALID_PARAMS, exc.message, data=data) from None
            return t.ReadResourceResult(
                contents=[
                    t.TextResourceContents(uri=uri, text=content.text, mime_type=content.mime_type)
                ],
                ttl_ms=content.ttl_ms,
                cache_scope="public",
            )

        async def _on_list_prompts(_ctx: Any, _params: Any = None) -> t.ListPromptsResult:
            return t.ListPromptsResult(prompts=prompt_mod.list_prompts())

        async def _on_get_prompt(_ctx: Any, params: t.GetPromptRequestParams) -> t.GetPromptResult:
            try:
                return prompt_mod.get_prompt(params.name, params.arguments)
            except ToolError as exc:
                raise MCPError(t.INVALID_PARAMS, exc.message, data={"code": exc.code}) from None

        instructions = SERVER_INSTRUCTIONS
        if self.config.server.instructions_extra:
            instructions += "\n\n" + self.config.server.instructions_extra
        return Server(
            "nasa-mcp",
            version=__version__,
            title="NASA open data",
            description=SERVER_DESCRIPTION,
            instructions=instructions,
            cache_hints={
                "tools/list": CacheHint(ttl_ms=TOOLS_LIST_TTL_MS, scope="public"),
                "resources/list": CacheHint(ttl_ms=RESOURCES_LIST_TTL_MS, scope="public"),
                "resources/templates/list": CacheHint(ttl_ms=RESOURCES_LIST_TTL_MS, scope="public"),
                "resources/read": CacheHint(ttl_ms=RESOURCES_LIST_TTL_MS, scope="public"),
                "prompts/list": CacheHint(ttl_ms=PROMPTS_LIST_TTL_MS, scope="public"),
                "server/discover": CacheHint(ttl_ms=DISCOVER_TTL_MS, scope="public"),
            },
            on_list_tools=_on_list_tools,
            on_call_tool=_on_call_tool,
            on_list_resources=_on_list_resources,
            on_list_resource_templates=_on_list_resource_templates,
            on_read_resource=_on_read_resource,
            on_list_prompts=_on_list_prompts,
            on_get_prompt=_on_get_prompt,
        )

    async def prewarm(self) -> bool:
        """Nothing to load at start-up (catalogs are fetched lazily and cached)."""
        return True

    async def serve(self) -> None:
        if self.transport == "stdio":
            from nasa_mcp.transport.stdio import serve_stdio

            await serve_stdio(self)
        else:
            from nasa_mcp.transport.streamable_http import serve_http

            await serve_http(self)

    async def aclose(self) -> None:
        await self.client.aclose()


def resolve_key(config: Config, mode: Literal["stdio", "http"]) -> tuple[str | None, KeyMode]:
    """The key the client attaches, and whether it is the operator's or DEMO_KEY (§8)."""
    key = config.api_key()
    if key and (mode == "stdio" or config.nasa.allow_key_in_http_mode):
        return key, "personal"
    if config.nasa.demo_key_fallback:
        return DEMO_KEY, "demo"
    return None, "none"


def create_server(
    config: Config,
    *,
    transport: Literal["stdio", "http"] | None = None,
    http_transport: httpx.AsyncBaseTransport | None = None,
    sleep: Callable[[float], Awaitable[None]] | None = None,
    today: Callable[[], date] | None = None,
) -> NasaServer:
    """Wire caches, limiter, client and deps; import every tool module."""
    from nasa_mcp import tools as _tools  # noqa: F401  (registration side effect)
    from nasa_mcp.providers.catalog import SERVICES
    from nasa_mcp.providers.deps import Deps, utc_today
    from nasa_mcp.upstream.cache import TTLCache
    from nasa_mcp.upstream.client import TokenPlacement, UpstreamClient
    from nasa_mcp.upstream.ratelimit import Policy, RateLimiter

    mode: Literal["stdio", "http"] = transport or config.server.transport
    register_secret(config.api_key())
    key, key_mode = resolve_key(config, mode)
    tokens: dict[str, tuple[str, TokenPlacement]] = {}
    if key:
        for svc in SERVICES.values():
            if svc.key_hosts:
                tokens[svc.id] = (key, TokenPlacement("api_key", svc.key_hosts))
    rate = config.rate
    policies: dict[str, Policy] = {}
    for svc in SERVICES.values():
        override = rate.overrides.get(svc.id)
        policies[svc.id] = (
            Policy(override.rps, override.concurrency)
            if override
            else Policy(svc.rps, svc.concurrency)
        )
    client = UpstreamClient(
        limiter=RateLimiter(
            sleep=sleep,
            policies=policies,
            default=Policy(rate.default.rps, rate.default.concurrency),
        ),
        transport=http_transport,
        sleep=sleep,
        tokens=tokens,
        provider_hosts={svc.id: svc.hosts for svc in SERVICES.values()},
    )
    cc = config.cache
    disk = cc.disk_dir

    def cache(ttl: int) -> TTLCache:
        return TTLCache(
            max_entries=cc.max_entries,
            ttl_s=ttl,
            stale_if_error_s=cc.stale_if_error_s,
            disk_dir=disk,
        )

    deps = Deps(
        client=client,
        config=config,
        caches={
            "default": cache(cc.ttl_s.default),
            "static": cache(cc.ttl_s.static),
            "archive": cache(cc.ttl_s.archive),
        },
        key_mode=key_mode,
        today=today or utc_today,
    )
    return NasaServer(config, transport=mode, client=client, deps=deps)


def run(config: Config, transport: str | None = None) -> None:
    import anyio

    mode: Literal["stdio", "http"] = (
        "http" if (transport or config.server.transport) == "http" else "stdio"
    )
    server = create_server(config, transport=mode)
    anyio.run(server.serve)
