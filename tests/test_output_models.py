# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Results are dumped with ``exclude_none=True``: a nullable output field must have a default,
or a ``null`` value would vanish from the payload while the outputSchema still requires it
(the bug daymet-mcp found after its build)."""

from __future__ import annotations

import types
import typing

from pydantic import BaseModel

from nasa_mcp import tools as _tools  # noqa: F401  (registration)
from nasa_mcp.registry import get_registered_tools


def _models(model: type[BaseModel], seen: set[type[BaseModel]]) -> None:
    if model in seen:
        return
    seen.add(model)
    for field in model.model_fields.values():
        stack: list[object] = [field.annotation]
        while stack:
            ann = stack.pop()
            if isinstance(ann, type) and issubclass(ann, BaseModel):
                _models(ann, seen)
            stack.extend(typing.get_args(ann))


def _nullable(ann: object) -> bool:
    origin = typing.get_origin(ann)
    if origin in (typing.Union, types.UnionType):
        return type(None) in typing.get_args(ann)
    return ann is None or ann is type(None)


def test_nullable_output_fields_have_defaults() -> None:
    seen: set[type[BaseModel]] = set()
    for spec in get_registered_tools():
        _models(spec.output_model, seen)
    offenders = [
        f"{m.__name__}.{name}"
        for m in seen
        for name, f in m.model_fields.items()
        if f.is_required() and _nullable(f.annotation)
    ]
    assert not offenders, offenders
