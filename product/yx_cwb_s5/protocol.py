"""Strict helpers for S5. No I/O beyond caller-provided bytes."""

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


def as_str(value: object, *, label: str, allow_empty: bool = False) -> str:
    if type(value) is not str:
        raise ProtocolError(f"{label} must be str")
    if not allow_empty and value == "":
        raise ProtocolError(f"{label} must be non-empty")
    return value


def as_int(value: object, *, label: str, minimum: int | None = None, maximum: int | None = None) -> int:
    if type(value) is not int or isinstance(value, bool):
        raise ProtocolError(f"{label} must be int")
    if minimum is not None and value < minimum:
        raise ProtocolError(f"{label} out of range")
    if maximum is not None and value > maximum:
        raise ProtocolError(f"{label} out of range")
    return value


def exact_fields(obj: object, expected: set[str], label: str) -> dict:
    if type(obj) is not dict:
        raise ProtocolError(f"{label} must be object")
    keys = set(obj.keys())
    if keys != expected:
        raise ProtocolError(f"{label} fields mismatch")
    return obj
