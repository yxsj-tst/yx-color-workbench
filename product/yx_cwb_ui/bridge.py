"""UI bridge over WorkbenchShell + S2 grade_state. No Qt imports; no OBS I/O."""

from __future__ import annotations

import copy

from yx_cwb_s2.grade_state import content_hash, neutral_grade_state, validate_grade_state
from yx_cwb_s3.shell import WorkbenchShell

from .protocol import ProtocolError, as_bool, require

_PRIMARY_KEYS = frozenset(
    {"exposure_ev", "wb_temp_offset", "contrast", "saturation"}
)


class WorkbenchUiBridge:
    """Thin adapter so widgets never own grade/bind rules."""

    def __init__(
        self,
        shell: WorkbenchShell | None = None,
        grade_state: dict | None = None,
    ) -> None:
        self._shell = shell if shell is not None else WorkbenchShell()
        raw = neutral_grade_state() if grade_state is None else grade_state
        self._grade = validate_grade_state(raw)

    @property
    def shell(self) -> WorkbenchShell:
        return self._shell

    def snapshot(self) -> dict:
        return self._shell.snapshot()

    def select_stage(self, stage_id: int) -> dict:
        require(type(stage_id) is int, "stage_id must be int")
        self._shell.select_stage(stage_id)
        return self.snapshot()

    def set_connection(self, *, connected: bool) -> dict:
        self._shell.set_connection(connected=as_bool(connected, label="connected"))
        return self.snapshot()

    def set_target(self, *, confirmed: bool, ambiguous: bool = False) -> dict:
        self._shell.set_target(
            confirmed=as_bool(confirmed, label="confirmed"),
            ambiguous=as_bool(ambiguous, label="ambiguous"),
        )
        return self.snapshot()

    def set_signal_confirmed(self, confirmed: bool) -> dict:
        self._shell.set_signal_confirmed(as_bool(confirmed, label="confirmed"))
        return self.snapshot()

    def set_preview_mode(self, mode: str) -> dict:
        require(mode in ("raw", "graded"), "preview_mode must be raw|graded")
        self._shell.set_preview_mode(mode)
        return self.snapshot()

    def set_has_frame(self, has_frame: bool) -> dict:
        self._shell.set_has_frame(as_bool(has_frame, label="has_frame"))
        return self.snapshot()

    def _grade_editable(self) -> bool:
        return bool(self.snapshot()["panel"]["shows_grade_controls"])

    def _require_grade_editable(self) -> None:
        if not self._grade_editable():
            raise ProtocolError("grade edits require OBS 调色 stage")

    def grade_snapshot(self) -> dict:
        state = validate_grade_state(self._grade)
        write = self.snapshot()["can_write_obs"]
        return {
            "state": copy.deepcopy(state),
            "content_hash": content_hash(state),
            "editable": self._grade_editable(),
            "obs_commit_allowed": bool(write["allowed"]),
            "obs_committed": False,
            "obs_commit_reason": (
                "obs_commit_not_wired"
                if write["allowed"]
                else write["reason"]
            ),
        }

    def reset_grade(self) -> dict:
        self._require_grade_editable()
        nxt = neutral_grade_state(revision=int(self._grade["revision"]) + 1)
        self._grade = validate_grade_state(nxt)
        return self.grade_snapshot()

    def update_primary(self, **fields: float) -> dict:
        self._require_grade_editable()
        require(len(fields) > 0, "primary fields required")
        require(set(fields) <= _PRIMARY_KEYS, "unknown primary field")
        draft = copy.deepcopy(self._grade)
        for key, value in fields.items():
            require(isinstance(value, (int, float)) and type(value) is not bool, f"{key} must be number")
            draft["primary"][key] = float(value)
        draft["revision"] = int(draft["revision"]) + 1
        self._grade = validate_grade_state(draft)
        return self.grade_snapshot()

    def update_cdl_saturation(self, value: float) -> dict:
        self._require_grade_editable()
        require(type(value) is float, "cdl.saturation must be float")
        draft = copy.deepcopy(self._grade)
        draft["cdl"]["saturation"] = value
        draft["revision"] = int(draft["revision"]) + 1
        self._grade = validate_grade_state(draft)
        return self.grade_snapshot()

    def update_lut(self, *, enabled: bool, intensity: float) -> dict:
        self._require_grade_editable()
        require(type(intensity) is float, "lut.intensity must be float")
        draft = copy.deepcopy(self._grade)
        draft["lut"]["enabled"] = as_bool(enabled, label="lut.enabled")
        draft["lut"]["intensity"] = intensity
        draft["revision"] = int(draft["revision"]) + 1
        self._grade = validate_grade_state(draft)
        return self.grade_snapshot()

    def commit_grade_to_obs(self) -> dict:
        """Fail-closed stub: UI-S2 never writes OBS."""
        raise ProtocolError("OBS grade commit not wired in UI-S2")

    def view_model(self) -> dict:
        """Flattened labels for A–E regions; grade block from S2."""
        snap = self.snapshot()
        write = snap["can_write_obs"]
        preview = snap["preview"]
        panel = snap["panel"]
        stage = next(
            item for item in snap["stages"] if item["id"] == snap["current_stage_id"]
        )
        grade = self.grade_snapshot()
        return {
            "window_title": "YX Color Workbench",
            "regions": list(snap["layout"]["regions"]),
            "A_top": {
                "connected": snap["connected"],
                "target_confirmed": snap["target_confirmed"],
                "signal_confirmed": snap["signal_confirmed"],
                "ambiguous_target": snap["ambiguous_target"],
                "summary": (
                    f"connected={snap['connected']} "
                    f"target={snap['target_confirmed']} "
                    f"signal={snap['signal_confirmed']} "
                    f"ambiguous={snap['ambiguous_target']}"
                ),
            },
            "B_stages": {
                "stages": list(snap["stages"]),
                "current_stage_id": snap["current_stage_id"],
            },
            "C_preview": {
                "mode": preview["mode"],
                "status": preview["status"],
                "reason": preview["reason"],
                "has_frame": preview["status"] == "live",
                "placeholder": "preview surface reserved (ADR 0007 not wired)",
            },
            "D_task": {
                "title": panel["title"],
                "kind": panel["kind"],
                "stage_name": stage["name"],
                "shows_grade_controls": panel["shows_grade_controls"],
                "grade": grade,
            },
            "E_footer": {
                "can_write_obs": write["allowed"],
                "write_reason": write["reason"],
                "grade_hash": grade["content_hash"][:12],
                "summary": (
                    f"write_obs={write['allowed']} reason={write['reason']} "
                    f"| stage={stage['name']} "
                    f"| grade={grade['content_hash'][:12]}"
                ),
            },
            "claims": {
                "obs_connected_runtime": False,
                "shared_texture_wired": False,
                "isolation_pass": False,
                "customer_install_authorized": False,
                "obs_grade_commit_wired": False,
            },
        }


__all__ = ["WorkbenchUiBridge", "ProtocolError"]
