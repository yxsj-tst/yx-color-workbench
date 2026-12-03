"""P7 S1: binding identity and write-gate primitives for the workbench."""

from .binding import BINDING_FIELDS, validate_binding
from .write_gate import WriteGateInput, WriteGateDecision, evaluate_write_gate

__all__ = [
    "BINDING_FIELDS",
    "validate_binding",
    "WriteGateInput",
    "WriteGateDecision",
    "evaluate_write_gate",
]
