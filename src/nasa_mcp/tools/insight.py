# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""InSight Mars weather (api.nasa.gov/insight_weather; RESEARCH.md §6).

The mission ended in December 2022 and the feed is frozen: it returns the last sols it ever
published. The tool says so in every result rather than presenting the values as current.
"""

from __future__ import annotations

from typing import Any

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.models.common import EmptyInput, NasaOutput, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, source, to_float

SVC = "insight"
URL = "https://api.nasa.gov/insight_weather/"


class Stat(NasaOutput):
    avg: float | None = None
    min: float | None = None
    max: float | None = None
    samples: int | None = None


class Sol(NasaOutput):
    sol: int
    first_utc: str | None = None
    last_utc: str | None = None
    season: str | None = Field(None, description="Martian month/season label.")
    northern_season: str | None = None
    air_temp_c: Stat | None = Field(None, description="Atmospheric temperature (degC).")
    wind_speed_m_s: Stat | None = Field(None, description="Horizontal wind speed (m/s).")
    pressure_pa: Stat | None = Field(None, description="Atmospheric pressure (Pa).")
    wind_direction_most_common: str | None = Field(None, description="Compass point.")


class WeatherOutput(ToolResultBase):
    sols: list[Sol]
    frozen: bool = Field(description="True: archived data from a mission that has ended.")


def _stat(raw: Any) -> Stat | None:
    if not isinstance(raw, dict):
        return None
    ct = raw.get("ct")
    return Stat(
        avg=to_float(raw.get("av")),
        min=to_float(raw.get("mn")),
        max=to_float(raw.get("mx")),
        samples=int(ct) if isinstance(ct, (int, float)) else None,
    )


@register_tool(
    "nasa_insight_weather",
    title="InSight Mars weather (archived)",
    description=(
        "Per-sol Mars weather from the InSight lander at Elysium Planitia: air temperature "
        "(degC), wind speed (m/s), pressure (Pa) and prevailing wind direction, with UTC "
        "spans and season. The mission ended in 2022, so this is a frozen archive of the "
        "last published sols, not current weather. Next: credit NASA/JPL-Caltech."
    ),
    input_model=EmptyInput,
    output_model=WeatherOutput,
    surface=SVC,
    endpoints=[URL],
    uses_api_key=True,
)
async def nasa_insight_weather(args: EmptyInput, ctx: ToolContext) -> WeatherOutput:
    payload = await get_json(ctx, SVC, URL, params={"feedtype": "json", "ver": "1.0"}, ttl="static")
    sols = []
    for key in payload.get("sol_keys") or []:
        d = payload.get(str(key)) or {}
        wd = d.get("WD") or {}
        common = wd.get("most_common") if isinstance(wd, dict) else None
        sols.append(
            Sol(
                sol=int(key),
                first_utc=d.get("First_UTC"),
                last_utc=d.get("Last_UTC"),
                season=d.get("Season"),
                northern_season=d.get("Northern_season"),
                air_temp_c=_stat(d.get("AT")),
                wind_speed_m_s=_stat(d.get("HWS")),
                pressure_pa=_stat(d.get("PRE")),
                wind_direction_most_common=(common or {}).get("compass_point")
                if isinstance(common, dict)
                else None,
            )
        )
    return WeatherOutput(
        sols=sols,
        frozen=True,
        notes=notes(
            ctx,
            SVC,
            "" if sols else "The feed returned no sols (sensor gaps from power management).",
        ),
        next_steps=["Present these as historical InSight readings with their UTC dates."],
        source=source(ctx, SVC),
    )
