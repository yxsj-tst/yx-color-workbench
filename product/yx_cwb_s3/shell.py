"""Workbench shell state machine. No UI / OBS I/O."""

from __future__ import annotations

import copy
import threading

from .layout import layout_snapshot, panel_for_stage
from .protocol import ProtocolError, as_bool, require
from .stages import GRADE_STAGE_ID, STAGES, get_stage


class WorkbenchShell:
    def __init__(
        self,
        *,
        stage_id: int = 0,
        connected: bool = False,
        target_confirmed: bool = False,
        signal_confirmed: bool = False,
        ambiguous_target: bool = False,
        preview_mode: str = "raw",
        has_frame: bool = False,
    ) -> None:
        require(preview_mode in ("raw", "graded"), "preview_mode must be raw|graded")
        as_bool(connected, label="connected")
        as_bool(target_confirmed, label="target_confirmed")
        as_bool(signal_confirmed, label="signal_confirmed")
        as_bool(ambiguous_target, label="ambiguous_target")
        as_bool(has_frame, label="has_frame")
        self._lock = threading.Lock()
        self._stage = get_stage(stage_id)
        self._connected = connected
        self._target_confirmed = target_confirmed
        self._signal_confirmed = signal_confirmed
        self._ambiguous_target = ambiguous_target
        self._preview_mode = preview_mode
        self._has_frame = has_frame

    def set_connection(self, *, connected: bool) -> None:
        connected = as_bool(connected, label="connected")
        with self._lock:
            self._connected = connected
            if not connected:
                # Disconnect stops writes; identities must be re-confirmed later.
                self._target_confirmed = False
                self._signal_confirmed = False

    def set_target(self, *, confirmed: bool, ambiguous: bool = False) -> None:
        confirmed = as_bool(confirmed, label="confirmed")
        ambiguous = as_bool(ambiguous, label="ambiguous")
        with self._lock:
            self._target_confirmed = confirmed
            self._ambiguous_target = ambiguous
            if not confirmed or ambiguous:
                self._signal_confirmed = False

    def set_signal_confirmed(self, confirmed: bool) -> None:
        confirmed = as_bool(confirmed, label="confirmed")
        with self._lock:
            if confirmed and (not self._connected or not self._target_confirmed or self._ambiguous_target):
                raise ProtocolError("cannot confirm signal without connected unambiguous target")
            self._signal_confirmed = confirmed

    def select_stage(self, stage_id: int) -> None:
        stage = get_stage(stage_id)
        with self._lock:
            # Stage changes never silently grant write or confirm signal.
            self._stage = stage

    def set_preview_mode(self, mode: str) -> None:
        require(mode in ("raw", "graded"), "preview_mode must be raw|graded")
        with self._lock:
            self._preview_mode = mode

    def set_has_frame(self, has_frame: bool) -> None:
        has_frame = as_bool(has_frame, label="has_frame")
        with self._lock:
            self._has_frame = has_frame

    def can_write_obs(self) -> dict:
        with self._lock:
            if not self._connected:
                return {"allowed": False, "reason": "disconnected"}
            if self._ambiguous_target:
                return {"allowed": False, "reason": "ambiguous_target"}
            if not self._target_confirmed:
                return {"allowed": False, "reason": "target_unconfirmed"}
            if not self._signal_confirmed:
                return {"allowed": False, "reason": "signal_unconfirmed"}
            if self._stage.id != GRADE_STAGE_ID or self._stage.kind != "grade":
                return {"allowed": False, "reason": "not_grading_stage"}
            return {"allowed": True, "reason": "ok"}

    def preview(self) -> dict:
        with self._lock:
            if not self._connected:
                return {
                    "status": "unavailable",
                    "mode": self._preview_mode,
                    "reason": "disconnected",
                }
            if not self._has_frame:
                return {
                    "status": "unavailable",
                    "mode": self._preview_mode,
                    "reason": "no_frame",
                }
            return {
                "status": "live",
                "mode": self._preview_mode,
                "reason": "ok",
            }

    def snapshot(self) -> dict:
        with self._lock:
            write = self.can_write_obs_unlocked()
            preview = self.preview_unlocked()
            return copy.deepcopy(
                {
                    "stages": [
                        {
                            "id": stage.id,
                            "name": stage.name,
                            "title": stage.title,
                            "kind": stage.kind,
                        }
                        for stage in STAGES
                    ],
                    "current_stage_id": self._stage.id,
                    "connected": self._connected,
                    "target_confirmed": self._target_confirmed,
                    "signal_confirmed": self._signal_confirmed,
                    "ambiguous_target": self._ambiguous_target,
                    "can_write_obs": write,
                    "preview": preview,
                    "panel": panel_for_stage(self._stage),
                    "layout": layout_snapshot(
                        stage=self._stage,
                        preview_mode=self._preview_mode,
                        preview_status=preview["status"],
                    ),
                }
            )

    # Unlocked helpers for snapshot under the same lock.
    def can_write_obs_unlocked(self) -> dict:
        if not self._connected:
            return {"allowed": False, "reason": "disconnected"}
        if self._ambiguous_target:
            return {"allowed": False, "reason": "ambiguous_target"}
        if not self._target_confirmed:
            return {"allowed": False, "reason": "target_unconfirmed"}
        if not self._signal_confirmed:
            return {"allowed": False, "reason": "signal_unconfirmed"}
        if self._stage.id != GRADE_STAGE_ID or self._stage.kind != "grade":
            return {"allowed": False, "reason": "not_grading_stage"}
        return {"allowed": True, "reason": "ok"}

    def preview_unlocked(self) -> dict:
        if not self._connected:
            return {
                "status": "unavailable",
                "mode": self._preview_mode,
                "reason": "disconnected",
            }
        if not self._has_frame:
            return {
                "status": "unavailable",
                "mode": self._preview_mode,
                "reason": "no_frame",
            }
        return {
            "status": "live",
            "mode": self._preview_mode,
            "reason": "ok",
        }


__all__ = ["WorkbenchShell"]
