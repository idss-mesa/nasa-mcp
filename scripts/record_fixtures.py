#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Record (``record``) or verify (``check``) the hermetic test fixtures.

``record`` runs every call in ``tests.helpers.RECORDED_CALLS`` through the real server with a
recording HTTP transport, so each fixture key is exactly what the server sends. Requests go
out with the generic nasa-mcp User-Agent. api.nasa.gov calls carry the key from
``NASA_MCP_NASA__API_KEY`` (or DEMO_KEY); the key is a query parameter that fixture keys drop
and it is registered as a secret, so ``check`` fails if it ever appears in a file.

Large bodies are reduced before the server sees them (each reduction is recorded as the
manifest ``transform``):

* JSON: the largest list anywhere in the document is halved until the file fits 48 KB;
* GIBS WMTS capabilities: reduced to the layers in ``GIBS_KEEP``;
* mars service: the REMS weather feed keeps its newest 60 sols, the Curiosity traverse its last
  features (nearest the rover) and USGS STAC searches their first (newest) items, until each
  file fits 48 KB. The generic halving is quadratic on the traverse's 26k vertex lists.

Existing ``origin: "synthetic"`` entries are kept as they are.

``check`` (CI) verifies: each file <= 64 KB, total <= 2 MB, hosts allow-listed, GET only, no
credential headers, no ``api_key``-like parameters in keys or names, no registered secret in
any file, every manifest entry has a file.

Usage: uv run python scripts/record_fixtures.py record [TOOL_PREFIX] | check

With ``TOOL_PREFIX`` (for example ``nasa_mars_``) only the matching calls are recorded; the other
fixtures are kept as they are.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
FIX = ROOT / "tests" / "fixtures"
MANIFEST = FIX / "manifest.json"
MAX_FILE = 64 * 1024
TARGET_FILE = 48 * 1024
MAX_TOTAL = 2 * 1024 * 1024
KEEP_HEADERS = {"content-type", "location", "retry-after", "x-ratelimit-limit"}
CREDENTIAL_HEADERS = {"authorization", "cookie", "set-cookie", "x-api-key"}
TOKEN_PARAM_RE = re.compile(r"(?i)[?&](token|api_?key|access_token)=")
GIBS_KEEP = (
    "MODIS_Terra_CorrectedReflectance_TrueColor",
    "VIIRS_SNPP_CorrectedReflectance_TrueColor",
    "VIIRS_NOAA20_CorrectedReflectance_TrueColor",
    "BlueMarble_ShadedRelief",
)


def _name_for(key: str) -> str:
    parts = urlsplit("https://" + key.split(" ", 1)[1].split("#")[0])
    path = parts.path.strip("/").replace("/", "_") or "root"
    return re.sub(r"[^A-Za-z0-9]+", "_", f"{path}")[:60].strip("_")


def fixture_file(key: str, status: int) -> Path:
    host = urlsplit("https://" + key.split(" ", 1)[1].split("#")[0]).hostname or "unknown"
    digest = hashlib.sha256(key.encode()).hexdigest()[:10]
    return FIX / host / f"{_name_for(key)}_{status}_{digest}.json"


def _longest_list(node: Any, best: list[Any] | None = None) -> list[Any] | None:
    """The list (with at least 2 items) whose JSON is largest."""

    def size(x: Any) -> int:
        return len(json.dumps(x, indent=1))

    if isinstance(node, list):
        typed_pair = (
            len(node) == 2 and isinstance(node[0], str) and node[0].startswith(("gov.", "java"))
        )  # SSCWeb Jackson [class, value] tags must stay intact
        if len(node) >= 2 and not typed_pair and (best is None or size(node) > size(best)):
            best = node
        for item in node:
            best = _longest_list(item, best)
    elif isinstance(node, dict):
        for value in node.values():
            best = _longest_list(value, best)
    return best


def shrink_json(data: Any) -> tuple[Any, str]:
    size = len(json.dumps(data, indent=1))
    if size <= TARGET_FILE:
        return data, "none"
    before = size
    while size > TARGET_FILE:
        lst = _longest_list(data)
        if lst is None or len(lst) < 2:
            break
        del lst[max(1, len(lst) // 2) :]
        size = len(json.dumps(data, indent=1))
    return data, f"truncated: largest lists halved until {size} B (was {before} B)"


def shrink_gibs(text: str) -> tuple[str, str]:
    head, sep, rest = text.partition("<Contents>")
    if not sep:
        return text, "none"
    body, _, tail = rest.partition("</Contents>")
    layers = re.findall(r"<Layer>.*?</Layer>", body, flags=re.S)
    kept = [
        lyr
        for lyr in layers
        if any(f"<ows:Identifier>{k}</ows:Identifier>" in lyr for k in GIBS_KEEP)
    ]
    sets = re.findall(r"<TileMatrixSet>\s*<ows:Identifier>.*?</TileMatrixSet>", body, flags=re.S)[
        :2
    ]
    out = head + "<Contents>" + "".join(kept) + "".join(sets) + "</Contents>" + tail
    return out, f"subset: kept {len(kept)} of {len(layers)} layers ({', '.join(GIBS_KEEP)})"


def _json_size(data: Any) -> int:
    return len(json.dumps(data, indent=1))


def shrink_mars(key: str, data: Any) -> tuple[Any, str] | None:
    """Targeted reductions for the mars service; ``None`` when the generic rule applies."""
    if not isinstance(data, dict):
        return None
    if "mars.nasa.gov/rss/api/" in key and isinstance(data.get("soles"), list):
        n = len(data["soles"])
        data["soles"] = data["soles"][:60]
        return data, f"truncated: kept the newest 60 of {n} soles"
    if "MSL_traverse.json" in key and isinstance(data.get("features"), list):
        n = len(data["features"])
        keep = n
        while _json_size(data) > TARGET_FILE and keep > 1:
            keep = keep // 2 if keep > 80 else keep - 5
            data["features"] = data["features"][-max(1, keep) :]
        return data, f"truncated: kept the last {len(data['features'])} of {n} traverse features"
    if "stac.astrogeology.usgs.gov" in key and isinstance(data.get("features"), list):
        n = len(data["features"])
        data["links"] = []
        while _json_size(data) > TARGET_FILE and len(data["features"]) > 1:
            data["features"] = data["features"][:-1]
        return (
            data,
            f"truncated: kept the first {len(data['features'])} of {n} items; links dropped",
        )
    return None


# ---------------------------------------------------------------------------- record


def record(prefix: str = "") -> int:
    return asyncio.run(_record(prefix))


async def _record(prefix: str = "") -> int:
    import httpx

    from nasa_mcp.config import load_config
    from nasa_mcp.logging import registered_secrets
    from nasa_mcp.registry import get_tool
    from nasa_mcp.server import create_server
    from nasa_mcp.upstream.redact import redact_text
    from tests.fixture_router import request_key
    from tests.helpers import RECORDED_CALLS, TODAY

    today = dt.date.today().isoformat()
    entries: dict[str, dict[str, Any]] = {}
    real = httpx.AsyncHTTPTransport()

    class Recorder(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            response = await real.handle_async_request(request)
            body = await response.aread()
            key = request_key(request)
            if request.url.host == "api.nasa.gov" and response.status_code == 429:
                # quota exhausted: keep the existing (synthetic) fixture instead of a 429
                print(f"    429 not recorded: {key}")
                return httpx.Response(429, headers=response.headers, content=body, request=request)
            ctype = response.headers.get("content-type", "")
            transform = "none"
            stored: dict[str, Any] = {"status": response.status_code}
            if "WMTSCapabilities.xml" in key and request.url.host == "gibs.earthdata.nasa.gov":
                text, transform = shrink_gibs(body.decode("utf-8"))
                body = text.encode()
                stored["text"] = text
            elif "json" in ctype or body[:1] in (b"{", b"["):
                try:
                    data = json.loads(body) if body.strip() else None
                except ValueError:
                    data = None
                if data is not None:
                    data, transform = shrink_mars(key, data) or shrink_json(data)
                    # NeoWs echoes the key inside links.* URLs: mask it before storing
                    scrubbed = json.loads(redact_text(json.dumps(data)))
                    if scrubbed != data:
                        transform = (transform + "; " if transform != "none" else "") + (
                            "api_key values masked"
                        )
                        data = scrubbed
                    body = json.dumps(data).encode()
                    stored["json"] = data
                else:
                    stored["text"] = body.decode("utf-8", "replace")
            else:
                stored["text"] = body.decode("utf-8", "replace")
            stored["headers"] = {
                k: v for k, v in response.headers.items() if k.lower() in KEEP_HEADERS
            }
            path = fixture_file(key, response.status_code)
            path.parent.mkdir(parents=True, exist_ok=True)
            text_out = json.dumps(stored, indent=1, ensure_ascii=False) + "\n"
            for secret in registered_secrets():
                if secret in text_out:
                    raise RuntimeError(f"secret found in response for {key}; not recording")
            path.write_text(text_out, encoding="utf-8")
            entries[key] = {
                "key": key,
                "file": str(path.relative_to(FIX)),
                "status": response.status_code,
                "contentType": ctype,
                "transform": transform,
                "origin": "recorded",
                "recordedOn": today,
            }
            headers = [(k, v) for k, v in response.headers.items() if k.lower() != "content-length"]
            headers = [(k, v) for k, v in headers if k.lower() != "content-encoding"]
            return httpx.Response(
                response.status_code, headers=headers, content=body, request=request
            )

    config = load_config()
    server = create_server(
        config, transport="stdio", http_transport=Recorder(), today=lambda: TODAY
    )
    failures = 0
    try:
        for name, args in RECORDED_CALLS:
            if not name.startswith(prefix):
                continue
            if get_tool(name).uses_api_key and server.deps.key_mode != "personal":
                print(f"skip {name} (needs NASA_MCP_NASA__API_KEY; synthetic fixture kept)")
                continue
            outcome = await server.call(name, args)
            status = "ERR" if outcome.is_error else "ok"
            if outcome.is_error:
                failures += 1
            print(f"{status:3} {name} {json.dumps(args)[:100]}")
    finally:
        await server.aclose()
    old = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    synthetic = [e for e in old.get("fixtures", []) if e.get("origin") == "synthetic"]
    recorded_keys = set(entries)
    keep_old = [
        e
        for e in old.get("fixtures", [])
        if e.get("origin") == "recorded"
        and e["key"] not in recorded_keys
        and (FIX / e["file"]).is_file()
    ]
    MANIFEST.write_text(
        json.dumps(
            {
                "note": (
                    "Small extracts of NASA API responses recorded with the generic nasa-mcp "
                    "User-Agent; the api.nasa.gov key is never stored (keys drop api_key). "
                    "See NOTICE for data terms."
                ),
                "today": TODAY.isoformat(),
                "fixtures": sorted([*entries.values(), *keep_old], key=lambda e: e["key"])
                + synthetic,
            },
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"recorded {len(entries)} responses; {failures} call(s) returned errors")
    return 0


# ----------------------------------------------------------------------------- check


def check() -> int:
    from nasa_mcp.logging import register_secret, registered_secrets
    from nasa_mcp.providers.catalog import SERVICES

    allowed = frozenset().union(*(s.hosts for s in SERVICES.values()))
    register_secret(os.environ.get("NASA_MCP_NASA__API_KEY"))
    problems: list[str] = []
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    total = 0
    secrets = registered_secrets()
    for entry in manifest["fixtures"]:
        path = FIX / entry["file"]
        if not path.is_file():
            problems.append(f"missing file {entry['file']}")
            continue
        size = path.stat().st_size
        total += size
        text = path.read_text(encoding="utf-8")
        if size > MAX_FILE:
            problems.append(f"{entry['file']} is {size} B (> {MAX_FILE})")
        if any(s in text for s in secrets):
            problems.append(f"{entry['file']} contains a registered secret")
        key = entry["key"]
        if TOKEN_PARAM_RE.search(key) or TOKEN_PARAM_RE.search(entry["file"]):
            problems.append(f"{entry['file']}: api_key-like parameter in key or name")
        host = urlsplit("https://" + key.split(" ", 1)[1].split("#")[0]).hostname
        if host not in allowed:
            problems.append(f"{entry['file']}: host {host} not allow-listed")
        if not key.startswith("GET "):
            problems.append(f"{entry['file']}: only GET requests are allowed")
        if entry.get("origin") not in ("recorded", "synthetic"):
            problems.append(f"{entry['file']}: origin must be recorded or synthetic")
        stored = json.loads(text)
        bad = [h for h in stored.get("headers", {}) if h.lower() in CREDENTIAL_HEADERS]
        if bad:
            problems.append(f"{entry['file']}: credential headers {bad}")
    if total > MAX_TOTAL:
        problems.append(f"fixtures total {total} B (> {MAX_TOTAL})")
    for p in problems:
        print("ERROR", p)
    print(f"{len(manifest['fixtures'])} fixtures, {total} bytes, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    sys.exit(record(sys.argv[2] if len(sys.argv) > 2 else "") if cmd == "record" else check())
