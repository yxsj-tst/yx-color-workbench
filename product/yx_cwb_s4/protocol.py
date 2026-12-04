"""Strict value helpers for S4. No I/O."""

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


def as_int(value: object, *, label: str, minimum: int | None = None, maximum: int | None = None) -> int:
    if type(value) is not int or isinstance(value, bool):
        raise ProtocolError(f"{label} must be int")
    if minimum is not None and value < minimum:
        raise ProtocolError(f"{label} out of range")
    if maximum is not None and value > maximum:
        raise ProtocolError(f"{label} out of range")
    return value
