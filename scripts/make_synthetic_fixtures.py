#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Write the ``origin: "synthetic"`` api.nasa.gov fixtures from saved sample responses.

DEMO_KEY allows about 10 requests/hour, so the NeoWs and InSight fixtures are derived from
responses saved during research (RESEARCH.md, 2026-11-27): ``links`` blocks (which echo the
key) and trimming notes are removed, and any ``api_key=...`` text is dropped. Run
``record_fixtures.py record`` with a personal key to replace them with fresh recordings.

Usage: uv run python scripts/make_synthetic_fixtures.py <samples-dir>
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

FIX = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
NOTE = (
    "derived from a DEMO_KEY response recorded 2026-11-27 (RESEARCH.md); arrays trimmed, "
    "links and api_key removed"
)
ITEMS = (
    ("GET api.nasa.gov/neo/rest/v1/feed?end_date=2026-11-28&start_date=2026-11-27",
     "neows/feed.json", "feed"),
    ("GET api.nasa.gov/neo/rest/v1/neo/3542519", "neows/neo_lookup.json", "neo"),
    ("GET api.nasa.gov/neo/rest/v1/neo/browse?page=0&size=3", "neows/browse.json", "browse"),
    ("GET api.nasa.gov/insight_weather/?feedtype=json&ver=1.0", "insight/insight_weather.json",
     "insight"),
)  # fmt: skip


def clean(o: Any) -> Any:
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items() if k not in ("_note", "links")}
    if isinstance(o, list):
        return [clean(i) for i in o]
    if isinstance(o, str):
        return re.sub(r"api_key=[^&\"]*", "", o)
    return o


def main(samples: Path) -> int:
    manifest_path = FIX / "manifest.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {"note": "", "today": "2026-11-27", "fixtures": []}
    )
    keys = {k for k, _, _ in ITEMS}
    entries = [e for e in manifest["fixtures"] if e["key"] not in keys]
    for key, src, name in ITEMS:
        data = clean(json.loads((samples / src).read_text(encoding="utf-8")))
        digest = hashlib.sha256(key.encode()).hexdigest()[:10]
        path = FIX / "api.nasa.gov" / f"synthetic_{name}_200_{digest}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        body = {"status": 200, "json": data, "headers": {"content-type": "application/json"}}
        path.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
        entries.append({
            "key": key, "file": str(path.relative_to(FIX)), "status": 200,
            "contentType": "application/json", "transform": NOTE, "origin": "synthetic",
            "recordedOn": "2026-11-27",
        })  # fmt: skip
    manifest["fixtures"] = entries
    manifest_path.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {len(ITEMS)} synthetic fixtures")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
