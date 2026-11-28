# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""NASA TechTransfer (technology.nasa.gov/api; RESEARCH.md §7).

``api.nasa.gov/techtransfer`` now redirects to the documentation page (the query is lost), so
nasa-mcp calls ``technology.nasa.gov/api/query/{category}/{term}`` directly (no key). Every
match comes back at once as 13-element positional rows; the server pages them locally.
"""

from __future__ import annotations

from typing import Any, ClassVar, Literal
from urllib.parse import quote

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.models.common import NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, source, to_float
from nasa_mcp.tools.techport import strip_html

SVC = "techtransfer"
BASE = "https://technology.nasa.gov/api/query"


class SearchInput(NasaInput):
    query: str = Field(
        min_length=2, max_length=60, pattern=r"^[A-Za-z0-9 .\-]+$", description="Search term."
    )
    category: Literal["patent", "patent_issued", "software", "spinoff"] = Field(
        "patent", description="patent (available to license), patent_issued, software, spinoff."
    )
    offset: int = Field(0, ge=0, description="Index of the first result.")
    limit: int = Field(10, ge=1, le=100, description="Most results to return.")


class TechItem(NasaOutput):
    id: str = Field(description="Case number (patents, software) or spinoff id.")
    title: str
    description: str | None = Field(None, description="Plain text, truncated to 600 chars.")
    category: str | None = None
    center: str | None = Field(None, description="NASA center, e.g. GRC, GSFC, JPL.")
    release_type: str | None = Field(None, description="Software: Open Source, General Public...")
    url: str | None = None
    image_url: str | None = None
    score: float | None = Field(None, description="Relevance score.")


class SearchOutput(ToolResultBase):
    category: str
    items: list[TechItem]
    page: Page
    budget_list: ClassVar[str | None] = "items"


def _s(row: list[Any], i: int) -> str | None:
    v = row[i] if len(row) > i else None
    return str(v).strip() or None if v not in (None, "") else None


def to_item(row: list[Any], category: str) -> TechItem:
    software = category == "software"
    return TechItem(
        id=_s(row, 1) or _s(row, 0) or "",
        title=strip_html(_s(row, 2), 300) or "",
        description=strip_html(_s(row, 3), 600),
        category=_s(row, 5),
        center=_s(row, 9),
        release_type=_s(row, 6) if software else None,
        url=_s(row, 8) if software else None,
        image_url=_s(row, 10),
        score=to_float(row[12]) if len(row) > 12 else None,
    )


@register_tool(
    "nasa_techtransfer_search",
    title="NASA TechTransfer patents, software and spinoffs",
    description=(
        "Search NASA's Technology Transfer portfolio: patents available to license, issued "
        "patents, free NASA software and Spinoff stories. Returns case number, title, plain-text "
        "description, category, NASA center and (software) release type and URL, by relevance. "
        "Next: open https://technology.nasa.gov/ to request a license."
    ),
    input_model=SearchInput,
    output_model=SearchOutput,
    surface=SVC,
    endpoints=[f"{BASE}/{{category}}/{{query}}"],
)
async def nasa_techtransfer_search(args: SearchInput, ctx: ToolContext) -> SearchOutput:
    url = f"{BASE}/{args.category}/{quote(args.query, safe='')}"
    payload = await get_json(ctx, SVC, url, ttl="static")
    rows = [r for r in (payload or {}).get("results") or [] if isinstance(r, list)]
    items = [to_item(r, args.category) for r in rows]
    kept = items[args.offset : args.offset + args.limit]
    more = len(items) > args.offset + len(kept)
    return SearchOutput(
        category=args.category,
        items=kept,
        page=Page(
            total=len(items),
            returned=len(kept),
            offset=args.offset,
            limit=args.limit,
            truncated=more,
            next_offset=args.offset + len(kept) if more else None,
            truncated_reason="limit" if more else None,
        ),
        notes=notes(ctx, SVC),
        next_steps=[
            f"nasa_techtransfer_search(query='{args.query}', offset={args.offset + len(kept)})"
            if more
            else "nasa_techport_projects() for current technology projects"
        ],
        source=source(ctx, SVC),
    )
