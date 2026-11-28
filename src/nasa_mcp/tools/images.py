# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""NASA Image and Video Library (images-api.nasa.gov; RESEARCH.md §10)."""

from __future__ import annotations

from typing import Any, ClassVar, Literal
from urllib.parse import quote

from pydantic import Field, model_validator

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError, UpstreamError
from nasa_mcp.models.common import NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, source

SVC = "images"
BASE = "https://images-api.nasa.gov"
NASA_ID = r"^[A-Za-z0-9_.\-]{1,120}$"


class SearchInput(NasaInput):
    q: str | None = Field(None, max_length=200, description="Free-text search terms.")
    media_type: list[Literal["image", "video", "audio"]] | None = Field(
        None, min_length=1, description="Media types to include (default all)."
    )
    center: str | None = Field(None, max_length=20, description="NASA center, e.g. JPL, GSFC, KSC.")
    keywords: list[str] | None = Field(
        None, max_length=10, description="Every keyword must match (e.g. ['mars', 'rover'])."
    )
    photographer: str | None = Field(None, max_length=100, description="Photographer name.")
    year_start: int | None = Field(None, ge=1900, le=2100, description="First year created.")
    year_end: int | None = Field(None, ge=1900, le=2100, description="Last year created.")
    page: int = Field(1, ge=1, le=100, description="Result page (1-based).")
    page_size: int = Field(20, ge=1, le=100, description="Items per page.")

    @model_validator(mode="after")
    def _something(self) -> SearchInput:
        if not (self.q or self.keywords or self.center or self.photographer):
            raise ValueError("give q, keywords, center or photographer")
        if self.year_start and self.year_end and self.year_end < self.year_start:
            raise ValueError("year_end must not be before year_start")
        return self


class MediaItem(NasaOutput):
    nasa_id: str
    title: str
    media_type: str
    date_created: str | None = None
    center: str | None = None
    description: str | None = Field(None, description="Truncated to 500 characters.")
    keywords: list[str] = Field(default_factory=list)
    photographer: str | None = None
    preview_url: str | None = Field(None, description="Thumbnail image URL.")
    asset_manifest_url: str | None = Field(None, description="JSON list of every file.")


class SearchOutput(ToolResultBase):
    items: list[MediaItem]
    page: Page
    budget_list: ClassVar[str | None] = "items"


def _clip(text: Any, n: int = 500) -> str | None:
    if not text:
        return None
    s = str(text).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


@register_tool(
    "nasa_images_search",
    title="Search the NASA Image and Video Library",
    description=(
        "Search images.nasa.gov (NASA's image, video and audio archive) by text, keywords, "
        "center, photographer, media type and year range. Returns nasa_id, title, date, "
        "center, a short description, keywords and a preview thumbnail URL per item. "
        "Next: call nasa_images_asset(nasa_id=...) for full-resolution file URLs."
    ),
    input_model=SearchInput,
    output_model=SearchOutput,
    surface=SVC,
    endpoints=[f"{BASE}/search"],
)
async def nasa_images_search(args: SearchInput, ctx: ToolContext) -> SearchOutput:
    params: dict[str, Any] = {"page": str(args.page), "page_size": str(args.page_size)}
    if args.q:
        params["q"] = args.q
    if args.media_type:
        params["media_type"] = ",".join(args.media_type)
    if args.center:
        params["center"] = args.center
    if args.keywords:
        params["keywords"] = ",".join(args.keywords)
    if args.photographer:
        params["photographer"] = args.photographer
    if args.year_start:
        params["year_start"] = str(args.year_start)
    if args.year_end:
        params["year_end"] = str(args.year_end)
    payload = await get_json(ctx, SVC, f"{BASE}/search", params=params)
    coll = payload.get("collection") or {}
    items = []
    for it in coll.get("items") or []:
        data = (it.get("data") or [{}])[0]
        preview = next(
            (lk.get("href") for lk in it.get("links") or [] if lk.get("rel") == "preview"), None
        )
        items.append(
            MediaItem(
                nasa_id=str(data.get("nasa_id", "")),
                title=str(data.get("title", "")),
                media_type=str(data.get("media_type", "")),
                date_created=data.get("date_created"),
                center=data.get("center"),
                description=_clip(data.get("description")),
                keywords=[str(k) for k in data.get("keywords") or []][:15],
                photographer=data.get("photographer") or data.get("secondary_creator"),
                preview_url=https(preview) if preview else None,
                asset_manifest_url=https(it["href"]) if it.get("href") else None,
            )
        )
    total = int((coll.get("metadata") or {}).get("total_hits") or 0)
    offset = (args.page - 1) * args.page_size
    more = total > offset + len(items)
    return SearchOutput(
        items=items,
        page=Page(
            total=total,
            returned=len(items),
            offset=offset,
            limit=args.page_size,
            truncated=more,
            next_offset=offset + len(items) if more else None,
            truncated_reason="limit" if more else None,
        ),
        notes=notes(ctx, SVC, "Search pages stop at 10,000 hits; narrow with years or keywords."),
        next_steps=[
            "nasa_images_asset(nasa_id=...) for original-resolution files",
            f"nasa_images_search(..., page={args.page + 1})" if more else "refine the query",
        ],
        source=source(ctx, SVC),
    )


class AssetInput(NasaInput):
    nasa_id: str = Field(pattern=NASA_ID, description="nasa_id from nasa_images_search.")
    include_metadata: bool = Field(
        False, description="Also fetch the AVAIL:* catalog metadata (one more request)."
    )


class AssetFile(NasaOutput):
    url: str
    variant: str = Field(description="orig, large, medium, small, thumb, srt, vtt, json ...")


class AssetOutput(ToolResultBase):
    nasa_id: str
    files: list[AssetFile]
    metadata: dict[str, Any] | None = Field(
        None, description="AVAIL:* fields (title, description, keywords, center, dates...)."
    )


def https(url: str) -> str:
    """The library still emits ``http://`` asset links; the same paths serve over https."""
    return "https://" + url[len("http://") :] if url.startswith("http://") else url


def _variant(url: str) -> str:
    name = url.rsplit("/", 1)[-1]
    stem, _, ext = name.rpartition(".")
    if "~" in stem:
        return stem.rsplit("~", 1)[-1]
    return ext or "file"


@register_tool(
    "nasa_images_asset",
    title="NASA Image Library asset files",
    description=(
        "List every file of one Image and Video Library item (original, large, medium, small "
        "and thumbnail renditions, video encodings, captions) as URLs, optionally with its "
        "AVAIL:* catalog metadata. Next: give the user the orig or large URL; credit NASA."
    ),
    input_model=AssetInput,
    output_model=AssetOutput,
    surface=SVC,
    endpoints=[f"{BASE}/asset/{{nasa_id}}", f"{BASE}/metadata/{{nasa_id}}"],
)
async def nasa_images_asset(args: AssetInput, ctx: ToolContext) -> AssetOutput:
    nid = quote(args.nasa_id, safe="")
    try:
        payload = await get_json(ctx, SVC, f"{BASE}/asset/{nid}", ttl="archive")
    except UpstreamError as exc:
        if exc.status == 404:
            raise ToolError(
                "not_found", f"No Image Library item {args.nasa_id!r}.", details={"nasaId": nid}
            ) from None
        raise
    files = [
        AssetFile(url=https(str(i.get("href"))), variant=_variant(str(i.get("href"))))
        for i in (payload.get("collection") or {}).get("items") or []
        if i.get("href")
    ]
    meta: dict[str, Any] | None = None
    if args.include_metadata:
        loc = await get_json(ctx, SVC, f"{BASE}/metadata/{nid}", ttl="archive")
        url = loc.get("location") if isinstance(loc, dict) else None
        if url:
            raw = await get_json(ctx, SVC, https(str(url)), ttl="archive")
            if isinstance(raw, dict):
                meta = {k: v for k, v in raw.items() if k.startswith("AVAIL:")}
    return AssetOutput(
        nasa_id=args.nasa_id,
        files=files,
        metadata=meta,
        notes=notes(ctx, SVC),
        next_steps=["Share the ~orig or ~large URL and credit NASA (see source.citation)."],
        source=source(ctx, SVC),
    )
