"""P7 S3: workbench shell state (SOP stages, write gate, preview status)."""

from .layout import REGIONS, layout_snapshot, panel_for_stage
from .protocol import ProtocolError
from .shell import WorkbenchShell
from .stages import GRADE_STAGE_ID, STAGES, Stage, get_stage, stage_ids

__all__ = [
    "ProtocolError",
    "Stage",
    "STAGES",
    "GRADE_STAGE_ID",
    "get_stage",
    "stage_ids",
    "REGIONS",
    "panel_for_stage",
    "layout_snapshot",
    "WorkbenchShell",
]
