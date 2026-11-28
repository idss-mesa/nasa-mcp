# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""The tool registry: declaration, validation, invocation and the size budget.

Adapted from idss-mesa/neon-mcp ``registry.py`` (MIT); MRTR/elicitation removed (DESIGN.md §2) and
the budget trims the time axis from the tail (DESIGN.md §4.0).
"""

from __future__ import annotations

import json
import re
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import anyio
from pydantic import ValidationError

from nasa_mcp.errors import ToolError, UpstreamError, map_upstream
from nasa_mcp.logging import mask
from nasa_mcp.models.common import NasaInput, ToolResultBase
from nasa_mcp.providers.base import PROVIDER_IDS

if TYPE_CHECKING:
    from nasa_mcp.context import ToolContext, UpstreamStats

#: A tool's surface is ``core`` or the id of the service it calls.
SURFACES: tuple[str, ...] = ("core", *PROVIDER_IDS)
ToolHandler = Callable[[Any, "ToolContext"], Awaitable[ToolResultBase]]

NAME_RE = re.compile(r"^nasa_[a-z_]+$")
NEXT_SENTENCE_RE = re.compile(r"(?:^|[.!?)]\s+)Next: [^\n]+$")
MAX_DESCRIPTION_CHARS = 600


@dataclass(frozen=True)
class ToolSpec:
    name: str
    title: str
    description: str
    handler: ToolHandler
    input_model: type[NasaInput]
    output_model: type[ToolResultBase]
    surface: str
    endpoints: tuple[str, ...]
    transports: frozenset[str]
    uses_api_key: bool
    read_only: bool
    destructive: bool
    idempotent: bool
    open_world: bool


_REGISTRY: dict[str, ToolSpec] = {}


def register_tool(
    name: str,
    *,
    title: str,
    description: str,
    input_model: type[NasaInput],
    output_model: type[ToolResultBase],
    surface: str,
    endpoints: Sequence[str],
    transports: Iterable[str] = ("stdio", "http"),
    uses_api_key: bool = False,
    read_only: bool = True,
    destructive: bool = False,
    idempotent: bool = True,
    open_world: bool = True,
) -> Callable[[ToolHandler], ToolHandler]:
    """Decorator adding a tool to the registry; validates the declaration."""
    if not NAME_RE.match(name):
        raise ValueError(f"tool name {name!r} must match {NAME_RE.pattern}")
    description = " ".join(description.split())
    if len(description) > MAX_DESCRIPTION_CHARS:
        raise ValueError(f"{name}: description is {len(description)} chars (max 600)")
    if not NEXT_SENTENCE_RE.search(description):
        raise ValueError(f"{name}: description must end with a sentence starting 'Next:'")
    if not (isinstance(input_model, type) and issubclass(input_model, NasaInput)):
        raise TypeError(f"{name}: input_model must subclass NasaInput")
    if not (isinstance(output_model, type) and issubclass(output_model, ToolResultBase)):
        raise TypeError(f"{name}: output_model must subclass ToolResultBase")
    if surface not in SURFACES:
        raise ValueError(f"{name}: unknown surface {surface!r}")

    def decorator(handler: ToolHandler) -> ToolHandler:
        if name in _REGISTRY:
            raise ValueError(f"Tool {name!r} already registered")
        _REGISTRY[name] = ToolSpec(
            name=name,
            title=title,
            description=description,
            handler=handler,
            input_model=input_model,
            output_model=output_model,
            surface=surface,
            endpoints=tuple(endpoints),
            transports=frozenset(transports),
            uses_api_key=uses_api_key,
            read_only=read_only,
            destructive=destructive,
            idempotent=idempotent,
            open_world=open_world,
        )
        return handler

    return decorator


def get_registered_tools(
    *, transport: str | None = None, disabled: Iterable[str] = ()
) -> list[ToolSpec]:
    specs = sorted(_REGISTRY.values(), key=lambda s: s.name)
    if transport is not None:
        specs = [s for s in specs if transport in s.transports]
    off = set(disabled)
    if off:
        specs = [s for s in specs if s.surface not in off]
    return specs


def get_tool(name: str) -> ToolSpec:
    return _REGISTRY[name]


def unregister_tool(name: str) -> None:
    _REGISTRY.pop(name, None)


# ---------------------------------------------------------------------------
# Invocation
# ---------------------------------------------------------------------------


def format_validation_error(exc: ValidationError, spec: ToolSpec) -> ToolError:
    errors = exc.errors(include_url=False, include_input=False)
    first = errors[0] if errors else {"loc": (), "msg": str(exc), "type": "value_error"}
    loc = ".".join(str(p) for p in first.get("loc", ())) or "arguments"
    valid = sorted(spec.input_model.model_fields)
    if first.get("type") == "extra_forbidden":
        message = f"Unknown argument {loc!r} for {spec.name}. Valid arguments: {', '.join(valid)}."
    else:
        message = f"Invalid argument {loc!r} for {spec.name}: {first.get('msg')}"
    return ToolError(
        "invalid_argument",
        message,
        details={
            "tool": spec.name,
            "validArguments": valid,
            "errors": [
                {
                    "loc": [str(p) for p in e.get("loc", ())],
                    "msg": e.get("msg"),
                    "type": e.get("type"),
                }
                for e in errors[:10]
            ],
        },
    )


def default_source(stats: UpstreamStats) -> dict[str, Any]:
    """``source`` when a tool does not set one: endpoints and the providers that answered."""
    providers = stats.providers
    return {
        "endpoints": list(stats.endpoints),
        "via": ",".join(providers) if providers else "local",
        "cached": stats.requests == 0 and stats.cache_hits > 0,
        "derived": [],
    }


async def invoke(
    spec: ToolSpec, raw_args: Mapping[str, Any] | None, ctx: ToolContext
) -> dict[str, Any]:
    """Validate, run (under the per-tool timeout) and shape one call."""
    if spec.surface in ctx.config.services.disabled:
        raise ToolError(
            "feature_unavailable",
            f"{spec.name} belongs to the disabled service {spec.surface!r}.",
            details={"tool": spec.name, "service": spec.surface, "reason": "service_disabled"},
            hint="The operator disabled this service (services.disabled).",
        )
    if spec.name not in {s.name for s in get_registered_tools(transport=ctx.transport)}:
        raise ToolError(
            "not_available_in_http_mode",
            f"{spec.name} is offered only over stdio.",
            details={"tool": spec.name, "transport": ctx.transport},
            hint="Run the server locally over stdio.",
        )
    try:
        args = spec.input_model.model_validate(dict(raw_args or {}))
    except ValidationError as exc:
        raise format_validation_error(exc, spec) from None
    timeout = ctx.config.limits.tool_timeout_s
    try:
        with anyio.fail_after(timeout):
            result = await spec.handler(args, ctx)
    except UpstreamError as exc:
        err = map_upstream(exc)
        err.details = mask(err.details)
        err.message = mask(err.message)
        raise err from None
    except TimeoutError:
        raise ToolError(
            "upstream_unavailable",
            f"The call did not finish within {timeout:g} s.",
            details={"reason": "timeout", "limitS": timeout},
            hint="Narrow the request (shorter date range, smaller limit).",
        ) from None
    if not isinstance(result, spec.output_model):
        raise ToolError("internal_error", f"{spec.name} returned {type(result).__name__}.")
    payload = result.model_dump(by_alias=True, exclude_none=True, mode="json")
    if "source" not in payload:
        payload["source"] = default_source(ctx.stats)
    limits = ctx.config.limits
    payload = fit_to_budget(payload, spec.output_model, limits.max_result_bytes)
    size = json_size(payload)
    if size > limits.hard_max_result_bytes:
        raise ToolError(
            "result_too_large",
            f"The result is {size} bytes, above the {limits.hard_max_result_bytes}-byte hard limit.",
            details={"bytes": size, "limit": limits.hard_max_result_bytes},
            hint="Use a smaller limit, a shorter date range or fewer fields.",
        )
    return payload


def json_size(obj: Any) -> int:
    return len(json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def fit_to_budget(
    payload: dict[str, Any], output_model: type[ToolResultBase], max_bytes: int
) -> dict[str, Any]:
    """Trim from the tail until the compact JSON fits ``max_bytes``.

    Models with ``budget_time_axis`` lose time steps; models with ``budget_list`` lose items of
    that list (at least one is kept; the hard cap still applies). Either way ``page`` says
    ``truncated``, ``truncatedReason="budget"`` and ``nextOffset``, and a ``nextSteps`` line
    tells the caller how to continue.
    """
    if json_size(payload) <= max_bytes:
        return payload
    trim: Callable[[dict[str, Any], int], None]
    if output_model.budget_time_axis:
        trim = output_model.trim_time
        total, floor = output_model.time_length(payload), 0
        hint = "or a shorter period"
    elif output_model.budget_list:
        key = output_model.budget_list
        items = payload.get(key)
        if not isinstance(items, list) or len(items) < 2:
            return payload

        def trim(p: dict[str, Any], keep: int) -> None:
            p[key] = p[key][:keep]

        total, floor = len(items), 1
        hint = "or a smaller limit"
    else:
        return payload
    lo, hi = floor, total
    best = floor
    while lo <= hi:
        mid = (lo + hi) // 2
        trial = json.loads(json.dumps(payload))
        trim(trial, mid)
        _mark_trimmed(trial, mid, max_bytes, hint)
        if json_size(trial) <= max_bytes:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    trim(payload, best)
    _mark_trimmed(payload, best, max_bytes, hint)
    return payload


def _mark_trimmed(payload: dict[str, Any], kept: int, max_bytes: int, hint: str) -> None:
    page = payload.get("page")
    next_offset = kept
    if isinstance(page, dict):
        next_offset = int(page.get("offset", 0)) + kept
        page.update(returned=kept, truncated=True, nextOffset=next_offset, truncatedReason="budget")
    steps = payload.setdefault("nextSteps", [])
    note = (
        f"Result trimmed to fit the {max_bytes}-byte budget; call again with "
        f"offset={next_offset}, {hint}."
    )
    if note not in steps:
        steps.insert(0, note)
