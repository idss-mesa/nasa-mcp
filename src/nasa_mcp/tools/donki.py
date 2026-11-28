# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""DONKI space weather (ccmc.gsfc.nasa.gov/DONKI-API; RESEARCH.md §4).

The api.nasa.gov ``/DONKI`` proxy answers 404 for every type (it adds a trailing slash the new
backend rejects), so nasa-mcp calls CCMC's DONKI-API directly; no key is needed. Responses are
read as text and decoded here so an empty body and ``[]`` both mean "no events".
Each event type has its own id and time fields; :data:`TYPES` maps them onto one
:class:`DonkiEvent` shape and keeps a few type-specific details.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, ClassVar, Literal

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import UpstreamError
from nasa_mcp.models.common import DateStr, NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import TTLClass, get_text
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import date_window, notes, source

SVC = "donki"
BASE = "https://ccmc.gsfc.nasa.gov/DONKI-API/get"

EventType = Literal[
    "FLR", "CME", "CMEAnalysis", "GST", "IPS", "SEP", "MPC", "RBE", "HSS", "WSAEnlilSimulations"
]


@dataclass(frozen=True)
class TypeSpec:
    title: str
    id_key: str
    time_key: str
    details: tuple[str, ...]


TYPES: dict[str, TypeSpec] = {
    "FLR": TypeSpec("Solar flare", "flrID", "beginTime",
                    ("peakTime", "endTime", "classType", "sourceLocation", "activeRegionNum")),
    "CME": TypeSpec("Coronal mass ejection", "activityID", "startTime",
                    ("sourceLocation", "activeRegionNum", "note")),
    "CMEAnalysis": TypeSpec("CME analysis", "associatedCMEID", "time21_5",
                            ("speed", "halfAngle", "latitude", "longitude", "type",
                             "isMostAccurate", "catalog", "note")),
    "GST": TypeSpec("Geomagnetic storm", "gstID", "startTime", ()),
    "IPS": TypeSpec("Interplanetary shock", "activityID", "eventTime", ("location", "catalog")),
    "SEP": TypeSpec("Solar energetic particle event", "sepID", "eventTime", ()),
    "MPC": TypeSpec("Magnetopause crossing", "mpcID", "eventTime", ()),
    "RBE": TypeSpec("Radiation belt enhancement", "rbeID", "eventTime", ()),
    "HSS": TypeSpec("High-speed solar wind stream", "hssID", "eventTime", ()),
    "WSAEnlilSimulations": TypeSpec("WSA-ENLIL simulation", "simulationID",
                                    "modelCompletionTime",
                                    ("au", "estimatedShockArrivalTime", "estimatedDuration",
                                     "rmin_re", "kp_18", "kp_90", "kp_135", "kp_180",
                                     "isEarthGB")),
}  # fmt: skip


def decode(text: str, endpoint: str) -> list[dict[str, Any]]:
    if not text.strip():
        return []
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise UpstreamError(
            "parse", f"{endpoint} did not return JSON", provider=SVC, host="ccmc.gsfc.nasa.gov"
        ) from None
    if not isinstance(data, list):
        raise UpstreamError("drift", f"{endpoint} did not return a list", provider=SVC)
    return [d for d in data if isinstance(d, dict)]


class EventsInput(NasaInput):
    event_type: EventType = Field(
        description="FLR flares, CME, CMEAnalysis, GST geomagnetic storms, IPS interplanetary "
        "shocks, SEP, MPC magnetopause crossings, RBE radiation belt enhancements, HSS "
        "high-speed streams, WSAEnlilSimulations."
    )
    start_date: DateStr | None = Field(None, description="First day (default end_date - 29 days).")
    end_date: DateStr | None = Field(None, description="Last day (default today).")
    most_accurate_only: bool = Field(
        True, description="CMEAnalysis only: keep the most accurate analysis per CME."
    )
    limit: int = Field(50, ge=1, le=500, description="Most events to return (newest first).")


class DonkiEvent(NasaOutput):
    id: str
    type: str
    time: str | None = Field(None, description="Start, begin or event time (UTC, ISO 8601).")
    link: str | None = Field(None, description="DONKI web page for the event.")
    details: dict[str, Any] = Field(default_factory=dict)
    kp_index: list[dict[str, Any]] | None = Field(
        None, description="GST only: observed Kp values with time and source."
    )
    cme_analysis: dict[str, Any] | None = Field(
        None, description="CME only: the most accurate analysis (speed km/s, half-angle deg...)."
    )
    instruments: list[str] = Field(default_factory=list)
    linked_events: list[str] = Field(default_factory=list)


class EventsOutput(ToolResultBase):
    event_type: str
    title: str
    window: dict[str, str]
    events: list[DonkiEvent]
    page: Page
    budget_list: ClassVar[str | None] = "events"


def to_event(kind: str, raw: dict[str, Any]) -> DonkiEvent:
    spec = TYPES[kind]
    details = {k: raw[k] for k in spec.details if raw.get(k) not in (None, "")}
    kp = None
    if kind == "GST":
        kp = [
            {"observedTime": k.get("observedTime"), "kpIndex": k.get("kpIndex"),
             "source": k.get("source")}
            for k in raw.get("allKpIndex") or []
        ]  # fmt: skip
        if kp:
            details["maxKp"] = max((k["kpIndex"] or 0) for k in kp)
    analysis = None
    if kind == "CME":
        analyses = raw.get("cmeAnalyses") or []
        best = next(
            (a for a in analyses if a.get("isMostAccurate")), analyses[0] if analyses else None
        )
        if best:
            analysis = {
                k: best.get(k)
                for k in ("time21_5", "latitude", "longitude", "halfAngle", "speed", "type")
                if best.get(k) is not None
            }
            analysis["earthDirected"] = any(
                (e.get("isEarthGB") or e.get("isEarthMinorImpact"))
                for e in (best.get("enlilList") or [])
            )
    return DonkiEvent(
        id=str(raw.get(spec.id_key) or raw.get("activityID") or raw.get("link") or ""),
        type=kind,
        time=raw.get(spec.time_key),
        link=raw.get("link"),
        details=details,
        kp_index=kp,
        cme_analysis=analysis,
        instruments=[
            str(i.get("displayName")) for i in raw.get("instruments") or [] if isinstance(i, dict)
        ],
        linked_events=[
            str(e.get("activityID")) for e in raw.get("linkedEvents") or [] if isinstance(e, dict)
        ],
    )


@register_tool(
    "nasa_donki_events",
    title="DONKI space-weather events",
    description=(
        "Space-weather events from NASA's DONKI database for a date window (default the last "
        "30 days): solar flares (class, peak time), CMEs (speed, half-angle, Earth-directed "
        "flag), geomagnetic storms (Kp), interplanetary shocks, SEP, magnetopause crossings, "
        "radiation belt enhancements, high-speed streams and WSA-ENLIL runs, with links. "
        "Next: call nasa_donki_notifications for forecaster reports."
    ),
    input_model=EventsInput,
    output_model=EventsOutput,
    surface=SVC,
    endpoints=[f"{BASE}/{{event_type}}"],
)
async def nasa_donki_events(args: EventsInput, ctx: ToolContext) -> EventsOutput:
    start, end = date_window(ctx, args.start_date, args.end_date, default_days=30, max_days=366)
    params: dict[str, Any] = {"startDate": start.isoformat(), "endDate": end.isoformat()}
    if args.event_type == "CMEAnalysis":
        params["mostAccurateOnly"] = "true" if args.most_accurate_only else "false"
    url = f"{BASE}/{args.event_type}"
    ttl: TTLClass = "archive" if end < ctx.deps.today() else "default"
    raw = decode(await get_text(ctx, SVC, url, params=params, ttl=ttl), args.event_type)
    events = [to_event(args.event_type, r) for r in raw]
    events.sort(key=lambda e: e.time or "", reverse=True)
    kept = events[: args.limit]
    return EventsOutput(
        event_type=args.event_type,
        title=TYPES[args.event_type].title,
        window={"startDate": start.isoformat(), "endDate": end.isoformat()},
        events=kept,
        page=Page(
            total=len(events),
            returned=len(kept),
            offset=0,
            limit=args.limit,
            truncated=len(events) > len(kept),
            truncated_reason="limit" if len(events) > len(kept) else None,
        ),
        notes=notes(ctx, SVC, "" if events else "No events of this type in the window."),
        next_steps=[
            "nasa_donki_notifications(days=7)",
            "nasa_donki_events(event_type='GST') for geomagnetic storms",
        ],
        source=source(ctx, SVC),
    )


class NotificationsInput(NasaInput):
    days: int | None = Field(
        None, ge=1, le=30, description="The last N days (default 7). Ignored with start_date."
    )
    start_date: DateStr | None = Field(None, description="First day (window at most 30 days).")
    end_date: DateStr | None = Field(None, description="Last day (default today).")
    type: Literal["all", "FLR", "SEP", "CME", "IPS", "MPC", "GST", "RBE", "report"] = Field(
        "all", description="Notification type; report = weekly summaries."
    )
    include_body: bool = Field(
        False, description="Include each message body (truncated to 2,000 characters)."
    )
    limit: int = Field(20, ge=1, le=200, description="Most notifications to return.")


class Notification(NasaOutput):
    message_id: str
    message_type: str
    issue_time: str
    url: str
    summary: str | None = Field(None, description="The message's Summary section, if present.")
    body: str | None = None


class NotificationsOutput(ToolResultBase):
    window: dict[str, str]
    notifications: list[Notification]
    page: Page
    budget_list: ClassVar[str | None] = "notifications"


def _summary(body: str) -> str | None:
    marker = "## Summary:"
    if marker not in body:
        return None
    rest = body.split(marker, 1)[1]
    end = rest.find("##")
    return " ".join((rest[:end] if end >= 0 else rest).split())[:600] or None


@register_tool(
    "nasa_donki_notifications",
    title="DONKI forecaster notifications",
    description=(
        "Space-weather notifications issued by the Moon to Mars Space Weather Analysis Office "
        "(via DONKI): flare, CME, SEP, shock, storm and weekly report messages with issue time, "
        "a short summary and the message URL. Default: the last 7 days; window at most 30 days. "
        "Next: call nasa_donki_events for the structured event records."
    ),
    input_model=NotificationsInput,
    output_model=NotificationsOutput,
    surface=SVC,
    endpoints=[f"{BASE}/notifications"],
)
async def nasa_donki_notifications(
    args: NotificationsInput, ctx: ToolContext
) -> NotificationsOutput:
    default = args.days or 7
    start, end = date_window(ctx, args.start_date, args.end_date, default_days=default, max_days=30)
    params = {"startDate": start.isoformat(), "endDate": end.isoformat(), "type": args.type}
    raw = decode(await get_text(ctx, SVC, f"{BASE}/notifications", params=params), "notifications")
    out = []
    for r in raw:
        body = str(r.get("messageBody") or "")
        out.append(
            Notification(
                message_id=str(r.get("messageID", "")),
                message_type=str(r.get("messageType", "")),
                issue_time=str(r.get("messageIssueTime", "")),
                url=str(r.get("messageURL", "")),
                summary=_summary(body),
                body=body[:2000] if args.include_body else None,
            )
        )
    out.sort(key=lambda n: n.issue_time, reverse=True)
    kept = out[: args.limit]
    return NotificationsOutput(
        window={"startDate": start.isoformat(), "endDate": end.isoformat()},
        notifications=kept,
        page=Page(
            total=len(out),
            returned=len(kept),
            offset=0,
            limit=args.limit,
            truncated=len(out) > len(kept),
            truncated_reason="limit" if len(out) > len(kept) else None,
        ),
        notes=notes(ctx, SVC),
        next_steps=["nasa_donki_events(event_type='FLR')", "nasa_donki_events(event_type='CME')"],
        source=source(ctx, SVC),
    )
