"""Restore gate and restore-point session. No OBS I/O."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

from .protocol import ProtocolError, as_bool, as_str, require
from .verify import VerifyResult, verify_delivery_backup


@dataclass(frozen=True)
class DeviceBinding:
    filter_instance_id: str
    source_uuid: str
    obs_context_id: str
    install_id: str


@dataclass
class RestorePoint:
    grades: dict[str, dict]


@dataclass
class RestoreSession:
    """Models atomic restore with crash recovery to restore point."""

    device_inventory: list[DeviceBinding]
    current_grades: dict[str, dict]
    streaming: bool = False
    recording: bool = False
    restore_point: RestorePoint | None = None
    applying: bool = False
    committed_grades: dict[str, dict] | None = None
    _pending_grades: dict[str, dict] | None = field(default=None, repr=False)

    def check_gate(self, verified: VerifyResult) -> dict:
        if not verified.ok or verified.manifest is None or verified.grades is None:
            return {"allowed": False, "reason": verified.reason}
        if as_bool(self.streaming, label="streaming") or as_bool(self.recording, label="recording"):
            return {"allowed": False, "reason": "streaming_or_recording"}
        inventory = {
            (
                b.filter_instance_id,
                b.source_uuid,
                b.obs_context_id,
                b.install_id,
            )
            for b in self.device_inventory
        }
        for binding in verified.manifest["bindings"]:
            key = (
                binding["filter_instance_id"],
                binding["source_uuid"],
                binding["obs_context_id"],
                binding["install_id"],
            )
            if key not in inventory:
                return {"allowed": False, "reason": "device_mismatch"}
            if binding["source_uuid"] not in {b.source_uuid for b in self.device_inventory}:
                return {"allowed": False, "reason": "source_missing"}
        return {"allowed": True, "reason": "ok"}

    def begin_restore(self, *, package_bytes: bytes, sidecar_text: str) -> dict:
        verified = verify_delivery_backup(package_bytes=package_bytes, sidecar_text=sidecar_text)
        gate = self.check_gate(verified)
        if not gate["allowed"]:
            return gate
        assert verified.grades is not None
        self.restore_point = RestorePoint(grades=copy.deepcopy(self.current_grades))
        self._pending_grades = copy.deepcopy(verified.grades)
        self.applying = True
        self.committed_grades = None
        return {"allowed": True, "reason": "restore_point_taken"}

    def simulate_crash_during_apply(self, *, dirty_current: bool = False) -> None:
        """Leave session half-written: applying True, committed stays None."""
        require(self.applying and self.restore_point is not None, "no restore in progress")
        if dirty_current and self._pending_grades is not None:
            # Model a torn write that reached current before process death.
            self.current_grades = copy.deepcopy(self._pending_grades)
        # Intentionally do not clear applying; committed stays None.

    def reopen_after_crash(self) -> dict:
        """Consumer reopens after process kill during apply."""
        if self.applying and self.restore_point is not None and self.committed_grades is None:
            self.current_grades = copy.deepcopy(self.restore_point.grades)
            self.applying = False
            self._pending_grades = None
            return {"status": "rolled_back", "reason": "restore_point", "grades": copy.deepcopy(self.current_grades)}
        if self.committed_grades is not None:
            return {"status": "committed", "reason": "ok", "grades": copy.deepcopy(self.committed_grades)}
        return {"status": "idle", "reason": "no_pending_restore", "grades": copy.deepcopy(self.current_grades)}

    def commit_restore(self) -> dict:
        require(self.applying and self._pending_grades is not None and self.restore_point is not None, "no restore in progress")
        self.current_grades = copy.deepcopy(self._pending_grades)
        self.committed_grades = copy.deepcopy(self.current_grades)
        self.applying = False
        self._pending_grades = None
        return {"status": "committed", "reason": "ok", "grades": copy.deepcopy(self.current_grades)}

    def abort_restore(self) -> dict:
        require(self.restore_point is not None, "no restore point")
        self.current_grades = copy.deepcopy(self.restore_point.grades)
        self.applying = False
        self._pending_grades = None
        self.committed_grades = None
        return {"status": "rolled_back", "reason": "aborted", "grades": copy.deepcopy(self.current_grades)}


def binding(
    *,
    filter_instance_id: str,
    source_uuid: str,
    obs_context_id: str = "ctx-1",
    install_id: str = "install-1",
    display_name: str = "Cam",
):
    from .package import BindingSpec

    return BindingSpec(
        filter_instance_id=as_str(filter_instance_id, label="filter_instance_id"),
        source_uuid=as_str(source_uuid, label="source_uuid"),
        obs_context_id=as_str(obs_context_id, label="obs_context_id"),
        install_id=as_str(install_id, label="install_id"),
        display_name=as_str(display_name, label="display_name"),
    )
