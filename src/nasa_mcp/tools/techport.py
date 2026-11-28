# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""NASA TechPort (techport.nasa.gov/api; RESEARCH.md §15)."""

from __future__ import annotations

import datetime as dt
import html
import re
from typing import Any, ClassVar

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError, UpstreamError
from nasa_mcp.models.common import DateStr, NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, parse_date, source, to_int

SVC = "techport"
BASE = "https://techport.nasa.gov/api"
_TAG = re.compile(r"<[^>]+>")


def strip_html(text: Any, n: int = 1500) -> str | None:
    if not text:
        return None
    s = " ".join(html.unescape(_TAG.sub(" ", str(text))).split())
    return s if len(s) <= n else s[: n - 1] + "…"


class ProjectsInput(NasaInput):
    updated_since: DateStr | None = Field(
        None, description="Projects updated on or after this date (default 7 days ago)."
    )
    offset: int = Field(0, ge=0, description="Index of the first project id to return.")
    limit: int = Field(100, ge=1, le=1000, description="Most project ids to return.")


class ProjectRef(NasaOutput):
    project_id: int
    last_updated: str | None = None


class ProjectsOutput(ToolResultBase):
    updated_since: str
    projects: list[ProjectRef]
    page: Page
    budget_list: ClassVar[str | None] = "projects"


@register_tool(
    "nasa_techport_projects",
    title="TechPort projects updated since a date",
    description=(
        "List NASA TechPort technology project ids updated on or after a date (default the "
        "last 7 days), newest first, with their last-updated dates. TechPort's API lists ids "
        "only. Next: call nasa_techport_project(project_id=...) for details."
    ),
    input_model=ProjectsInput,
    output_model=ProjectsOutput,
    surface=SVC,
    endpoints=[f"{BASE}/projects"],
)
async def nasa_techport_projects(args: ProjectsInput, ctx: ToolContext) -> ProjectsOutput:
    since = parse_date(args.updated_since, "updated_since") or (
        ctx.deps.today() - dt.timedelta(days=7)
    )
    payload = await get_json(
        ctx, SVC, f"{BASE}/projects", params={"updatedSince": since.isoformat()}
    )
    refs = [
        ProjectRef(project_id=int(p.get("projectId")), last_updated=p.get("lastUpdated"))
        for p in (payload or {}).get("projects") or []
        if p.get("projectId") is not None
    ]
    refs.sort(key=lambda r: r.last_updated or "", reverse=True)
    kept = refs[args.offset : args.offset + args.limit]
    more = len(refs) > args.offset + len(kept)
    return ProjectsOutput(
        updated_since=since.isoformat(),
        projects=kept,
        page=Page(
            total=len(refs),
            returned=len(kept),
            offset=args.offset,
            limit=args.limit,
            truncated=more,
            next_offset=args.offset + len(kept) if more else None,
            truncated_reason="limit" if more else None,
        ),
        notes=notes(ctx, SVC),
        next_steps=["nasa_techport_project(project_id=...)"],
        source=source(ctx, SVC),
    )


class ProjectInput(NasaInput):
    project_id: int = Field(ge=1, le=10_000_000, description="TechPort project id.")


class ProjectOutput(ToolResultBase):
    project_id: int
    title: str
    status: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    program: str | None = Field(None, description="Program acronym and title.")
    lead_organization: str | None = None
    trl: dict[str, int | None] = Field(
        description="Technology readiness level at begin, current and end (1-9)."
    )
    taxonomy: str | None = Field(None, description="Primary technology taxonomy node.")
    description: str | None = Field(None, description="Plain text, truncated to 1,500 chars.")
    benefits: str | None = None
    states: list[str] = Field(default_factory=list)
    url: str


@register_tool(
    "nasa_techport_project",
    title="One TechPort project",
    description=(
        "Details of one NASA TechPort technology project: title, status, dates, program, lead "
        "organization, technology readiness levels (begin, current, end), primary taxonomy, "
        "plain-text description and benefits, and its TechPort page. "
        "Next: call nasa_techtransfer_search for related patents and software."
    ),
    input_model=ProjectInput,
    output_model=ProjectOutput,
    surface=SVC,
    endpoints=[f"{BASE}/projects/{{project_id}}"],
)
async def nasa_techport_project(args: ProjectInput, ctx: ToolContext) -> ProjectOutput:
    try:
        payload = await get_json(ctx, SVC, f"{BASE}/projects/{args.project_id}", ttl="static")
    except UpstreamError as exc:
        if exc.status in (400, 404):
            raise ToolError(
                "not_found",
                f"No TechPort project {args.project_id}.",
                details={"projectId": args.project_id},
            ) from None
        raise
    p = (payload or {}).get("project") or {}
    if not p:
        raise ToolError("not_found", f"No TechPort project {args.project_id}.")
    prog = p.get("program") or {}
    lead = p.get("leadOrganization") or {}
    tx = p.get("primaryTx") or {}
    return ProjectOutput(
        project_id=args.project_id,
        title=str(p.get("title", "")),
        status=p.get("status"),
        start_date=p.get("startDate"),
        end_date=p.get("endDate"),
        program=" - ".join(x for x in (prog.get("acronym"), prog.get("title")) if x) or None,
        lead_organization=lead.get("organizationName"),
        trl={
            "begin": to_int(p.get("trlBegin")),
            "current": to_int(p.get("trlCurrent")),
            "end": to_int(p.get("trlEnd")),
        },
        taxonomy=" ".join(x for x in (tx.get("code"), tx.get("title")) if x) or None,
        description=strip_html(p.get("description")),
        benefits=strip_html(p.get("benefits"), 800),
        states=[str(s.get("abbreviation")) for s in p.get("states") or [] if s.get("abbreviation")],
        url=f"https://techport.nasa.gov/projects/{args.project_id}",
        notes=notes(ctx, SVC),
        next_steps=["nasa_techtransfer_search(query=...) for licensable patents"],
        source=source(ctx, SVC),
    )
