# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""NASA Open Science Data Repository (osdr.nasa.gov; RESEARCH.md §13)."""

from __future__ import annotations

import datetime as dt
from typing import Any, ClassVar, Literal

from pydantic import Field

from nasa_mcp.context import ToolContext
from nasa_mcp.errors import ToolError, UpstreamError
from nasa_mcp.models.common import NasaInput, NasaOutput, Page, ToolResultBase
from nasa_mcp.providers.deps import get_json
from nasa_mcp.registry import register_tool
from nasa_mcp.tools._common import notes, source, to_float
from nasa_mcp.tools.techport import strip_html

SVC = "osdr"
HOST = "https://osdr.nasa.gov"
BASE = f"{HOST}/osdr/data"
OSD_ID = r"^(OSD-)?\d{1,5}$"


def osd_number(value: str) -> str:
    return value.upper().removeprefix("OSD-")


class SearchInput(NasaInput):
    term: str = Field(
        min_length=1, max_length=100, description="Search terms (e.g. 'mouse liver')."
    )
    source_type: Literal["cgene", "nih_geo_gse", "ebi_pride", "mg_rast"] = Field(
        "cgene",
        description="cgene = OSDR/GeneLab studies; or the federated GEO, PRIDE or MG-RAST indexes.",
    )
    offset: int = Field(0, ge=0, le=10_000, description="Index of the first hit.")
    limit: int = Field(10, ge=1, le=25, description="Hits per page (OSDR maximum 25).")


class Study(NasaOutput):
    accession: str
    title: str
    organism: str | None = None
    project_type: str | None = Field(None, description="Spaceflight Study, Ground Study, ...")
    mission: str | None = None
    assay: str | None = Field(None, description="Measurement type and technology.")
    release_date: str | None = None
    description: str | None = None
    url: str | None = None


class SearchOutput(ToolResultBase):
    studies: list[Study]
    page: Page
    budget_list: ClassVar[str | None] = "studies"


def _epoch_date(raw: Any) -> str | None:
    f = to_float(raw)
    if not f:
        return None
    return dt.datetime.fromtimestamp(f, dt.UTC).date().isoformat()


@register_tool(
    "nasa_osdr_search",
    title="Search NASA OSDR space-biology studies",
    description=(
        "Search NASA's Open Science Data Repository (GeneLab and space-biology studies, plus "
        "federated GEO, PRIDE and MG-RAST indexes): accession, title, organism, spaceflight "
        "or ground study, mission, assay type and release date. "
        "Next: call nasa_osdr_study(accession=...) or nasa_osdr_files(accession=...)."
    ),
    input_model=SearchInput,
    output_model=SearchOutput,
    surface=SVC,
    endpoints=[f"{BASE}/search"],
)
async def nasa_osdr_search(args: SearchInput, ctx: ToolContext) -> SearchOutput:
    params = {
        "term": args.term,
        "from": str(args.offset),
        "size": str(args.limit),
        "type": args.source_type,
    }
    payload = await get_json(ctx, SVC, f"{BASE}/search", params=params)
    hits = (payload or {}).get("hits") or {}
    studies = []
    for h in hits.get("hits") or []:
        s = h.get("_source") or {}
        acc = str(s.get("Accession") or s.get("Study Identifier") or h.get("_id") or "")
        mission = (
            (s.get("Mission") or {}).get("Name") if isinstance(s.get("Mission"), dict) else None
        )
        assay = " / ".join(
            x
            for x in (s.get("Study Assay Measurement Type"), s.get("Study Assay Technology Type"))
            if x
        )
        studies.append(
            Study(
                accession=acc,
                title=str(s.get("Study Title") or ""),
                organism=s.get("organism") or None,
                project_type=s.get("Project Type") or None,
                mission=mission or None,
                assay=assay or None,
                release_date=_epoch_date(s.get("Study Public Release Date")),
                description=strip_html(s.get("Study Description"), 400),
                url=f"{HOST}/bio/repo/data/studies/{acc}" if acc.startswith("OSD-") else None,
            )
        )
    total_raw = hits.get("total")
    total = int(total_raw.get("value", 0)) if isinstance(total_raw, dict) else int(total_raw or 0)
    more = total > args.offset + len(studies)
    return SearchOutput(
        studies=studies,
        page=Page(
            total=total,
            returned=len(studies),
            offset=args.offset,
            limit=args.limit,
            truncated=more,
            next_offset=args.offset + len(studies) if more else None,
            truncated_reason="limit" if more else None,
        ),
        notes=notes(ctx, SVC),
        next_steps=["nasa_osdr_study(accession='OSD-...')", "nasa_osdr_files(accession='OSD-...')"],
        source=source(ctx, SVC),
    )


class StudyInput(NasaInput):
    accession: str = Field(pattern=OSD_ID, description="OSD accession, e.g. OSD-87 or 87.")


class StudyOutput(ToolResultBase):
    accession: str
    title: str
    description: str | None = None
    release_date: str | None = None
    factors: list[str] = Field(default_factory=list)
    assays: list[str] = Field(default_factory=list, description="Assay measurement/technology.")
    organisms: list[str] = Field(default_factory=list)
    people: list[str] = Field(default_factory=list)
    publications: list[dict[str, Any]] = Field(default_factory=list)
    url: str


def _term(x: Any) -> str | None:
    if isinstance(x, dict):
        return x.get("annotationValue") or x.get("termName") or None
    return str(x) if x else None


@register_tool(
    "nasa_osdr_study",
    title="One OSDR study",
    description=(
        "ISA-Tab metadata of one OSDR study: title, description, release date, experimental "
        "factors, assays, organisms, investigators and publications (title, DOI, PubMed). "
        "Next: call nasa_osdr_files(accession=...) for downloadable data files."
    ),
    input_model=StudyInput,
    output_model=StudyOutput,
    surface=SVC,
    endpoints=[f"{BASE}/osd/meta/{{n}}"],
)
async def nasa_osdr_study(args: StudyInput, ctx: ToolContext) -> StudyOutput:
    n = osd_number(args.accession)
    acc = f"OSD-{n}"
    try:
        payload = await get_json(ctx, SVC, f"{BASE}/osd/meta/{n}", ttl="static")
    except UpstreamError as exc:
        if exc.status == 404:
            raise ToolError("not_found", f"No OSDR study {acc}.") from None
        raise
    inv = ((payload or {}).get("study") or {}).get(acc)
    if not inv:
        raise ToolError("not_found", f"No OSDR study {acc}.", details={"accession": acc})
    st = (inv.get("studies") or [{}])[0]
    organisms: list[str] = []
    for src in (st.get("materials") or {}).get("sources") or []:
        for ch in src.get("characteristics") or []:
            cat = (ch.get("category") or {}).get("characteristicType") or {}
            if "organism" in str(_term(cat) or "").lower():
                val = _term(ch.get("value"))
                if val and val not in organisms:
                    organisms.append(val)
    assays = []
    for a in st.get("assays") or []:
        label = " / ".join(
            x for x in (_term(a.get("measurementType")), _term(a.get("technologyType"))) if x
        )
        if label and label not in assays:
            assays.append(label)
    people = [
        " ".join(x for x in (p.get("firstName"), p.get("lastName")) if x)
        for p in (st.get("people") or inv.get("people") or [])
    ]
    pubs = [
        {k: p.get(k) for k in ("title", "doi", "pubMedID", "authorList") if p.get(k)}
        for p in (st.get("publications") or inv.get("publications") or [])
    ]
    return StudyOutput(
        accession=acc,
        title=str(st.get("title", "")),
        description=strip_html(st.get("description")),
        release_date=st.get("publicReleaseDate"),
        factors=[
            str(_term(f.get("factorType")) or f.get("factorName")) for f in st.get("factors") or []
        ],
        assays=assays,
        organisms=organisms,
        people=[p for p in people if p][:20],
        publications=pubs[:10],
        url=f"{HOST}/bio/repo/data/studies/{acc}",
        notes=notes(ctx, SVC),
        next_steps=[f"nasa_osdr_files(accession='{acc}')"],
        source=source(ctx, SVC),
    )


class FilesInput(NasaInput):
    accession: str = Field(pattern=OSD_ID, description="OSD accession, e.g. OSD-87.")
    category: str | None = Field(
        None, max_length=80, description="Only files whose category contains this text."
    )
    limit: int = Field(50, ge=1, le=500, description="Most files to return.")


class DataFile(NasaOutput):
    file_name: str
    category: str | None = None
    subcategory: str | None = None
    size_bytes: int | None = None
    restricted: bool = False
    url: str


class FilesOutput(ToolResultBase):
    accession: str
    file_count: int
    files: list[DataFile]
    budget_list: ClassVar[str | None] = "files"


@register_tool(
    "nasa_osdr_files",
    title="OSDR study data files",
    description=(
        "List the data files of one OSDR study (metadata archives, raw and processed GeneLab "
        "data) with category, size and a download URL, optionally filtered by category. "
        "Next: give the user the URLs; large files should be fetched outside the chat."
    ),
    input_model=FilesInput,
    output_model=FilesOutput,
    surface=SVC,
    endpoints=[f"{BASE}/osd/files/{{n}}"],
)
async def nasa_osdr_files(args: FilesInput, ctx: ToolContext) -> FilesOutput:
    n = osd_number(args.accession)
    acc = f"OSD-{n}"
    payload = await get_json(ctx, SVC, f"{BASE}/osd/files/{n}", ttl="static")
    entry = ((payload or {}).get("studies") or {}).get(acc)
    if not entry:
        raise ToolError("not_found", f"No files for OSDR study {acc}.", details={"accession": acc})
    files = []
    for f in entry.get("study_files") or []:
        cat = f.get("category")
        if args.category and args.category.lower() not in str(cat or "").lower():
            continue
        remote = str(f.get("remote_url") or "")
        files.append(
            DataFile(
                file_name=str(f.get("file_name", "")),
                category=cat,
                subcategory=f.get("subcategory") or None,
                size_bytes=f.get("file_size"),
                restricted=bool(f.get("restricted")),
                url=HOST + remote if remote.startswith("/") else remote,
            )
        )
    return FilesOutput(
        accession=acc,
        file_count=int(entry.get("file_count") or len(files)),
        files=files[: args.limit],
        notes=notes(ctx, SVC),
        next_steps=[f"nasa_osdr_study(accession='{acc}') for the study design"],
        source=source(ctx, SVC),
    )
