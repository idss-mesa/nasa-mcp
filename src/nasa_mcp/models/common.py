# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Base models, the result envelope and shared input types (DESIGN.md §4.0).

Inputs are snake_case (camelCase also accepted), ``extra="forbid"``, every field
described. Outputs are camelCase and subclass :class:`ToolResultBase`.
Adapted from idss-mesa/neon-mcp ``models/common.py`` (MIT) via weather-station-mcp.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Any, ClassVar, Literal

from pydantic import AliasChoices, AliasGenerator, BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel


def _validation_alias(name: str) -> AliasChoices:
    camel = to_camel(name)
    return AliasChoices(name, camel) if camel != name else AliasChoices(name)


class NasaInput(BaseModel):
    """Base for every tool input."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        str_strip_whitespace=True,
        alias_generator=AliasGenerator(validation_alias=_validation_alias),
    )


class NasaOutput(BaseModel):
    """Base for every output object; dumped ``by_alias`` (camelCase)."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Page(NasaOutput):
    total: int | None = Field(None, description="Total items available.")
    returned: int = Field(description="Items in this result.")
    offset: int = Field(description="Index of the first returned item.")
    limit: int = Field(description="Page size applied.")
    truncated: bool = Field(description="True when more items exist beyond this page.")
    next_offset: int | None = Field(None, description="Offset of the next page.")
    truncated_reason: Literal["limit", "budget"] | None = Field(
        None, description="limit = page size; budget = trimmed to the size budget."
    )


class Resolved(NasaOutput):
    field: str
    input: str
    value: str


class Source(NasaOutput):
    endpoints: list[str] = Field(default_factory=list, description="Upstream URLs (redacted).")
    via: str = Field("local", description="Service ids that answered, comma-separated.")
    cached: bool = False
    derived: list[str] = Field(default_factory=list)
    citation: str | None = Field(None, description="How to credit the data source.")


class ToolResultBase(NasaOutput):
    """Envelope carried by every tool result."""

    resolved: list[Resolved] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    source: Source | None = None

    #: Whether :func:`nasa_mcp.registry.fit_to_budget` may trim the time axis.
    budget_time_axis: ClassVar[bool] = False
    #: Wire name of a top-level list that :func:`~nasa_mcp.registry.fit_to_budget`
    #: trims from the tail when the result is over budget (neon-mcp ``budget_list``).
    budget_list: ClassVar[str | None] = None

    @classmethod
    def trim_time(cls, payload: dict[str, Any], keep: int) -> None:
        """Keep the first ``keep`` time steps in a dumped payload (override per model)."""
        raise NotImplementedError

    @classmethod
    def time_length(cls, payload: dict[str, Any]) -> int:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Shared input types
# ---------------------------------------------------------------------------

DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"
DateStr = Annotated[str, Field(pattern=DATE_PATTERN, description="Date, YYYY-MM-DD (UTC).")]
Offset = Annotated[int, Field(ge=0, description="Index of the first item to return.")]


def check_range(start: dt.date | None, end: dt.date | None, max_days: int | None = None) -> None:
    """Raise ``ValueError`` when ``end`` precedes ``start`` or the span exceeds ``max_days``."""
    if start is None or end is None:
        return
    if end < start:
        raise ValueError("end_date must not be before start_date")
    if max_days is not None and (end - start).days + 1 > max_days:
        raise ValueError(f"the date range may span at most {max_days} days")


class BBox(NasaInput):
    west: float = Field(ge=-180, le=180, description="West longitude (degrees).")
    south: float = Field(ge=-90, le=90, description="South latitude (degrees).")
    east: float = Field(ge=-180, le=180, description="East longitude (degrees).")
    north: float = Field(ge=-90, le=90, description="North latitude (degrees).")

    @model_validator(mode="after")
    def _ordered(self) -> BBox:
        if self.west >= self.east:
            raise ValueError("bbox west must be < east (boxes crossing 180 degrees are refused)")
        if self.south >= self.north:
            raise ValueError("bbox south must be < north")
        return self


class EmptyInput(NasaInput):
    """Tools without arguments."""
