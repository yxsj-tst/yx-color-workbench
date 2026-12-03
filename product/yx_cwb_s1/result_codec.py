"""Product command-result codec (S1). No OBS I/O."""

from __future__ import annotations

import copy

from .binding import BindingError, validate_binding
from .command_schemas import RESULT_SCHEMA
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


def _binding(value):
    try:
        return validate_binding(value)
    except BindingError as exc:
        raise ProtocolError(str(exc)) from exc


FIELDS = {
    "schema",
    "operation",
    "request_id",
    "command_id",
    "requested_binding",
    "request_status",
    "outcome",
    "execution_status",
    "persistence_status",
    "persistence_scope",
    "reason",
    "request_hash",
    "result",
    "observed",
    "write_gate",
}

REASONS = {
    "awaiting_save_confirmation",
    "completion_verified",
    "completion_record_unavailable",
    "save_confirmation_unavailable",
    "saved_state_without_completion_record",
    "no_durable_execution_evidence",
    "identity_mismatch",
    "evidence_incomplete_or_divergent",
    "saved_live_state_divergence",
    "invalid_completion_evidence",
    "verified_pre_mutation_rejection",
    "binding_changed",
    "disconnected",
    "ambiguous_target",
    "target_unconfirmed",
    "signal_unconfirmed",
    "not_grading_stage",
    "write_admitted",
}


def validate(message: dict) -> dict:
    exact_fields(message, FIELDS)
    require(message["schema"] == RESULT_SCHEMA, "unsupported schema")
    require(message["operation"] in ("submit", "query"), "invalid operation")
    identifier(message["request_id"])
    command_id(message["command_id"])
    _binding(message["requested_binding"])
    require(message["request_status"] in ("handled", "rejected"), "invalid request status")

    require(message["outcome"] in ("accepted", "committed", "rejected", "unknown"), "invalid outcome")
    require(message["execution_status"] in ("accepted", "rejected", "unknown"), "invalid execution")
    require(
        message["persistence_status"] in ("pending", "confirmed", "unknown", "not_applicable"),
        "invalid persistence",
    )
    require(message["persistence_scope"] in ("none", "process_restart_readback"), "invalid scope")
    require(type(message["reason"]) is str and message["reason"] in REASONS, "unsupported reason")
    require(message["write_gate"] in ("blocked", "ready"), "invalid write_gate")
    if message["write_gate"] == "ready":
        require(message["reason"] == "write_admitted", "ready gate requires write_admitted")
        require(message["outcome"] in ("accepted", "committed", "unknown"), "ready contradicts rejection")

    if message["request_hash"] is not None:
        digest(message["request_hash"])

    if message["execution_status"] == "accepted":
        exact_fields(message["result"], {"revision", "state_hash"})
        revision(message["result"]["revision"])
        digest(message["result"]["state_hash"])
        require(message["request_hash"] is not None, "accepted result lacks request hash")
    else:
        require(message["result"] is None, "unverified execution cannot expose result")

    if message["observed"] is not None:
        observation = message["observed"]
        exact_fields(
            observation,
            {
                "verified_binding",
                "revision",
                "state_hash",
                "input_semantics_hash",
                "observation_id",
            },
        )
        _binding(observation["verified_binding"])
        require(
            observation["verified_binding"] == message["requested_binding"],
            "observation belongs to another target",
        )
        revision(observation["revision"])
        digest(observation["state_hash"])
        digest(observation["input_semantics_hash"])
        identifier(observation["observation_id"])

    outcome = message["outcome"]
    execution = message["execution_status"]
    persistence = message["persistence_status"]
    if outcome == "accepted":
        require(execution == "accepted" and persistence == "pending", "contradictory acceptance")
    elif outcome == "committed":
        require(execution == "accepted" and persistence == "confirmed", "unproven commitment")
    elif outcome == "rejected":
        require(
            message["operation"] == "submit"
            and execution == "rejected"
            and persistence == "not_applicable",
            "unproven rejection",
        )
    else:
        require(execution in ("accepted", "unknown") and persistence == "unknown", "bad unknown")

    require(
        (message["persistence_scope"] == "process_restart_readback") == (outcome == "committed"),
        "scope contradicts outcome",
    )

    if outcome in ("accepted", "committed") and message["observed"] is not None:
        require(
            message["observed"]["revision"] >= message["result"]["revision"],
            "current revision regressed",
        )
        if message["observed"]["revision"] == message["result"]["revision"]:
            require(
                message["observed"]["state_hash"] == message["result"]["state_hash"],
                "same revision conflict",
            )

    if message["operation"] == "query" and message["request_status"] == "rejected":
        require(outcome == "unknown" and execution == "unknown", "query rejection shape")
        require(
            message["observed"] is None
            and message["result"] is None
            and message["request_hash"] is None,
            "foreign target data leak",
        )

    if message["request_status"] == "rejected":
        require(outcome in ("rejected", "unknown"), "rejected request cannot claim success")

    return message


def decode(raw: str | bytes) -> dict:
    try:
        return validate(loads_json(raw))
    except ProtocolError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ProtocolError("malformed response") from exc


def encode(message: dict) -> str:
    return dumps_json(validate(message))


class ResultConsumer:
    """Correlate a result to the outstanding request; never unlock OBS itself."""

    def __init__(self) -> None:
        self.write_gate = "blocked"
        self.result = None
        self.observed = None

    def consume(
        self,
        raw: str | bytes,
        *,
        request_id: str,
        command_id: str,
        requested_binding: dict,
        expected_request_hash: str | None = None,
    ) -> dict:
        self.write_gate = "blocked"
        message = decode(raw)
        require(message["request_id"] == request_id, "response correlation mismatch")
        require(message["command_id"] == command_id, "command correlation mismatch")
        require(message["requested_binding"] == requested_binding, "binding correlation mismatch")
        if expected_request_hash is not None and message["request_hash"] is not None:
            require(message["request_hash"] == expected_request_hash, "digest mismatch")
        self.write_gate = message["write_gate"]
        self.result = copy.deepcopy(message["result"])
        self.observed = copy.deepcopy(message["observed"])
        return message
