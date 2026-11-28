# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Astronomy Picture of the Day (science.nasa.gov WordPress API; RESEARCH.md §2).

The legacy ``api.nasa.gov/planetary/apod`` goes offline 2026-12-01 and already returns wrong
content, so nasa-mcp uses ``science.nasa.gov/wp-json/wp/v2/apod-basic`` (no key). Its real
parameters are ``page``, ``per_page`` (<= 25) and ``date_from``/``date_to`` in **YYMMDD**;
one day is ``/apod-basic/{YYMMDD}``. ``url`` there is the article page, so the image comes
from ``hdurl`` and a video's MP4 from the embedded ``basic_html`` (which is then dropped).
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any, ClassVar

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError, UpstreamError
from nasa_mcp.models.common import DateStr, NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, parse_date, source
from nasa_mcp.tools.techport import strip_html

SVC = "apod"
BASE = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"
FIRST = dt.date(1995, 6, 16)
_MP4 = re.compile(r"""<source[^>]+src=["']([^"']+\.mp4)["']""", re.I)
_IFRAME = re.compile(r"""<iframe[^>]+src=["']([^"']+)["']""", re.I)


def yymmdd(d: dt.date) -> str:
    return d.strftime("%y%m%d")


class ApodInput(NasaInput):
    date: DateStr | None = Field(None, description="One day (default: the latest picture).")
    start_date: DateStr | None = Field(None, description="First day of a range (newest first).")
    end_date: DateStr | None = Field(None, description="Last day of a range (default today).")
    page: int = Field(1, ge=1, le=1000, description="Range page (25 per page).")
    include_explanation: bool = Field(True, description="Include the explanation text.")


class Apod(NasaOutput):
    date: str
    title: str
    media_type: str = Field(description="image or video.")
    image_url: str | None = Field(None, description="Full-resolution image (or video still).")
    video_url: str | None = Field(None, description="MP4 or embedded player URL for videos.")
    page_url: str = Field(description="The APOD article on science.nasa.gov.")
    credit: str | None = Field(None, description="Author / copyright holder, plain text.")
    explanation: str | None = None


class ApodOutput(ToolResultBase):
    pictures: list[Apod]
    page: Page | None = None
    budget_list: ClassVar[str | None] = "pictures"


def to_apod(raw: dict[str, Any], explanation: bool) -> Apod:
    html = str(raw.get("basic_html") or "")
    video = None
    if raw.get("media_type") == "video":
        m = _MP4.search(html) or _IFRAME.search(html)
        video = m.group(1) if m else None
    expl = strip_html(raw.get("explanation"), 3000) if explanation else None
    if expl:
        expl = expl.removeprefix("Explanation:").strip()
    credit = strip_html(raw.get("copyright") or raw.get("credit"), 300)
    return Apod(
        date=str(raw.get("date", "")),
        title=strip_html(raw.get("title"), 300) or "",
        media_type=str(raw.get("media_type", "")),
        image_url=raw.get("hdurl") or None,
        video_url=video,
        page_url=str(raw.get("permalink") or raw.get("url") or ""),
        credit=credit,
        explanation=expl,
    )


@register_tool(
    "nasa_apod_get",
    title="Astronomy Picture of the Day",
    description=(
        "NASA's Astronomy Picture of the Day (since 1995-06-16): title, date, image or video "
        "URL, article link, credit and the astronomer's explanation. One day (date), a date "
        "range (25 per page, newest first) or, by default, the latest picture. "
        "Next: show image_url and credit the author named in credit."
    ),
    input_model=ApodInput,
    output_model=ApodOutput,
    surface=SVC,
    endpoints=[BASE, f"{BASE}/{{YYMMDD}}"],
)
async def nasa_apod_get(args: ApodInput, ctx: ToolContext) -> ApodOutput:
    today = ctx.deps.today()
    day = parse_date(args.date, "date")
    if day is not None:
        if not FIRST <= day <= today:
            raise ToolError(
                "invalid_argument",
                f"APOD dates run from {FIRST.isoformat()} to today.",
                details={"date": args.date},
            )
        try:
            raw = await get_json(
                ctx, SVC, f"{BASE}/{yymmdd(day)}", ttl="archive" if day < today else "default"
            )
        except UpstreamError as exc:
            if exc.status == 404:
                raise ToolError(
                    "not_found",
                    f"No APOD for {args.date} (the early archive has gaps).",
                    details={"date": args.date},
                ) from None
            raise
        return ApodOutput(
            pictures=[to_apod(raw, args.include_explanation)],
            notes=notes(ctx, SVC),
            next_steps=[
                "Show image_url with its credit",
                "nasa_apod_get(start_date=..., end_date=...)",
            ],
            source=source(ctx, SVC),
        )
    params: dict[str, Any] = {"page": str(args.page)}
    start = parse_date(args.start_date, "start_date")
    end = parse_date(args.end_date, "end_date")
    if start or end:
        start = max(start or FIRST, FIRST)
        end = min(end or today, today)
        if end < start:
            raise ToolError("invalid_argument", "end_date must not be before start_date.")
        params.update(per_page="25", date_from=yymmdd(start), date_to=yymmdd(end))
    else:
        params["per_page"] = "1"
    raw_list = await get_json(ctx, SVC, BASE, params=params)
    pics = [to_apod(r, args.include_explanation) for r in raw_list or [] if isinstance(r, dict)]
    page = None
    if start and end:
        total_days = (end - start).days + 1
        more = len(pics) == 25 and args.page * 25 < total_days
        page = Page(
            total=None,
            returned=len(pics),
            offset=(args.page - 1) * 25,
            limit=25,
            truncated=more,
            next_offset=args.page * 25 if more else None,
            truncated_reason="limit" if more else None,
        )
    return ApodOutput(
        pictures=pics,
        page=page,
        notes=notes(ctx, SVC, "" if pics else "No APOD entries in that range."),
        next_steps=[
            f"nasa_apod_get(..., page={args.page + 1})"
            if page and page.truncated
            else "nasa_apod_get(date='YYYY-MM-DD')"
        ],
        source=source(ctx, SVC),
    )
