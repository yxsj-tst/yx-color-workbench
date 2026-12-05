"""Runtime OBS pipe write path for product grade commits (P7 F01)."""

from __future__ import annotations

import copy
import sys
import uuid
from pathlib import Path

from yx_cwb_s1 import request_codec, result_codec
from yx_cwb_s1.command_schemas import RESULT_SCHEMA
from yx_cwb_s1.command_schemas import RESULT_SCHEMA
from yx_cwb_s1.write_gate import WriteGateInput, evaluate_write_gate

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))


def gate_rejected_grade_submit(*, binding: dict[str, str], gate_reason: str) -> dict:
    """S1-shaped submit rejection when the shell write gate is closed."""
    base = {
        "schema": RESULT_SCHEMA,
        "operation": "submit",
        "request_id": str(uuid.uuid4()),
        "command_id": f"gate_reject_{uuid.uuid4().hex[:8]}",
        "requested_binding": copy.deepcopy(binding),
        "request_status": "rejected",
        "outcome": "rejected",
        "execution_status": "rejected",
        "persistence_status": "not_applicable",
        "persistence_scope": "none",
        "reason": gate_reason,
        "request_hash": None,
        "result": None,
        "observed": None,
        "write_gate": "blocked",
    }
    return result_codec.decode(result_codec.encode(base))


def _pipe_reply_to_result(*, message: dict, reply: dict) -> dict:
    fingerprint = request_codec.semantic_hash(message)
    reason = str(reply.get("reason", ""))
    receipt = reply.get("receipt")
    base = {
        "schema": RESULT_SCHEMA,
        "operation": "submit",
        "request_id": message["request_id"],
        "command_id": message["command_id"],
        "requested_binding": copy.deepcopy(message["requested_binding"]),
        "request_status": "handled",
        "outcome": "unknown",
        "execution_status": "unknown",
        "persistence_status": "unknown",
        "persistence_scope": "none",
        "reason": "no_durable_execution_evidence",
        "request_hash": reply.get("request_hash"),
        "result": None,
        "observed": None,
        "write_gate": "blocked",
    }
    if reason == "executed" and isinstance(receipt, dict):
        base.update(
            outcome="accepted",
            execution_status="accepted",
            persistence_status="pending",
            reason="awaiting_save_confirmation",
            request_hash=receipt.get("request_hash", fingerprint),
            result={
                "revision": int(receipt["result_revision"]),
                "state_hash": str(receipt["result_state_hash"]),
            },
        )
    elif reason in ("blocked", "blocked_readonly", "revision", "payload", "binding_mismatch"):
        base.update(
            request_status="handled",
            outcome="rejected",
            execution_status="rejected",
            persistence_status="not_applicable",
            reason="verified_pre_mutation_rejection",
            request_hash=fingerprint,
        )
    return result_codec.decode(result_codec.encode(base))


class RuntimeWritePath:
    """Sends product set_grade_state through native OBS pipe (CWB grade adapter)."""

    def __init__(
        self,
        *,
        pipe_name: str,
        binding: dict[str, str],
        expected_server: dict,
        input_semantics_hash: str,
    ) -> None:
        self._pipe_name = pipe_name
        self._binding = copy.deepcopy(binding)
        self._expected_server = copy.deepcopy(expected_server)
        self._input_hash = input_semantics_hash
        self._client = None
        self._hello: dict | None = None
        self._nonce = 0
        self._last_submit: dict | None = None
        self._write_gate = WriteGateInput(
            connected=False,
            target_confirmed=False,
            signal_confirmed=False,
            grading_stage_active=False,
        )
        self.connected = False

    @property
    def binding(self) -> dict[str, str]:
        return copy.deepcopy(self._binding)

    @property
    def last_submit(self) -> dict | None:
        return copy.deepcopy(self._last_submit)

    def sync_gate(self, gate: WriteGateInput) -> None:
        self._write_gate = gate

    def connect_write_session(self) -> None:
        from c02_native_command_client import Client

        probe = Client(self._pipe_name, self._expected_server)
        try:
            assert not probe.hello["write_permit"]
        finally:
            probe.close()
        client = Client(self._pipe_name, self._expected_server)
        if not client.hello["write_permit"]:
            client.close()
            raise RuntimeError("native pipe write permit not granted on second connection")
        self._client = client
        self._hello = copy.deepcopy(client.hello)
        self.connected = True

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
        self._client = None
        self._hello = None
        self.connected = False

    def submit_grade_state_hash(
        self,
        *,
        grade_state_sha256: str,
        expected_revision: int,
        session_can_read: bool = True,
        session_can_write: bool = True,
    ) -> dict:
        _ = session_can_read
        _ = session_can_write
        gate = evaluate_write_gate(self._write_gate)
        if not gate.allowed:
            rejected = gate_rejected_grade_submit(
                binding=self.binding, gate_reason=gate.reason
            )
            self._last_submit = rejected
            return copy.deepcopy(rejected)
        if not self.connected or self._client is None or self._hello is None:
            raise RuntimeError("runtime write path not connected")
        self._nonce += 1
        command_id = f"runtime_set_{self._nonce}"
        req = {
            "schema": request_codec.REQUEST_SCHEMA,
            "operation": "submit",
            "request_id": str(uuid.uuid4()),
            "command_id": command_id,
            "requested_binding": self.binding,
            "input_semantics_hash": self._input_hash,
            "compatibility": copy.deepcopy(request_codec.COMPATIBILITY),
            "expected_revision": expected_revision,
            "action": "set_grade_state",
            "payload": {"grade_state_sha256": grade_state_sha256},
        }
        raw = request_codec.encode(req)
        _packet, reply = self._client.send_json(
            raw,
            generation=self._hello["binding_generation"],
        )
        if reply.get("reason") != "executed":
            debug = _TOOLS / "runtime-path-last-request.json"
            debug.write_text(raw, encoding="utf-8")
            raise RuntimeError(f"native grade commit failed: {reply!r}")
        self._last_submit = _pipe_reply_to_result(message=req, reply=reply)
        self._last_submit["native_capture_ok"] = bool(reply.get("capture_ok"))
        return copy.deepcopy(self._last_submit)


__all__ = ["RuntimeWritePath", "gate_rejected_grade_submit"]