"""Shared validation helpers for S3 (no UI / OBS I/O)."""

from __future__ import annotations


class ProtocolError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ProtocolError(message)


def as_bool(value: object, *, label: str) -> bool:
    require(type(value) is bool, f"{label} must be bool")
    return value
