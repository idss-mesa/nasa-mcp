# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Hermetic upstream: an ``httpx.MockTransport`` that replays recorded fixtures.

Every request is recorded in ``router.calls``; a request with no fixture is recorded in
``router.unexpected`` (the ``router`` pytest fixture fails the test on any).

Keys are ``METHOD host/path?sorted-query``; secret-looking query parameters (``token``...)
are dropped from keys, and a POST key ends with ``#`` + a hash of its canonical JSON body.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit

import httpx

FIXTURES = Path(__file__).parent / "fixtures"
TEST_TOKEN = "nasa-test-key-0123456789abcdef"
#: ``key`` is not secret here: Trek uses it as its search parameter.
SECRET_PARAMS = {"token", "api_key", "apikey", "access_token"}


def body_hash(content: bytes) -> str:
    try:
        canonical = json.dumps(json.loads(content), sort_keys=True, separators=(",", ":"))
    except ValueError:
        canonical = content.decode("utf-8", "replace")
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def normalise(key: str) -> str:
    method, rest = key.split(" ", 1)
    rest, _, fragment = rest.partition("#")
    parts = urlsplit("https://" + rest)
    pairs = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() not in SECRET_PARAMS
    ]
    query = urlencode(sorted(pairs))
    base = f"{method} {parts.hostname}{parts.path}"
    out = f"{base}?{query}" if query else base
    return f"{out}#{fragment}" if fragment else out


def request_key(request: httpx.Request) -> str:
    key = f"{request.method} {request.url.host}{request.url.raw_path.decode()}"
    if request.method == "POST":
        key += "#" + body_hash(request.content)
    return normalise(key)


@dataclass
class Call:
    method: str
    url: str
    key: str
    headers: dict[str, str]
    content: bytes


@dataclass
class Route:
    status: int
    headers: dict[str, str]
    content: bytes


def load_route(entry: dict[str, Any]) -> Route:
    path = FIXTURES / entry["file"]
    stored = json.loads(path.read_text(encoding="utf-8"))
    if "json" in stored:
        body = json.dumps(stored["json"]).encode()
        headers = {"content-type": "application/json", **stored.get("headers", {})}
    else:
        body = str(stored.get("text", "")).encode()
        headers = dict(stored.get("headers", {}))
    return Route(stored["status"], headers, body)


class FixtureRouter:
    def __init__(self) -> None:
        self.routes: dict[str, Route] = {}
        self.calls: list[Call] = []
        self.unexpected: list[str] = []
        self.overrides: dict[str, list[Route]] = {}
        manifest = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
        for entry in manifest["fixtures"]:
            self.routes[normalise(entry["key"])] = load_route(entry)
        self.transport = httpx.MockTransport(self._handle)

    def add(
        self,
        key: str,
        status: int = 200,
        *,
        json_body: Any = None,
        text: str = "",
        headers: dict[str, str] | None = None,
        times: int = 1,
    ) -> None:
        """Queue ``times`` one-shot responses for ``key`` (used before the recorded route)."""
        body = json.dumps(json_body).encode() if json_body is not None else text.encode()
        h = {"content-type": "application/json"} if json_body is not None else {}
        h.update(headers or {})
        self.overrides.setdefault(normalise(key), []).extend([Route(status, h, body)] * times)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        key = request_key(request)
        self.calls.append(
            Call(request.method, str(request.url), key, dict(request.headers), request.content)
        )
        queued = self.overrides.get(key)
        if queued:
            r = queued.pop(0)
            return httpx.Response(r.status, headers=r.headers, content=r.content)
        route = self.routes.get(key)
        if route is None:
            self.unexpected.append(key)
            return httpx.Response(418, text="no fixture")
        return httpx.Response(route.status, headers=route.headers, content=route.content)

    def count(self, fragment: str) -> int:
        return sum(1 for c in self.calls if fragment in c.key)


def fixture_body(name_prefix: str) -> Any:
    """The stored body (``json`` or ``text``) of the first fixture whose file starts so."""
    for path in sorted(FIXTURES.rglob(f"{name_prefix}_*.json")):
        stored = json.loads(path.read_text(encoding="utf-8"))
        return stored.get("json", stored.get("text"))
    raise FileNotFoundError(name_prefix)
