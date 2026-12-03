"""Serialized in-memory product command dispatcher. No OBS I/O.

Authority comes from the embedding test/session injection, never from request JSON.
Mutating actions require write-gate admission; receipts are volatile (accepted/pending only).
restore_grade_state is rejected here — it needs a resource-backed adapter (later PR).
"""

from __future__ import annotations

import copy
import threading
import uuid

from . import request_codec as request
from . import result_codec as result
from .binding import validate_binding
from .command_schemas import RESULT_SCHEMA
from .protocol import ProtocolError, digest, require
from .protocol import revision as require_revision
from .write_gate import WriteGateInput, evaluate_write_gate

_EMPTY_STATE = "0" * 64
_MUTATING = frozenset({"set_grade_state", "create_checkpoint"})


def _closed_gate() -> WriteGateInput:
    """Fail-closed default: session must inject a ready gate to mutate."""
    return WriteGateInput(
        connected=False,
        target_confirmed=False,
        signal_confirmed=False,
        grading_stage_active=False,
    )


def _ready_gate() -> WriteGateInput:
    return WriteGateInput(
        connected=True,
        target_confirmed=True,
        signal_confirmed=True,
        grading_stage_active=True,
    )


class IsolatedCommandServer:
    def __init__(
        self,
        *,
        binding: dict,
        input_semantics_hash: str,
        grade_state_sha256: str | None = None,
        revision: int = 0,
        write_gate: WriteGateInput | None = None,
    ) -> None:
        validate_binding(binding)
        digest(input_semantics_hash)
        require_revision(revision)
        state = grade_state_sha256 if grade_state_sha256 is not None else _EMPTY_STATE
        digest(state)
        self._binding = copy.deepcopy(binding)
        self._input = input_semantics_hash
        self._state_hash = state
        self._revision = revision
        self._receipts: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._write_gate = write_gate if write_gate is not None else _closed_gate()
        self.mutation_count = 0

    def set_write_gate(self, write_gate: WriteGateInput) -> None:
        with self._lock:
            self._write_gate = write_gate

    def inspect(self) -> dict:
        with self._lock:
            return copy.deepcopy(
                {
                    "grade_state_sha256": self._state_hash,
                    "revision": self._revision,
                    "receipts": self._receipts,
                    "mutation_count": self.mutation_count,
                    "write_gate": {
                        "connected": self._write_gate.connected,
                        "target_confirmed": self._write_gate.target_confirmed,
                        "signal_confirmed": self._write_gate.signal_confirmed,
                        "grading_stage_active": self._write_gate.grading_stage_active,
                        "ambiguous_target": self._write_gate.ambiguous_target,
                    },
                }
            )

    def dispatch(self, raw: str | bytes, *, session_can_read: bool = False, session_can_write: bool = False) -> str:
        message = request.decode(raw)
        require(
            type(session_can_read) is bool and type(session_can_write) is bool,
            "session authority must be explicit booleans",
        )
        with self._lock:
            return result.encode(self._handle(message, session_can_read, session_can_write))

    def _observation(self) -> dict:
        return {
            "verified_binding": copy.deepcopy(self._binding),
            "revision": self._revision,
            "state_hash": self._state_hash,
            "input_semantics_hash": self._input,
            "observation_id": str(uuid.uuid4()),
        }

    def _base_response(self, message: dict, *, submit: bool) -> dict:
        return {
            "schema": RESULT_SCHEMA,
            "operation": message["operation"],
            "request_id": message["request_id"],
            "command_id": message["command_id"],
            "requested_binding": copy.deepcopy(message["requested_binding"]),
            "request_status": "rejected",
            "outcome": "rejected" if submit else "unknown",
            "execution_status": "rejected" if submit else "unknown",
            "persistence_status": "not_applicable" if submit else "unknown",
            "persistence_scope": "none",
            "reason": "verified_pre_mutation_rejection" if submit else "evidence_incomplete_or_divergent",
            "request_hash": None,
            "result": None,
            "observed": None,
            "write_gate": "blocked",
        }

    def _handle(self, message: dict, can_read: bool, can_write: bool) -> dict:
        submit = message["operation"] == "submit"
        response = self._base_response(message, submit=submit)
        if not can_read or message["requested_binding"] != self._binding:
            if not submit and can_read:
                response["reason"] = "identity_mismatch"
            return response

        command = message["command_id"]
        receipt = self._receipts.get(command)
        gate = evaluate_write_gate(self._write_gate)

        if not submit:
            if receipt and message["expected_request_hash"] != receipt["request_hash"]:
                return response
            response.update(request_status="handled", reason="no_durable_execution_evidence")
            if receipt:
                response.update(
                    outcome="accepted",
                    execution_status="accepted",
                    persistence_status="pending",
                    reason="awaiting_save_confirmation",
                    request_hash=receipt["request_hash"],
                    result=copy.deepcopy(receipt["result"]),
                )
            response["observed"] = self._observation()
            return response

        if not can_write:
            return response

        action = message["action"]
        if action == "restore_grade_state":
            return response  # Resource-backed restore is out of this in-memory server.

        if action == "ping_binding":
            digest_value = request.semantic_hash(message)
            response.update(
                request_status="handled",
                outcome="accepted",
                execution_status="accepted",
                persistence_status="pending",
                request_hash=digest_value,
                result={"revision": self._revision, "state_hash": self._state_hash},
                observed=self._observation(),
            )
            if gate.allowed:
                response.update(write_gate="ready", reason="write_admitted")
            else:
                response.update(write_gate="blocked", reason=gate.reason)
            return response

        if action not in _MUTATING:
            return response

        digest_value = request.semantic_hash(message)
        if receipt:
            if receipt["request_hash"] != digest_value:
                return response
            # Same scoped intent returns original receipt even if the gate later closes.
        else:
            if not gate.allowed:
                response["reason"] = gate.reason
                return response
            if (
                message["input_semantics_hash"] != self._input
                or message["compatibility"] != request.COMPATIBILITY
                or message["expected_revision"] != self._revision
                or self._revision == 2**63 - 1
            ):
                return response
            if action == "set_grade_state":
                new_hash = message["payload"]["grade_state_sha256"]
            else:
                new_hash = self._state_hash  # create_checkpoint keeps grade bytes
            receipt = {
                "request_hash": digest_value,
                "result": {"revision": self._revision + 1, "state_hash": new_hash},
            }
            self._state_hash = new_hash
            self._revision += 1
            self._receipts[command] = receipt
            self.mutation_count += 1

        response.update(
            request_status="handled",
            outcome="accepted",
            execution_status="accepted",
            persistence_status="pending",
            reason="awaiting_save_confirmation",
            request_hash=receipt["request_hash"],
            result=copy.deepcopy(receipt["result"]),
            observed=self._observation(),
            write_gate="blocked",
        )
        return response


__all__ = ["IsolatedCommandServer", "ProtocolError"]
