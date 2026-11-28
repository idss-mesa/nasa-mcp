# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Helpers shared by tool modules: the ``source`` block, service notes and value coercion."""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING, Any

from nasa_mcp.errors import ToolError
from nasa_mcp.models.common import Source
from nasa_mcp.providers.catalog import SERVICES

if TYPE_CHECKING:
    from nasa_mcp.context import ToolContext

DEMO_NOTE = (
    "Using DEMO_KEY (documented 30 requests/hour and 50/day per IP; observed 10/hour); the "
    "operator can set NASA_MCP_NASA__API_KEY for 1,000 requests/hour."
)


def source(ctx: ToolContext, service: str, *, derived: list[str] | None = None) -> Source:
    """The ``source`` block: redacted endpoints, the answering service and its citation."""
    stats = ctx.stats
    return Source(
        endpoints=list(stats.endpoints),
        via=",".join(stats.providers) or service,
        cached=stats.requests == 0 and stats.cache_hits > 0,
        derived=list(derived or []),
        citation=SERVICES[service].citation,
    )


def notes(ctx: ToolContext, service: str, *extra: str) -> list[str]:
    """Service caveats, the DEMO_KEY warning when it applies, then ``extra``."""
    svc = SERVICES[service]
    out = list(svc.result_notes)
    if svc.uses_api_key and ctx.deps.key_mode == "demo":
        out.append(DEMO_NOTE)
    out.extend(e for e in extra if e)
    return out


def parse_date(value: str | None, field: str) -> dt.date | None:
    if value is None:
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise ToolError(
            "invalid_argument",
            f"{field} must be a valid date (YYYY-MM-DD).",
            details={"field": field},
        ) from None


def date_window(
    ctx: ToolContext,
    start: str | None,
    end: str | None,
    *,
    default_days: int,
    max_days: int | None = None,
    start_field: str = "start_date",
    end_field: str = "end_date",
) -> tuple[dt.date, dt.date]:
    """Resolve an inclusive ``(start, end)`` window; defaults end at "today" (UTC)."""
    today = ctx.deps.today()
    s = parse_date(start, start_field)
    e = parse_date(end, end_field)
    if s is None and e is None:
        e = today
        s = today - dt.timedelta(days=default_days - 1)
    elif s is None:
        assert e is not None  # noqa: S101 - narrowed above
        s = e - dt.timedelta(days=default_days - 1)
    elif e is None:
        e = min(today, s + dt.timedelta(days=default_days - 1))
        e = max(e, s)
    if e < s:
        raise ToolError(
            "invalid_argument",
            f"{end_field} must not be before {start_field}.",
            details={start_field: s.isoformat(), end_field: e.isoformat()},
        )
    if max_days is not None and (e - s).days + 1 > max_days:
        raise ToolError(
            "query_too_large",
            f"The window spans {(e - s).days + 1} days; this tool allows at most {max_days}.",
            details={"maxDays": max_days, start_field: s.isoformat(), end_field: e.isoformat()},
            hint="Split the period into shorter windows.",
        )
    return s, e


def to_float(value: Any) -> float | None:
    """Coerce numeric strings (JPL returns numbers as strings); blanks become ``None``."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def to_int(value: Any) -> int | None:
    f = to_float(value)
    return int(f) if f is not None else None


def page_slice(items: list[Any], offset: int, limit: int) -> tuple[list[Any], bool]:
    """``items[offset:offset+limit]`` and whether more remain."""
    return items[offset : offset + limit], len(items) > offset + limit
