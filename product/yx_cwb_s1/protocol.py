"""Shared protocol helpers for S1 command codecs. No OBS I/O."""

from __future__ import annotations

import json
import re
import uuid

MAX_BYTES = 65536


class ProtocolError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ProtocolError(message)


def exact_fields(value: object, expected: set[str]) -> None:
    require(type(value) is dict and set(value) == expected, "missing or unexpected fields")


def identifier(value: object) -> None:
    require(type(value) is str, "UUID must be text")
    try:
        canonical = str(uuid.UUID(value))
    except (ValueError, AttributeError) as exc:
        raise ProtocolError("invalid UUID") from exc
    require(value == canonical, "UUID must be canonical")


def digest(value: object) -> None:
    require(
        type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
        "invalid SHA256",
    )


def revision(value: object) -> None:
    require(type(value) is int and 0 <= value <= 2**63 - 1, "invalid revision")


def command_id(value: object) -> None:
    require(
        type(value) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,63}", value) is not None,
        "invalid command ID",
    )


def object_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def loads_json(raw: str | bytes) -> dict:
    require(type(raw) in (str, bytes), "payload must be UTF-8 JSON")
    try:
        encoded = raw.encode("utf-8") if type(raw) is str else raw
        require(len(encoded) <= MAX_BYTES, "payload too large")
        text = encoded.decode("utf-8", errors="strict")

        def constant(_):
            raise ProtocolError("non-finite JSON constant")

        message = json.loads(text, object_pairs_hook=object_pairs, parse_constant=constant)
        require(type(message) is dict, "payload must be an object")
        return message
    except (UnicodeError, json.JSONDecodeError, RecursionError, TypeError) as exc:
        raise ProtocolError("malformed JSON") from exc


def dumps_json(message: dict) -> str:
    text = json.dumps(
        message, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
    )
    require(len(text.encode("utf-8")) <= MAX_BYTES, "payload too large")
    return text
