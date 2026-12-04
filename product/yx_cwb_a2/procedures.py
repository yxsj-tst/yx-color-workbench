"""Frozen docs/119 §2.1 isolation run procedures. Not a pass claim."""

from __future__ import annotations

from yx_cwb_a1.catalog import FUNCTIONAL_IDS

# Each procedure maps one §2.1 bullet to an A1 functional id.
PROCEDURES: tuple[dict[str, object], ...] = (
    {
        "id": "F01",
        "title": "target_signal_grade_save_survive_kill",
        "section": "2.1.1",
        "requires_obs": True,
        "steps": (
            "select_unique_target",
            "confirm_signal",
            "adjust_cdl_or_primary",
            "save_baseline",
            "kill_workbench_process",
            "verify_obs_holds_last_commit",
        ),
        "required_evidence": ("notes", "obs_version", "binding_id"),
    },
    {
        "id": "F02",
        "title": "disconnect_switch_reconnect_gate",
        "section": "2.1.2",
        "requires_obs": True,
        "steps": (
            "disconnect_or_switch_target",
            "verify_writes_stop",
            "reconnect_and_reconfirm",
            "verify_writes_allowed_only_after_confirm",
        ),
        "required_evidence": ("notes", "obs_version", "event_log_ref"),
    },
    {
        "id": "F03",
        "title": "preview_f04_semantics",
        "section": "2.1.3",
        "requires_obs": True,
        "steps": (
            "observe_no_frame_reason",
            "observe_stale_frame_not_live",
            "reconnect_without_resetting_obs",
            "close_preview_without_filter_reset",
        ),
        "required_evidence": ("notes", "preview_mode", "capture_id_or_reason"),
    },
    {
        "id": "F04",
        "title": "backup_restore_b01_b06",
        "section": "2.1.4",
        "requires_obs": True,
        "steps": (
            "create_backup",
            "verify_dual_hash",
            "restore_with_restore_point",
            "run_b01_b06_negatives",
        ),
        "required_evidence": ("notes", "backup_sha256", "negative_codes"),
    },
    {
        "id": "F05",
        "title": "install_upgrade_rollback_isolation",
        "section": "2.1.5",
        "requires_obs": True,
        "steps": (
            "plan_install_with_s6_matrix",
            "install_on_isolation_host",
            "upgrade_with_restore_point",
            "rollback_to_verified_hashes",
            "confirm_no_force_kill_obs",
        ),
        "required_evidence": ("notes", "plan_ref", "artifact_sha256_list"),
    },
)

PROCEDURE_IDS = frozenset(item["id"] for item in PROCEDURES)


def require_catalog_alignment() -> None:
    if PROCEDURE_IDS != FUNCTIONAL_IDS:
        raise ValueError("A2 procedures must match A1 FUNCTIONAL_IDS exactly")
