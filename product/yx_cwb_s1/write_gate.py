"""Write admission gate for S1 (no OBS side effects)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WriteGateInput:
    connected: bool
    target_confirmed: bool
    signal_confirmed: bool
    grading_stage_active: bool
    ambiguous_target: bool = False

    def __post_init__(self) -> None:
        for name in (
            "connected",
            "target_confirmed",
            "signal_confirmed",
            "grading_stage_active",
            "ambiguous_target",
        ):
            if type(getattr(self, name)) is not bool:
                raise TypeError(f"{name} must be bool")


@dataclass(frozen=True)
class WriteGateDecision:
    allowed: bool
    reason: str


def evaluate_write_gate(inp: WriteGateInput) -> WriteGateDecision:
    if not inp.connected:
        return WriteGateDecision(False, "disconnected")
    if inp.ambiguous_target:
        return WriteGateDecision(False, "ambiguous_target")
    if not inp.target_confirmed:
        return WriteGateDecision(False, "target_unconfirmed")
    if not inp.signal_confirmed:
        return WriteGateDecision(False, "signal_unconfirmed")
    if not inp.grading_stage_active:
        return WriteGateDecision(False, "not_grading_stage")
    return WriteGateDecision(True, "ok")
