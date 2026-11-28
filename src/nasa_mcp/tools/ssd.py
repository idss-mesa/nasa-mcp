# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""JPL Solar System Dynamics / CNEOS APIs (ssd-api.jpl.nasa.gov; RESEARCH.md §11).

The JPL APIs answer ``{signature, count, fields, data}`` with every value as a string;
:func:`columns` zips them into dicts and the tools coerce numbers. ``signature.version`` is
checked against the major version each parser was written for, so an incompatible upstream
change is reported (``upstream_error`` / drift) instead of silently mis-parsed.
"""

from __future__ import annotations

import datetime as dt
from typing import Any, ClassVar, Literal

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError, UpstreamError
from nasa_mcp.models.common import DateStr, NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, parse_date, source, to_float, to_int

SVC = "ssd"
BASE = "https://ssd-api.jpl.nasa.gov"
AU_KM = 149_597_870.7
LD_KM = 384_400.0


def columns(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Zip a JPL ``fields`` / ``data`` table into dicts."""
    fields = payload.get("fields") or []
    return [dict(zip(fields, row, strict=False)) for row in payload.get("data") or []]


def check_signature(payload: Any, api: str, major: str) -> None:
    sig = payload.get("signature") if isinstance(payload, dict) else None
    version = str((sig or {}).get("version", ""))
    if not version.startswith(major + "."):
        raise UpstreamError(
            "drift",
            f"{api} answered signature version {version or 'none'}; parser expects {major}.x",
            provider=SVC,
            host="ssd-api.jpl.nasa.gov",
        )


def _jpl_error(payload: Any) -> None:
    """JPL reports some errors with HTTP 200 and ``{"code", "message"}`` or ``{"error"}``."""
    if isinstance(payload, dict) and "error" in payload and "signature" not in payload:
        raise ToolError("invalid_argument", f"JPL: {payload['error']}", details={"service": SVC})


# ---------------------------------------------------------------------------
# cad.api: close approaches
# ---------------------------------------------------------------------------


class CloseApproachInput(NasaInput):
    date_min: DateStr | None = Field(None, description="First day (default today).")
    date_max: DateStr | None = Field(None, description="Last day (default date_min + 60 days).")
    dist_max_au: float = Field(
        0.05, gt=0, le=1.0, description="Largest nominal approach distance (au; 1 LD = 0.00257 au)."
    )
    body: Literal["Earth", "Moon", "Merc", "Venus", "Mars", "Juptr", "ALL"] = Field(
        "Earth", description="Body approached (JPL short names)."
    )
    designation: str | None = Field(
        None, max_length=40, description="Only this object (e.g. 99942 or 2024 YR4)."
    )
    pha_only: bool = Field(False, description="Only potentially hazardous asteroids.")
    sort: Literal["date", "dist", "v-rel", "h"] = Field("date", description="Sort key.")
    limit: int = Field(50, ge=1, le=500, description="Most approaches to return.")


class CloseApproach(NasaOutput):
    designation: str
    fullname: str | None = None
    close_approach_tdb: str = Field(description="Time of close approach, TDB, 'YYYY-Mon-DD hh:mm'.")
    dist_au: float | None = Field(None, description="Nominal approach distance (au).")
    dist_ld: float | None = Field(None, description="Nominal approach distance (lunar distances).")
    dist_km: float | None = Field(None, description="Nominal approach distance (km).")
    dist_min_au: float | None = None
    dist_max_au: float | None = None
    v_rel_km_s: float | None = Field(None, description="Velocity relative to the body (km/s).")
    h_mag: float | None = Field(None, description="Absolute magnitude H.")
    diameter_km: float | None = None


class CloseApproachOutput(ToolResultBase):
    body: str
    window: dict[str, str]
    approaches: list[CloseApproach]
    page: Page
    budget_list: ClassVar[str | None] = "approaches"


@register_tool(
    "nasa_ssd_close_approaches",
    title="JPL close approaches (CNEOS CAD)",
    description=(
        "Asteroid and comet close approaches to Earth (or another body) from JPL's CNEOS "
        "close-approach data: designation, time, nominal distance in au, lunar distances and "
        "km, relative velocity and absolute magnitude. Defaults: the next 60 days within "
        "0.05 au of Earth. Next: call nasa_ssd_sbdb_lookup or nasa_ssd_sentry for one object."
    ),
    input_model=CloseApproachInput,
    output_model=CloseApproachOutput,
    surface=SVC,
    endpoints=[f"{BASE}/cad.api"],
)
async def nasa_ssd_close_approaches(
    args: CloseApproachInput, ctx: ToolContext
) -> CloseApproachOutput:
    start = parse_date(args.date_min, "date_min") or ctx.deps.today()
    end = parse_date(args.date_max, "date_max") or start + dt.timedelta(days=60)
    if end < start:
        raise ToolError("invalid_argument", "date_max must not be before date_min.")
    params: dict[str, Any] = {
        "date-min": start.isoformat(),
        "date-max": end.isoformat(),
        "dist-max": str(args.dist_max_au),
        "body": args.body,
        "sort": args.sort,
        "limit": str(args.limit),
        "fullname": "true",
        "diameter": "true",
    }
    if args.designation:
        params["des"] = args.designation
    if args.pha_only:
        params["pha"] = "true"
    payload = await get_json(ctx, SVC, f"{BASE}/cad.api", params=params)
    _jpl_error(payload)
    check_signature(payload, "cad.api", "1")
    rows = []
    for r in columns(payload):
        au = to_float(r.get("dist"))
        rows.append(
            CloseApproach(
                designation=str(r.get("des", "")),
                fullname=(r.get("fullname") or "").strip() or None,
                close_approach_tdb=str(r.get("cd", "")),
                dist_au=au,
                dist_ld=round(au * AU_KM / LD_KM, 3) if au is not None else None,
                dist_km=round(au * AU_KM) if au is not None else None,
                dist_min_au=to_float(r.get("dist_min")),
                dist_max_au=to_float(r.get("dist_max")),
                v_rel_km_s=to_float(r.get("v_rel")),
                h_mag=to_float(r.get("h")),
                diameter_km=to_float(r.get("diameter")),
            )
        )
    total = to_int(payload.get("count")) or 0
    return CloseApproachOutput(
        body=args.body,
        window={"dateMin": start.isoformat(), "dateMax": end.isoformat()},
        approaches=rows,
        page=Page(
            total=total,
            returned=len(rows),
            offset=0,
            limit=args.limit,
            truncated=total > len(rows),
            truncated_reason="limit" if total > len(rows) else None,
        ),
        notes=notes(ctx, SVC, "Times are TDB (within about a minute of UTC)."),
        next_steps=[
            "nasa_ssd_sbdb_lookup(designation=...) for orbit and physical parameters",
            "nasa_ssd_sentry(designation=...) for impact risk",
        ],
        source=source(ctx, SVC),
    )


# ---------------------------------------------------------------------------
# fireball.api
# ---------------------------------------------------------------------------


class FireballInput(NasaInput):
    date_min: DateStr | None = Field(None, description="First day (default: no lower bound).")
    date_max: DateStr | None = Field(None, description="Last day (default: no upper bound).")
    energy_min_kt: float | None = Field(
        None, ge=0, description="Smallest estimated impact energy (kilotons TNT)."
    )
    require_location: bool = Field(False, description="Only events with a latitude/longitude.")
    limit: int = Field(20, ge=1, le=500, description="Most events to return (newest first).")


class Fireball(NasaOutput):
    date_utc: str = Field(description="Peak brightness time, UTC 'YYYY-MM-DD hh:mm:ss'.")
    radiated_energy_j: float | None = Field(None, description="Total radiated energy (J).")
    impact_energy_kt: float | None = Field(None, description="Estimated impact energy (kt TNT).")
    lat: float | None = Field(None, description="Latitude (degrees, north positive).")
    lon: float | None = Field(None, description="Longitude (degrees, east positive).")
    alt_km: float | None = Field(None, description="Altitude of peak brightness (km).")
    vel_km_s: float | None = Field(None, description="Pre-impact velocity (km/s).")


class FireballOutput(ToolResultBase):
    fireballs: list[Fireball]
    page: Page
    budget_list: ClassVar[str | None] = "fireballs"


def _signed(value: Any, direction: Any, negative: str) -> float | None:
    f = to_float(value)
    if f is None:
        return None
    return -f if str(direction).upper() == negative else f


@register_tool(
    "nasa_ssd_fireballs",
    title="Fireballs (bolides) reported by US government sensors",
    description=(
        "Fireball (bolide) events detected by US government sensors, from JPL CNEOS: peak time, "
        "radiated energy (J), estimated impact energy (kt), location, altitude and velocity. "
        "Newest first; filter by date range, minimum energy or events with a location. "
        "Next: map the events or compare energies."
    ),
    input_model=FireballInput,
    output_model=FireballOutput,
    surface=SVC,
    endpoints=[f"{BASE}/fireball.api"],
)
async def nasa_ssd_fireballs(args: FireballInput, ctx: ToolContext) -> FireballOutput:
    params: dict[str, Any] = {"limit": str(args.limit), "sort": "-date"}
    if args.date_min:
        params["date-min"] = args.date_min
    if args.date_max:
        params["date-max"] = args.date_max
    if args.energy_min_kt is not None:
        params["impact-e-min"] = str(args.energy_min_kt)
    if args.require_location:
        params["req-loc"] = "true"
    payload = await get_json(ctx, SVC, f"{BASE}/fireball.api", params=params)
    _jpl_error(payload)
    check_signature(payload, "fireball.api", "1")
    rows = []
    for r in columns(payload):
        energy = to_float(r.get("energy"))
        rows.append(
            Fireball(
                date_utc=str(r.get("date", "")),
                radiated_energy_j=energy * 1e10 if energy is not None else None,
                impact_energy_kt=to_float(r.get("impact-e")),
                lat=_signed(r.get("lat"), r.get("lat-dir"), "S"),
                lon=_signed(r.get("lon"), r.get("lon-dir"), "W"),
                alt_km=to_float(r.get("alt")),
                vel_km_s=to_float(r.get("vel")),
            )
        )
    total = to_int(payload.get("count")) or len(rows)
    return FireballOutput(
        fireballs=rows,
        page=Page(
            total=None,
            returned=len(rows),
            offset=0,
            limit=args.limit,
            truncated=total >= args.limit,
            truncated_reason="limit" if total >= args.limit else None,
        ),
        notes=notes(ctx, SVC),
        next_steps=["nasa_ssd_fireballs(require_location=true, energy_min_kt=1)"],
        source=source(ctx, SVC),
    )


# ---------------------------------------------------------------------------
# sentry.api
# ---------------------------------------------------------------------------


class SentryInput(NasaInput):
    designation: str | None = Field(
        None,
        max_length=40,
        description="One object (e.g. 101955 or 2023 DW): its virtual impactors. Default: the "
        "list of objects currently on the Sentry risk table.",
    )
    ps_min: float | None = Field(
        None, ge=-20, le=5, description="List mode: smallest cumulative Palermo scale."
    )
    ip_min: float | None = Field(
        None, gt=0, le=1, description="List mode: smallest cumulative impact probability."
    )
    h_max: float | None = Field(None, description="List mode: largest absolute magnitude H.")
    limit: int = Field(50, ge=1, le=500, description="Most rows to return.")


class SentryObject(NasaOutput):
    designation: str
    fullname: str | None = None
    ip_cum: float | None = Field(None, description="Cumulative impact probability.")
    ps_cum: float | None = Field(None, description="Cumulative Palermo scale.")
    ps_max: float | None = None
    ts_max: int | None = Field(None, description="Maximum Torino scale.")
    n_imp: int | None = Field(None, description="Number of virtual impactors.")
    years: str | None = Field(None, description="Year range of potential impacts.")
    h_mag: float | None = None
    diameter_km: float | None = None
    v_inf_km_s: float | None = None
    last_obs: str | None = None


class VirtualImpactor(NasaOutput):
    date: str
    ip: float | None = None
    ps: float | None = None
    ts: int | None = None
    energy_mt: float | None = Field(None, description="Impact energy (megatons TNT).")


class SentryOutput(ToolResultBase):
    mode: Literal["list", "object", "removed"]
    objects: list[SentryObject] = Field(default_factory=list)
    virtual_impactors: list[VirtualImpactor] = Field(default_factory=list)
    removed_on: str | None = Field(None, description="When the object left the risk table.")
    page: Page | None = None
    budget_list: ClassVar[str | None] = "objects"


def _sentry_obj(d: dict[str, Any]) -> SentryObject:
    return SentryObject(
        designation=str(d.get("des", "")),
        fullname=(d.get("fullname") or "").strip() or None,
        ip_cum=to_float(d.get("ip")),
        ps_cum=to_float(d.get("ps_cum")),
        ps_max=to_float(d.get("ps_max")),
        ts_max=to_int(d.get("ts_max")),
        n_imp=to_int(d.get("n_imp")),
        years=d.get("range"),
        h_mag=to_float(d.get("h") or d.get("H")),
        diameter_km=to_float(d.get("diameter")),
        v_inf_km_s=to_float(d.get("v_inf")),
        last_obs=d.get("last_obs"),
    )


@register_tool(
    "nasa_ssd_sentry",
    title="Sentry impact-risk monitoring",
    description=(
        "JPL Sentry impact-risk data. Without a designation: objects on the current risk table "
        "with cumulative impact probability, Palermo and Torino scales and diameter. With one: "
        "its virtual impactors (date, probability, energy) or the date it was removed from the "
        "table. Next: call nasa_ssd_sbdb_lookup for the object's orbit."
    ),
    input_model=SentryInput,
    output_model=SentryOutput,
    surface=SVC,
    endpoints=[f"{BASE}/sentry.api"],
)
async def nasa_ssd_sentry(args: SentryInput, ctx: ToolContext) -> SentryOutput:
    params: dict[str, Any] = {}
    if args.designation:
        params["des"] = args.designation
    else:
        if args.ps_min is not None:
            params["ps-min"] = str(args.ps_min)
        if args.ip_min is not None:
            params["ip-min"] = str(args.ip_min)
        if args.h_max is not None:
            params["h-max"] = str(args.h_max)
    payload = await get_json(ctx, SVC, f"{BASE}/sentry.api", params=params)
    if isinstance(payload, dict) and payload.get("error") and "removed" in payload:
        return SentryOutput(
            mode="removed",
            removed_on=str(payload.get("removed")),
            notes=notes(ctx, SVC, f"JPL: {payload['error']}."),
            next_steps=[f"nasa_ssd_sbdb_lookup(designation='{args.designation}')"],
            source=source(ctx, SVC),
        )
    if isinstance(payload, dict) and payload.get("error"):
        raise ToolError(
            "not_found",
            f"JPL Sentry: {payload['error']}",
            details={"designation": args.designation},
            hint="Objects not on the risk table have no Sentry entry; try nasa_ssd_sbdb_lookup.",
        )
    check_signature(payload, "sentry.api", "2")
    if args.designation:
        summary = payload.get("summary") or {}
        vis = [
            VirtualImpactor(
                date=str(v.get("date", "")),
                ip=to_float(v.get("ip")),
                ps=to_float(v.get("ps")),
                ts=to_int(v.get("ts")),
                energy_mt=to_float(v.get("energy")),
            )
            for v in (payload.get("data") or [])[: args.limit]
        ]
        return SentryOutput(
            mode="object",
            objects=[_sentry_obj(summary)],
            virtual_impactors=vis,
            notes=notes(ctx, SVC),
            next_steps=[f"nasa_ssd_sbdb_lookup(designation='{args.designation}')"],
            source=source(ctx, SVC),
        )
    data = payload.get("data") or []
    objs = [_sentry_obj(d) for d in data[: args.limit]]
    return SentryOutput(
        mode="list",
        objects=objs,
        page=Page(
            total=len(data),
            returned=len(objs),
            offset=0,
            limit=args.limit,
            truncated=len(data) > len(objs),
            truncated_reason="limit" if len(data) > len(objs) else None,
        ),
        notes=notes(ctx, SVC, "Sorted as JPL returns them (by designation)."),
        next_steps=["nasa_ssd_sentry(designation=...) for one object's virtual impactors"],
        source=source(ctx, SVC),
    )


# ---------------------------------------------------------------------------
# scout.api
# ---------------------------------------------------------------------------

_SCOUT_KEYS = (
    "objectName", "neoScore", "phaScore", "neo1kmScore", "ieoScore", "geocentricScore",
    "rating", "H", "nObs", "arc", "rmsN", "moid", "vInf", "caDist", "ra", "dec", "Vmag",
    "elong", "rate", "unc", "uncP1", "lastRun", "tEphem",
)  # fmt: skip


class ScoutInput(NasaInput):
    object_name: str | None = Field(
        None, max_length=20, description="One NEOCP temporary designation (e.g. P21Eolp)."
    )
    limit: int = Field(50, ge=1, le=500, description="Most objects to return (list mode).")


class ScoutOutput(ToolResultBase):
    mode: Literal["list", "object"]
    objects: list[dict[str, Any]] = Field(
        description="Scout rows (scores 0-100, H, arc days, rms, MOID au, ...), JPL field names."
    )
    page: Page | None = None
    budget_list: ClassVar[str | None] = "objects"


@register_tool(
    "nasa_ssd_scout",
    title="Scout: unconfirmed NEO candidates",
    description=(
        "JPL Scout hazard assessment of unconfirmed objects on the Minor Planet Center's NEO "
        "Confirmation Page: NEO/PHA/impact scores, magnitude, arc, MOID and sky position. "
        "Candidates change hourly and disappear once designated. "
        "Next: call nasa_ssd_scout(object_name=...) for one object."
    ),
    input_model=ScoutInput,
    output_model=ScoutOutput,
    surface=SVC,
    endpoints=[f"{BASE}/scout.api"],
)
async def nasa_ssd_scout(args: ScoutInput, ctx: ToolContext) -> ScoutOutput:
    params = {"tdes": args.object_name} if args.object_name else {}
    payload = await get_json(ctx, SVC, f"{BASE}/scout.api", params=params, ttl="none")
    _jpl_error(payload)
    if isinstance(payload, dict) and payload.get("message") and "data" not in payload:
        raise ToolError(
            "not_found",
            f"JPL Scout: {payload['message']}",
            details={"objectName": args.object_name},
        )
    check_signature(payload, "scout.api", "1")
    if args.object_name:
        row = {k: payload.get(k) for k in _SCOUT_KEYS if payload.get(k) is not None}
        return ScoutOutput(
            mode="object",
            objects=[row],
            notes=notes(ctx, SVC),
            next_steps=["nasa_ssd_scout() for every current candidate"],
            source=source(ctx, SVC),
        )
    data = payload.get("data") or []
    rows = [{k: d.get(k) for k in _SCOUT_KEYS if d.get(k) is not None} for d in data]
    kept = rows[: args.limit]
    return ScoutOutput(
        mode="list",
        objects=kept,
        page=Page(
            total=len(rows),
            returned=len(kept),
            offset=0,
            limit=args.limit,
            truncated=len(rows) > len(kept),
            truncated_reason="limit" if len(rows) > len(kept) else None,
        ),
        notes=notes(ctx, SVC, "Live data: not cached."),
        next_steps=["nasa_ssd_scout(object_name=...)"],
        source=source(ctx, SVC),
    )


# ---------------------------------------------------------------------------
# nhats.api
# ---------------------------------------------------------------------------


class NhatsInput(NasaInput):
    designation: str | None = Field(
        None, max_length=40, description="One object: its NHATS trajectory summary."
    )
    max_dv_km_s: Literal[4, 5, 6, 7, 8, 9, 10, 11, 12] = Field(
        12, description="Largest total mission delta-v (km/s)."
    )
    max_duration_days: Literal[
        60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 360, 390, 420, 450
    ] = Field(450, description="Longest round-trip mission (days).")
    limit: int = Field(50, ge=1, le=500, description="Most objects to return (list mode).")


class NhatsOutput(ToolResultBase):
    mode: Literal["list", "object"]
    objects: list[dict[str, Any]] = Field(
        description="NHATS rows: des, fullname, h, min_size/max_size (m), occ, min_dv {dv, dur}, "
        "min_dur {dv, dur}, n_via_traj, obs windows (JPL field names)."
    )
    page: Page | None = None
    budget_list: ClassVar[str | None] = "objects"


@register_tool(
    "nasa_ssd_nhats",
    title="NHATS human-accessible asteroids",
    description=(
        "JPL NHATS (Near-Earth Object Human Space Flight Accessible Targets Study): asteroids "
        "reachable by round-trip missions within a delta-v and duration budget, with minimum "
        "delta-v and shortest trajectories, size and orbit-condition code. "
        "Next: call nasa_ssd_sbdb_lookup for one target."
    ),
    input_model=NhatsInput,
    output_model=NhatsOutput,
    surface=SVC,
    endpoints=[f"{BASE}/nhats.api"],
)
async def nasa_ssd_nhats(args: NhatsInput, ctx: ToolContext) -> NhatsOutput:
    if args.designation:
        params: dict[str, Any] = {"des": args.designation}
    else:
        params = {"dv": str(args.max_dv_km_s), "dur": str(args.max_duration_days)}
    payload = await get_json(ctx, SVC, f"{BASE}/nhats.api", params=params, ttl="static")
    _jpl_error(payload)
    check_signature(payload, "nhats.api", "1")
    if args.designation:
        row = {k: v for k, v in payload.items() if k not in ("signature",)}
        # trajectory tables can be large; keep the summary fields only
        for big in ("traj", "trajectories"):
            row.pop(big, None)
        return NhatsOutput(
            mode="object",
            objects=[row],
            notes=notes(ctx, SVC),
            next_steps=[f"nasa_ssd_sbdb_lookup(designation='{args.designation}')"],
            source=source(ctx, SVC),
        )
    data = payload.get("data") or []
    kept = data[: args.limit]
    return NhatsOutput(
        mode="list",
        objects=kept,
        page=Page(
            total=len(data),
            returned=len(kept),
            offset=0,
            limit=args.limit,
            truncated=len(data) > len(kept),
            truncated_reason="limit" if len(data) > len(kept) else None,
        ),
        notes=notes(ctx, SVC),
        next_steps=["nasa_ssd_nhats(designation=...)"],
        source=source(ctx, SVC),
    )


# ---------------------------------------------------------------------------
# sbdb.api
# ---------------------------------------------------------------------------


class SbdbInput(NasaInput):
    designation: str = Field(
        min_length=1,
        max_length=60,
        description="Designation, number, name or SPK-ID (e.g. 433, Eros, 2024 YR4, 3542519).",
    )
    physical: bool = Field(
        True, description="Include physical parameters (H, diameter, albedo...)."
    )
    close_approaches: bool = Field(False, description="Include close-approach records (Earth).")


class Element(NasaOutput):
    name: str
    value: str | None = None
    units: str | None = None
    label: str | None = None


class SbdbOutput(ToolResultBase):
    fullname: str
    designation: str | None = None
    spkid: str | None = None
    kind: str | None = Field(
        None, description="an/au = numbered/unnumbered asteroid; cn/cu = comet."
    )
    orbit_class: str | None = None
    neo: bool | None = None
    pha: bool | None = None
    epoch_jd: str | None = None
    moid_au: float | None = None
    elements: list[Element] = Field(default_factory=list)
    physical: list[Element] = Field(default_factory=list)
    close_approaches: list[dict[str, Any]] = Field(default_factory=list)
    budget_list: ClassVar[str | None] = "closeApproaches"


@register_tool(
    "nasa_ssd_sbdb_lookup",
    title="JPL Small-Body Database lookup",
    description=(
        "Look up one asteroid or comet in the JPL Small-Body Database: full name, SPK-ID, "
        "orbit class, NEO/PHA flags, osculating orbital elements with units, MOID and "
        "(optionally) physical parameters and Earth close approaches. Ambiguous names return "
        "the candidate list. Next: call nasa_ssd_close_approaches(designation=...)."
    ),
    input_model=SbdbInput,
    output_model=SbdbOutput,
    surface=SVC,
    endpoints=[f"{BASE}/sbdb.api"],
)
async def nasa_ssd_sbdb_lookup(args: SbdbInput, ctx: ToolContext) -> SbdbOutput:
    params: dict[str, Any] = {"sstr": args.designation}
    if args.physical:
        params["phys-par"] = "1"
    if args.close_approaches:
        params["ca-data"] = "1"
        params["ca-body"] = "Earth"
    payload = await get_json(ctx, SVC, f"{BASE}/sbdb.api", params=params, ttl="static")
    if isinstance(payload, dict) and payload.get("list") and "object" not in payload:
        candidates = [
            f"{c.get('pdes', '')} {c.get('name', '')}".strip() for c in payload["list"][:20]
        ]
        raise ToolError(
            "invalid_argument",
            f"{args.designation!r} matches several objects.",
            details={"reason": "ambiguous", "candidates": candidates},
            hint="Repeat with one of the candidate designations.",
        )
    if (
        isinstance(payload, dict)
        and ("message" in payload or "error" in payload)
        and ("object" not in payload)
    ):
        raise ToolError(
            "not_found",
            f"JPL SBDB: {payload.get('message') or payload.get('error')}",
            details={"designation": args.designation},
        )
    check_signature(payload, "sbdb.api", "1")
    obj = payload.get("object") or {}
    orbit = payload.get("orbit") or {}
    elements = [
        Element(
            name=str(e.get("name")),
            value=e.get("value"),
            units=e.get("units"),
            label=e.get("label"),
        )
        for e in orbit.get("elements") or []
    ]
    phys = [
        Element(
            name=str(p.get("name")),
            value=p.get("value"),
            units=p.get("units"),
            label=p.get("title") or p.get("desc"),
        )
        for p in payload.get("phys_par") or []
    ]
    cas: list[dict[str, Any]] = []
    ca = payload.get("ca_data")
    if isinstance(ca, list):
        cas = ca
    elif isinstance(ca, dict):
        cas = columns(ca)
    oc = obj.get("orbit_class") or {}
    return SbdbOutput(
        fullname=str(obj.get("fullname", args.designation)),
        designation=obj.get("des"),
        spkid=obj.get("spkid"),
        kind=obj.get("kind"),
        orbit_class=oc.get("name") if isinstance(oc, dict) else None,
        neo=obj.get("neo"),
        pha=obj.get("pha"),
        epoch_jd=orbit.get("epoch"),
        moid_au=to_float(orbit.get("moid")),
        elements=elements,
        physical=phys,
        close_approaches=cas,
        notes=notes(ctx, SVC, "Elements are heliocentric ecliptic J2000 at epoch (TDB)."),
        next_steps=[
            f"nasa_ssd_close_approaches(designation='{obj.get('des', args.designation)}')",
            f"nasa_neo_lookup(asteroid_id='{obj.get('spkid', '')}')",
        ],
        source=source(ctx, SVC),
    )
