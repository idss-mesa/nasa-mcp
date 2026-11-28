# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""NASA Exoplanet Archive via TAP (exoplanetarchive.ipac.caltech.edu; RESEARCH.md §12).

The legacy ``nstedAPI`` is deprecated; every query goes to ``/TAP/sync`` as ADQL with
``format=json``. Structured filters are compiled to ADQL here with literal escaping; the raw
query tool accepts only a single ``SELECT``. Row caps use TAP ``maxrec``: ADQL ``TOP n`` is
applied *before* ``ORDER BY`` by this service, so it would return the wrong rows
(RESEARCH.md §13). A caller's ``TOP n`` above the cap is lowered.
"""

from __future__ import annotations

import re
from typing import Any, ClassVar, Literal

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError, UpstreamError
from nasa_mcp.models.common import NasaInput, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, source

SVC = "exoplanet"
TAP = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"

COLUMNS = (
    "pl_name", "hostname", "sy_snum", "sy_pnum", "discoverymethod", "disc_year",
    "disc_facility", "pl_orbper", "pl_orbsmax", "pl_rade", "pl_bmasse", "pl_orbeccen",
    "pl_eqt", "pl_insol", "st_spectype", "st_teff", "st_rad", "st_mass", "sy_dist", "ra",
    "dec", "sy_vmag",
)  # fmt: skip
UNITS = {
    "pl_orbper": "days",
    "pl_orbsmax": "au",
    "pl_rade": "Earth radii",
    "pl_bmasse": "Earth masses (best mass: M or M sin i)",
    "pl_eqt": "K",
    "pl_insol": "Earth flux",
    "st_teff": "K",
    "st_rad": "Solar radii",
    "st_mass": "Solar masses",
    "sy_dist": "pc",
    "ra": "deg",
    "dec": "deg",
    "sy_vmag": "mag",
}
Method = Literal[
    "Transit", "Radial Velocity", "Microlensing", "Imaging", "Transit Timing Variations",
    "Eclipse Timing Variations", "Orbital Brightness Modulation", "Pulsar Timing",
    "Astrometry", "Pulsation Timing Variations", "Disk Kinematics",
]  # fmt: skip
_SAFE_TEXT = re.compile(r"^[A-Za-z0-9 .+_'()%\-/]{1,64}$")


def lit(value: str) -> str:
    """An ADQL string literal (single quotes doubled)."""
    if not _SAFE_TEXT.match(value):
        raise ToolError("invalid_argument", f"Unsupported characters in {value!r}.")
    return "'" + value.replace("'", "''") + "'"


class SearchInput(NasaInput):
    planet_name: str | None = Field(
        None, max_length=64, description="Planet name; % wildcards allowed (e.g. 'TRAPPIST-1%')."
    )
    hostname: str | None = Field(
        None, max_length=64, description="Host star name, e.g. Kepler-186."
    )
    discovery_method: Method | None = Field(None, description="Discovery method.")
    disc_year_min: int | None = Field(
        None, ge=1989, le=2100, description="Earliest discovery year."
    )
    disc_year_max: int | None = Field(None, ge=1989, le=2100, description="Latest discovery year.")
    radius_min_earth: float | None = Field(None, ge=0, description="Smallest radius (Earth radii).")
    radius_max_earth: float | None = Field(None, ge=0, description="Largest radius (Earth radii).")
    period_max_days: float | None = Field(None, gt=0, description="Longest orbital period (days).")
    eqt_min_k: float | None = Field(None, ge=0, description="Lowest equilibrium temperature (K).")
    eqt_max_k: float | None = Field(None, ge=0, description="Highest equilibrium temperature (K).")
    distance_max_pc: float | None = Field(None, gt=0, description="Farthest system (parsecs).")
    sort: Literal["disc_year", "pl_name", "sy_dist", "pl_rade", "pl_orbper"] = Field(
        "sy_dist", description="Sort column; planets without a value in it are left out."
    )
    descending: bool = Field(False, description="Sort descending.")
    limit: int = Field(25, ge=1, le=500, description="Most planets to return.")


class SearchOutput(ToolResultBase):
    table: str = Field(description="Archive table queried (pscomppars).")
    adql: str = Field(description="The ADQL query sent.")
    units: dict[str, str]
    planets: list[dict[str, Any]] = Field(description="One row per planet, archive column names.")
    budget_list: ClassVar[str | None] = "planets"


def build_search(args: SearchInput) -> str:
    where: list[str] = []
    if args.planet_name:
        op = "like" if "%" in args.planet_name else "="
        where.append(f"pl_name {op} {lit(args.planet_name)}")
    if args.hostname:
        where.append(f"hostname = {lit(args.hostname)}")
    if args.discovery_method:
        where.append(f"discoverymethod = {lit(args.discovery_method)}")
    numeric = [
        ("disc_year", ">=", args.disc_year_min),
        ("disc_year", "<=", args.disc_year_max),
        ("pl_rade", ">=", args.radius_min_earth),
        ("pl_rade", "<=", args.radius_max_earth),
        ("pl_orbper", "<=", args.period_max_days),
        ("pl_eqt", ">=", args.eqt_min_k),
        ("pl_eqt", "<=", args.eqt_max_k),
        ("sy_dist", "<=", args.distance_max_pc),
    ]
    for col, op, value in numeric:
        if value is not None:
            where.append(f"{col} {op} {float(value):g}")
    # Oracle sorts nulls first when descending: keep only rows with a sort value. The
    # archive's web firewall answers 403 to "is not null" (seen 2026-11-27), and every
    # numeric sort column is non-negative, so ">= 0" drops exactly the nulls.
    if args.sort != "pl_name":
        where.append(f"{args.sort} >= 0")
    # literals are escaped by lit(); numbers are formatted floats; columns are fixed
    sql = f"select {','.join(COLUMNS)} from pscomppars"  # noqa: S608
    if where:
        sql += " where " + " and ".join(where)
    direction = "desc" if args.descending else "asc"
    return f"{sql} order by {args.sort} {direction}"


async def run_adql(ctx: ToolContext, adql: str, maxrec: int) -> list[dict[str, Any]]:
    params = {"query": adql, "format": "json", "maxrec": str(maxrec)}
    try:
        payload = await get_json(ctx, SVC, TAP, params=params)
    except UpstreamError as exc:
        if exc.status == 400:
            m = re.search(r'QUERY_STATUS" value="ERROR">([^<]+)<', exc.message)
            reason = (m.group(1) if m else exc.message).strip()[:300]
            raise ToolError(
                "invalid_argument",
                f"The Exoplanet Archive rejected the query: {reason}",
                details={"adql": adql},
                hint="Check table and column names: "
                "https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html",
            ) from None
        raise
    if not isinstance(payload, list):
        raise ToolError("upstream_error", "The Exoplanet Archive returned an unexpected shape.")
    return payload


@register_tool(
    "nasa_exoplanet_search",
    title="Search confirmed exoplanets",
    description=(
        "Search confirmed exoplanets in the NASA Exoplanet Archive (Planetary Systems "
        "Composite Parameters) by name, host star, discovery method and year, radius, period, "
        "equilibrium temperature or distance. Returns one row per planet with orbit, size, "
        "mass, temperature and host-star parameters and their units. "
        "Next: call nasa_exoplanet_query for custom ADQL."
    ),
    input_model=SearchInput,
    output_model=SearchOutput,
    surface=SVC,
    endpoints=[TAP],
)
async def nasa_exoplanet_search(args: SearchInput, ctx: ToolContext) -> SearchOutput:
    adql = build_search(args)
    rows = await run_adql(ctx, adql, args.limit)
    return SearchOutput(
        table="pscomppars",
        adql=adql,
        units=dict(UNITS),
        planets=rows,
        notes=notes(
            ctx,
            SVC,
            "pscomppars holds one row per planet, combining the most complete parameter "
            "values across references; null means no value is published.",
        ),
        next_steps=[
            "nasa_exoplanet_query(adql=\"select ... from ps where pl_name='...'\") for every "
            "published solution",
            "nasa_images_search(q='<planet or host star>') for imagery or artist concepts",
        ],
        source=source(ctx, SVC),
    )


class QueryInput(NasaInput):
    adql: str = Field(
        min_length=10,
        max_length=4000,
        description="One ADQL SELECT against archive tables (ps, pscomppars, stellarhosts, toi, "
        "k2pandc, ...). Rows are capped at the server limit (TAP maxrec).",
    )


class QueryOutput(ToolResultBase):
    adql: str = Field(description="The ADQL actually sent.")
    row_cap: int
    rows: list[dict[str, Any]]
    budget_list: ClassVar[str | None] = "rows"


_FORBIDDEN = re.compile(r"(?i)\b(insert|update|delete|drop|create|alter|grant|truncate)\b|;")
_TOP = re.compile(r"(?i)^\s*select\s+(distinct\s+)?top\s+(\d+)\s+")


def cap_adql(adql: str, cap: int) -> str:
    q = " ".join(adql.split())
    if not re.match(r"(?i)^select\s", q):
        raise ToolError("invalid_argument", "Only a single SELECT statement is accepted.")
    if _FORBIDDEN.search(q):
        raise ToolError("invalid_argument", "The query contains a forbidden keyword or ';'.")
    m = _TOP.match(q)
    if m and int(m.group(2)) > cap:
        distinct = m.group(1) or ""
        return f"select {distinct}top {cap} " + q[m.end() :]
    return q


@register_tool(
    "nasa_exoplanet_query",
    title="Run an ADQL query on the Exoplanet Archive",
    description=(
        "Run one read-only ADQL SELECT on the NASA Exoplanet Archive TAP service (tables ps, "
        "pscomppars, stellarhosts, toi, k2pandc and more). The server caps the row count "
        "and returns rows as JSON objects keyed by column name. "
        "Next: cite the archive with source.citation."
    ),
    input_model=QueryInput,
    output_model=QueryOutput,
    surface=SVC,
    endpoints=[TAP],
)
async def nasa_exoplanet_query(args: QueryInput, ctx: ToolContext) -> QueryOutput:
    cap = ctx.config.limits.adql_max_rows
    adql = cap_adql(args.adql, cap)
    rows = await run_adql(ctx, adql, cap)
    return QueryOutput(
        adql=adql,
        row_cap=cap,
        rows=rows,
        notes=notes(ctx, SVC, f"At most {cap} rows are returned per query."),
        next_steps=[
            "Column reference: https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html"
        ],
        source=source(ctx, SVC),
    )
