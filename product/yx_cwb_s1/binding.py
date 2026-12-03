"""Stable binding identity (P3/P7 S1). No OBS calls."""

from __future__ import annotations

import uuid
from typing import Mapping

BINDING_FIELDS = (
    "installation_id",
    "obs_context_id",
    "obs_source_uuid",
    "filter_instance_id",
)


class BindingError(ValueError):
    pass


def _canonical_uuid(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise BindingError(f"{field} must be text UUID")
    try:
        canonical = str(uuid.UUID(value))
    except (ValueError, AttributeError) as exc:
        raise BindingError(f"{field} invalid UUID") from exc
    if value != canonical:
        raise BindingError(f"{field} must be canonical UUID text")
    return canonical


def validate_binding(value: Mapping[str, object]) -> dict[str, str]:
    if type(value) is not dict:
        raise BindingError("binding must be an object")
    if set(value) != set(BINDING_FIELDS):
        raise BindingError("binding missing or unexpected fields")
    return {field: _canonical_uuid(value[field], field) for field in BINDING_FIELDS}
