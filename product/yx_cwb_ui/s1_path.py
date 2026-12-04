"""UI-S3 write path adapter via S1 isolated dispatcher. No OBS runtime I/O."""

from __future__ import annotations

import copy
import uuid

from yx_cwb_s1 import request_codec, result_codec
from yx_cwb_s1.isolated_dispatch import IsolatedCommandServer
from yx_cwb_s1.write_gate import WriteGateInput


def _new_binding() -> dict[str, str]:
    return {
        "installation_id": str(uuid.uuid4()),
        "obs_context_id": str(uuid.uuid4()),
        "obs_source_uuid": str(uuid.uuid4()),
        "filter_instance_id": str(uuid.uuid4()),
    }


class UiWritePath:
    """In-process S1 path used by UI to submit grade hashes through write gate."""

    def __init__(self) -> None:
        self._binding = _new_binding()
        self._server = IsolatedCommandServer(
            binding=copy.deepcopy(self._binding),
            input_semantics_hash="0" * 64,
            grade_state_sha256="0" * 64,
            revision=0,
        )
        self._nonce = 0
        self._last_submit: dict | None = None

    @property
    def binding(self) -> dict[str, str]:
        return copy.deepcopy(self._binding)

    @property
    def last_submit(self) -> dict | None:
        return copy.deepcopy(self._last_submit)

    def sync_gate(self, gate: WriteGateInput) -> None:
        self._server.set_write_gate(gate)

    def submit_grade_state_hash(
        self,
        *,
        grade_state_sha256: str,
        expected_revision: int,
        session_can_read: bool = True,
        session_can_write: bool = True,
    ) -> dict:
        self._nonce += 1
        command_id = f"ui_set_{self._nonce}"
        req = {
            "schema": request_codec.REQUEST_SCHEMA,
            "operation": "submit",
            "request_id": str(uuid.uuid4()),
            "command_id": command_id,
            "requested_binding": self.binding,
            "input_semantics_hash": "0" * 64,
            "compatibility": copy.deepcopy(request_codec.COMPATIBILITY),
            "expected_revision": expected_revision,
            "action": "set_grade_state",
            "payload": {"grade_state_sha256": grade_state_sha256},
        }
        raw = self._server.dispatch(
            request_codec.encode(req),
            session_can_read=session_can_read,
            session_can_write=session_can_write,
        )
        self._last_submit = result_codec.decode(raw)
        return copy.deepcopy(self._last_submit)

    def inspect_server(self) -> dict:
        return self._server.inspect()
