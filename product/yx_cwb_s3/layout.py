"""Workbench region descriptors (docs/110 §2). No UI toolkit."""

from __future__ import annotations

from .stages import Stage


REGIONS = ("A_top", "B_stages", "C_preview", "D_task", "E_footer")


def panel_for_stage(stage: Stage) -> dict:
    """Right-rail panel descriptor for the current SOP stage."""
    writable_hint = stage.kind == "grade"
    return {
        "region": "D_task",
        "stage_id": stage.id,
        "kind": stage.kind,
        "title": stage.title,
        "shows_grade_controls": writable_hint,
        "backup_ui": "p6_placeholder" if stage.kind == "accept" else "hidden",
    }


def layout_snapshot(*, stage: Stage, preview_mode: str, preview_status: str) -> dict:
    return {
        "regions": list(REGIONS),
        "A_top": {"role": "session_target_signal"},
        "B_stages": {"role": "sop_navigation", "current_stage_id": stage.id},
        "C_preview": {
            "role": "preview",
            "mode": preview_mode,
            "status": preview_status,
            "multi_node_graph": False,
        },
        "D_task": panel_for_stage(stage),
        "E_footer": {"role": "link_external_next"},
    }
