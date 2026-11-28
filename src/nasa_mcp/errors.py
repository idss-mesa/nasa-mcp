# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Error vocabulary (DESIGN.md §4.0, §8; daymet-mcp's 14 codes, unchanged).

Tool failures are tool results (``isError=true``) whose text content is the compact JSON
``{"error": {code, message, details, hint?}}``; they carry no ``structuredContent``, because
that must match the tool's success-shaped ``outputSchema``. Only protocol faults become JSON-RPC
errors. Specifics go in ``details.reason``; multi-provider errors carry
``details.provider``. Messages and details never carry request headers or credential values.
"""

from __future__ import annotations

from typing import Any, Literal, get_args

ErrorCode = Literal[
    "invalid_argument",
    "not_found",
    "auth_required",
    "upstream_forbidden",
    "rate_limited",
    "upstream_error",
    "upstream_unavailable",
    "feature_unavailable",
    "not_available_in_http_mode",
    "query_too_large",
    "result_too_large",
    "download_limit_exceeded",
    "unknown_tool",
    "internal_error",
]
ERROR_CODES: tuple[str, ...] = get_args(ErrorCode)


class ToolError(Exception):
    """A failure reported to the caller as an ``isError`` tool result."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        details: dict[str, Any] | None = None,
        hint: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code: ErrorCode = code
        self.message = message
        self.details: dict[str, Any] = dict(details or {})
        self.hint = hint

    def to_payload(self) -> dict[str, Any]:
        err: dict[str, Any] = {"code": self.code, "message": self.message, "details": self.details}
        if self.hint:
            err["hint"] = self.hint
        return {"error": err}


UpstreamKind = Literal["status", "transport", "timeout", "drift", "parse", "host"]


class UpstreamError(Exception):
    """Raised by the upstream client and providers; mapped by :func:`map_upstream`."""

    def __init__(
        self,
        kind: UpstreamKind,
        message: str,
        *,
        provider: str | None = None,
        status: int | None = None,
        host: str | None = None,
        retry_after_s: float | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.kind: UpstreamKind = kind
        self.message = message
        self.provider = provider
        self.status = status
        self.host = host
        self.retry_after_s = retry_after_s
        self.details: dict[str, Any] = dict(details or {})


def map_upstream(exc: UpstreamError) -> ToolError:
    """Map an upstream failure onto the error vocabulary."""
    details: dict[str, Any] = {"provider": exc.provider, "host": exc.host, **exc.details}
    if exc.status is not None:
        details["status"] = exc.status
    who = exc.provider or "the upstream service"
    if exc.kind == "drift":
        return ToolError(
            "upstream_error",
            f"{who} returned something other than what was requested: {exc.message}",
            details={**details, "reason": "drift"},
            hint="This guards against silent upstream changes; report it if it persists.",
        )
    if exc.kind == "parse":
        return ToolError(
            "upstream_error",
            f"Could not parse the {who} response: {exc.message}",
            details={**details, "reason": "unparseable"},
        )
    if exc.kind == "host":
        return ToolError(
            "upstream_error", exc.message, details={**details, "reason": "redirect_not_allowed"}
        )
    if exc.kind in ("transport", "timeout"):
        return ToolError(
            "upstream_unavailable",
            f"{who} could not be reached: {exc.message}",
            details={**details, "reason": exc.kind},
            hint="Retry later; the upstream service may be down.",
        )
    status = exc.status or 0
    # api.nasa.gov (api.data.gov / api-umbrella) answers 403 API_KEY_INVALID / API_KEY_MISSING.
    if status == 401 or (status == 403 and "API_KEY" in exc.message):
        return ToolError(
            "auth_required",
            f"{who} rejected the API key.",
            details={**details, "reason": "token_rejected"},
            hint="Check NASA_MCP_NASA__API_KEY (see nasa_ping); keys are issued at api.nasa.gov.",
        )
    if status == 403:
        return ToolError(
            "upstream_forbidden",
            f"{who} refused access (HTTP 403).",
            details={**details, "reason": "forbidden"},
        )
    if status == 429:
        return ToolError(
            "rate_limited",
            f"{who} is rate limiting requests.",
            details={**details, "retryAfterS": exc.retry_after_s},
            hint="Wait and retry. DEMO_KEY allows about 10 requests/hour; set a personal key.",
        )
    if status >= 500:
        return ToolError(
            "upstream_unavailable",
            f"{who} returned HTTP {status}.",
            details={**details, "reason": "server_error"},
        )
    return ToolError(
        "upstream_error",
        f"{who} returned HTTP {status}: {exc.message[:200]}",
        details=details,
    )
