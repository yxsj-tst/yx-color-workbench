"""Product command-request codec (S1). No OBS I/O."""

from __future__ import annotations

import hashlib
import json

from .binding import BindingError, validate_binding
from .command_schemas import REQUEST_SCHEMA
from .protocol import (
    ProtocolError,
    command_id,
    digest,
    dumps_json,
    exact_fields,
    identifier,
    loads_json,
    require,
    revision,
)

COMPATIBILITY = {
    "parameter_schema": "grade-state-v0",
    "algorithm": "sdr-mvp-v0",
}

COMMON = {"schema", "operation", "request_id", "command_id", "requested_binding"}
SUBMIT_EXTRA = {
    "input_semantics_hash",
    "compatibility",
    "expected_revision",
    "action",
    "payload",
}

SUBMIT_ACTIONS = {
    "ping_binding": set(),
    "create_checkpoint": set(),
    "set_grade_state": {"grade_state_sha256"},
    "restore_grade_state": {
        "target_resource_id",
        "target_sha256",
        "protection_resource_id",
        "protection_sha256",
    },
}


def validate(message: dict) -> dict:
    require(type(message) is dict, "request must be an object")
    operation = message.get("operation")
    require(operation in ("submit", "query"), "unsupported operation")
    expected = COMMON | (SUBMIT_EXTRA if operation == "submit" else {"expected_request_hash"})
    exact_fields(message, expected)
    require(message["schema"] == REQUEST_SCHEMA, "unsupported request schema")
    identifier(message["request_id"])
    command_id(message["command_id"])
    try:
        validate_binding(message["requested_binding"])
    except BindingError as exc:
        raise ProtocolError(str(exc)) from exc
    if operation == "query":
        digest(message["expected_request_hash"])
        return message

    digest(message["input_semantics_hash"])
    exact_fields(message["compatibility"], set(COMPATIBILITY))
    for key, value in message["compatibility"].items():
        require(value == COMPATIBILITY[key], "compatibility mismatch")
    revision(message["expected_revision"])
    action = message["action"]
    require(action in SUBMIT_ACTIONS, "unsupported action")
    payload_fields = SUBMIT_ACTIONS[action]
    exact_fields(message["payload"], payload_fields)
    if action == "set_grade_state":
        digest(message["payload"]["grade_state_sha256"])
    elif action == "restore_grade_state":
        identifier(message["payload"]["target_resource_id"])
        identifier(message["payload"]["protection_resource_id"])
        digest(message["payload"]["target_sha256"])
        digest(message["payload"]["protection_sha256"])
        require(
            message["payload"]["target_resource_id"]
            != message["payload"]["protection_resource_id"],
            "target and protection must be distinct",
        )
    return message


def decode(raw: str | bytes) -> dict:
    try:
        return validate(loads_json(raw))
    except ProtocolError:
        raise
    except Exception as exc:  # noqa: BLE001 - normalize to protocol
        raise ProtocolError("invalid request") from exc


def encode(message: dict) -> str:
    return dumps_json(validate(message))


def semantic_hash(message: dict) -> str:
    validate(message)
    require(message["operation"] == "submit", "only submissions have semantic hashes")
    semantic = {key: message[key] for key in SUBMIT_EXTRA | {"requested_binding"}}
    canonical = json.dumps(semantic, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256((REQUEST_SCHEMA + "\n" + canonical).encode("ascii")).hexdigest()
