"""Strict helpers for A4 signing gate. No purchase, install, or OBS I/O."""

from __future__ import annotations


class ProtocolError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ProtocolError(message)


def as_bool(value: object, *, label: str) -> bool:
    if type(value) is not bool:
        raise ProtocolError(f"{label} must be bool")
    return value


def as_str(value: object, *, label: str) -> str:
    if type(value) is not str or value == "":
        raise ProtocolError(f"{label} must be non-empty str")
    return value
