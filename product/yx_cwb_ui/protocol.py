"""UI package protocol helpers and dependency pins."""

from __future__ import annotations


class ProtocolError(ValueError):
    """Fail-closed UI protocol error."""


# Pinned for reproducible installs; keep in sync with requirements-ui.txt.
PYSIDE6_PACKAGE = "PySide6"
PYSIDE6_VERSION = "6.8.1"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ProtocolError(message)


def as_bool(value: object, *, label: str) -> bool:
    if type(value) is not bool:
        raise ProtocolError(f"{label} must be bool")
    return value
