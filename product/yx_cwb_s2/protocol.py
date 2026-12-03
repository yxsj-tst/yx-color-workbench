"""Shared validation helpers for S2 (no OBS I/O)."""

from __future__ import annotations

import math


class ProtocolError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ProtocolError(message)


def exact_fields(obj: dict, fields: set[str], label: str) -> None:
    require(type(obj) is dict, f"{label} must be an object")
    require(set(obj) == fields, f"{label}: missing or unexpected fields")


def as_number(value: object, *, label: str) -> float:
    require(type(value) is int or type(value) is float, f"{label} must be a number")
    require(math.isfinite(float(value)), f"{label} must be finite")
    number = float(value)
    if number == 0.0:
        return 0.0  # collapse -0.0
    return number


def as_bool(value: object, *, label: str) -> bool:
    require(type(value) is bool, f"{label} must be bool")
    return value


def rgb_triple(value: object, *, label: str) -> tuple[float, float, float]:
    require(type(value) is list and len(value) == 3, f"{label} must be an RGB triple")
    return (
        as_number(value[0], label=f"{label}[0]"),
        as_number(value[1], label=f"{label}[1]"),
        as_number(value[2], label=f"{label}[2]"),
    )
