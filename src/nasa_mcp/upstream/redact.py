# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""URL and secret redaction (DESIGN.md §8).

Query parameters named like ``token|api_key|apikey|access_token`` and every registered
secret value are masked before a URL reaches logs, ``source.endpoints``, error details,
cache keys or fixture names.
"""

from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from nasa_mcp.logging import mask

SECRET_PARAM_RE = re.compile(r"(?i)^(token|api_?key|access_token|apitoken)$")


def redact_url(url: str) -> str:
    """Mask secret-looking query parameters and registered secret values."""
    parts = urlsplit(url)
    if parts.query:
        pairs = [
            (k, "***" if SECRET_PARAM_RE.match(k) else v)
            for k, v in parse_qsl(parts.query, keep_blank_values=True)
        ]
        url = urlunsplit(parts._replace(query=urlencode(pairs, safe=",:*")))
    result: str = mask(url)
    return result


def token_identity(token: str | None) -> str:
    """A non-reversible identity for cache keys and rate buckets (never the value)."""
    if not token:
        return "anon"
    return "tok:" + hashlib.sha256(token.encode("utf-8")).hexdigest()[:12]


_SECRET_IN_TEXT_RE = re.compile(r"(?i)\b(token|api_?key|access_token|apitoken)=([^&\s\"'<>]+)")


def redact_text(text: str) -> str:
    """Mask ``api_key=...``-style pairs and registered secrets inside free text (bodies)."""
    masked: str = mask(text)
    return _SECRET_IN_TEXT_RE.sub(r"\1=***", masked)
