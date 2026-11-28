# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Three task prompts (DESIGN.md §10): one user message each, arguments validated."""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from mcp import types as t

from nasa_mcp.errors import ToolError


@dataclass(frozen=True)
class PromptSpec:
    name: str
    title: str
    description: str
    arguments: tuple[tuple[str, str, bool], ...]
    render: Callable[[dict[str, str]], str]


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NAME_RE = re.compile(r"^[A-Za-z0-9 .+_'()-]{1,64}$")


def _validate(spec: PromptSpec, arguments: Mapping[str, str] | None) -> dict[str, str]:
    args = {k: str(v).strip() for k, v in (arguments or {}).items()}
    out: dict[str, str] = {}
    for name, _, required in spec.arguments:
        raw = args.get(name, "")
        if not raw:
            if required:
                raise ToolError("invalid_argument", f"Missing prompt argument {name!r}.")
            continue
        if name.endswith("date"):
            try:
                if not _DATE_RE.match(raw):
                    raise ValueError
                dt.date.fromisoformat(raw)
            except ValueError:
                raise ToolError(
                    "invalid_argument", f"Prompt argument {name!r} must be YYYY-MM-DD."
                ) from None
        elif name == "days":
            if not raw.isdigit() or not 1 <= int(raw) <= 30:
                raise ToolError("invalid_argument", "Prompt argument 'days' must be 1-30.")
        elif not _NAME_RE.match(raw):
            raise ToolError("invalid_argument", f"Prompt argument {name!r} has invalid characters.")
        out[name] = raw
    return out


def _space_weather(a: dict[str, str]) -> str:
    days = a.get("days", "7")
    return (
        f"Write a space-weather briefing for the last {days} days.\n"
        f"1. Call nasa_donki_notifications(days={days}) for the forecaster's reports.\n"
        "2. Call nasa_donki_events for FLR (solar flares, list class and peak time), CME "
        "(speed, half-angle, Earth-directed or not) and GST (geomagnetic storms, max Kp) over "
        "the same window.\n"
        "3. Summarise in plain language: the strongest flare, any Earth-directed CMEs with "
        "predicted arrival, and storm levels. Quote event ids and link each to its DONKI page.\n"
        "4. Credit: NASA CCMC Space Weather Database Of Notifications, Knowledge, Information."
    )


def _asteroid_watch(a: dict[str, str]) -> str:
    start = a["start_date"]
    return (
        f"Report the near-Earth objects passing Earth in the 7 days from {start}.\n"
        f"1. Call nasa_neo_feed(start_date='{start}') and list each object with its closest "
        "approach (date, miss distance in lunar distances and km, relative velocity km/s) and "
        "estimated diameter range.\n"
        "2. Flag potentially hazardous asteroids and, for each, call "
        "nasa_ssd_sentry(designation=...) to say whether it is on the Sentry impact-risk list.\n"
        "3. Cross-check the closest approach with nasa_ssd_close_approaches for the same "
        "window.\n"
        "4. Sort by miss distance and keep the language calm and factual."
    )


def _exoplanet(a: dict[str, str]) -> str:
    planet = a["planet"]
    return (
        f"Profile the exoplanet {planet}.\n"
        f"1. Call nasa_exoplanet_search(planet_name='{planet}') for its parameters (orbital "
        "period, radius, mass, equilibrium temperature, discovery method and year, host star "
        "and distance), quoting units.\n"
        "2. Call nasa_images_search(q=...) with the planet or host-star name for NASA imagery or "
        "artist concepts, and say which are illustrations.\n"
        "3. Compare its size and temperature with Earth and with the planets of the Solar "
        "System.\n"
        "4. Credit the NASA Exoplanet Archive (Caltech/IPAC)."
    )


PROMPTS: tuple[PromptSpec, ...] = (
    PromptSpec(
        "nasa_asteroid_watch",
        "Near-Earth asteroid watch",
        "Near-Earth objects passing Earth in one week, with hazard and Sentry status.",
        (("start_date", "First day, YYYY-MM-DD", True),),
        _asteroid_watch,
    ),
    PromptSpec(
        "nasa_exoplanet_profile",
        "Exoplanet profile",
        "Parameters, discovery and imagery for one confirmed exoplanet.",
        (("planet", "Planet name, e.g. TRAPPIST-1 e", True),),
        _exoplanet,
    ),
    PromptSpec(
        "nasa_space_weather_briefing",
        "Space-weather briefing",
        "Flares, CMEs and geomagnetic storms from DONKI over the last few days.",
        (("days", "Days back, 1-30 (default 7)", False),),
        _space_weather,
    ),
)


def list_prompts() -> list[t.Prompt]:
    return [
        t.Prompt(
            name=p.name,
            title=p.title,
            description=p.description,
            arguments=[
                t.PromptArgument(name=n, description=d, required=r) for n, d, r in p.arguments
            ],
        )
        for p in PROMPTS
    ]


def get_prompt(name: str, arguments: Mapping[str, str] | None) -> t.GetPromptResult:
    spec = next((p for p in PROMPTS if p.name == name), None)
    if spec is None:
        raise ToolError("not_found", f"Unknown prompt {name!r}.")
    values = _validate(spec, arguments)
    return t.GetPromptResult(
        description=spec.description,
        messages=[
            t.PromptMessage(
                role="user", content=t.TextContent(type="text", text=spec.render(values))
            )
        ],
    )
