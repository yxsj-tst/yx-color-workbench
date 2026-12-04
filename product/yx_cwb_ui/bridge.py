"""UI bridge over WorkbenchShell. No Qt imports; no OBS I/O."""

from __future__ import annotations

from yx_cwb_s3.shell import WorkbenchShell

from .protocol import ProtocolError, as_bool, require


class WorkbenchUiBridge:
    """Thin adapter so widgets never own grade/bind rules."""

    def __init__(self, shell: WorkbenchShell | None = None) -> None:
        self._shell = shell if shell is not None else WorkbenchShell()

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

    def view_model(self) -> dict:
        """Flattened labels for A–E regions; derived only from shell snapshot."""
        snap = self.snapshot()
        write = snap["can_write_obs"]
        preview = snap["preview"]
        panel = snap["panel"]
        stage = next(
            item for item in snap["stages"] if item["id"] == snap["current_stage_id"]
        )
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
                "grade_controls_placeholder": (
                    "grade controls placeholder — S2 not wired in UI-S1"
                    if panel["shows_grade_controls"]
                    else "no grade controls in this stage"
                ),
            },
            "E_footer": {
                "can_write_obs": write["allowed"],
                "write_reason": write["reason"],
                "summary": (
                    f"write_obs={write['allowed']} reason={write['reason']} "
                    f"| stage={stage['name']}"
                ),
            },
            "claims": {
                "obs_connected_runtime": False,
                "shared_texture_wired": False,
                "isolation_pass": False,
                "customer_install_authorized": False,
            },
        }


__all__ = ["WorkbenchUiBridge", "ProtocolError"]
