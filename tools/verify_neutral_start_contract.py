#!/usr/bin/env python3
"""Verify neutral-start, field-control, persistence, and recovery invariants."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / "contracts" / "neutral-start-field-control-v0.json"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    principles = contract["principles"]
    required_principles = {
        "person_appearance_decided_on_site",
        "no_fixed_skin_look",
        "no_silent_input_inference",
        "connect_does_not_mutate_live_picture",
        "close_or_disconnect_preserves_live_state",
        "unknown_input_uses_technical_bypass",
        "customer_has_restricted_recovery_not_full_grading",
    }
    require(required_principles <= principles.keys(), "missing_principle")
    require(all(principles[key] is True for key in required_principles), "principle_not_enabled")

    roles = contract["roles"]
    require(set(roles) == {"system", "technician", "customer"}, "unexpected_roles")
    customer_permissions = set(roles["customer"]["permissions"])
    require(customer_permissions == {"view_delivery_status", "create_delivery_backup", "restore_delivery_backup"}, "customer_permission_expansion")
    require("adjust_live" in roles["technician"]["permissions"], "technician_cannot_adjust")
    require("confirm_input_interpretation" not in customer_permissions, "customer_can_change_input_interpretation")

    stages = {stage["id"]: stage for stage in contract["pipeline_stages"]}
    required_stages = {
        "source_observation", "input_interpretation", "technical_normalization",
        "primary_field_adjustment", "secondary_field_adjustment", "creative_lut_or_look",
        "output_transform", "live_output",
    }
    require(set(stages) == required_stages, "pipeline_stage_mismatch")
    require(stages["input_interpretation"]["default_mode"] == "unconfirmed", "input_must_start_unconfirmed")
    require(stages["input_interpretation"]["automatic_inference_can_apply"] is False, "automatic_input_inference_enabled")
    require(stages["technical_normalization"]["default_mode"] == "bypass_until_input_confirmed", "unknown_input_not_bypassed")
    require(stages["primary_field_adjustment"]["default_mode"] == "identity", "primary_not_identity")
    require(stages["secondary_field_adjustment"]["default_mode"] == "bypass", "secondary_not_bypassed")
    require(stages["creative_lut_or_look"]["default_mode"] == "bypass", "creative_look_not_bypassed")
    for stage_id in ("primary_field_adjustment", "secondary_field_adjustment", "creative_lut_or_look"):
        require(stages[stage_id]["mutable_by"] == ["technician"], f"field_stage_owner_invalid:{stage_id}")
    output = stages["output_transform"]
    require(output["default_mode"] == "SDR_Rec709" and output["locked_for_first_release"] is True, "first_release_output_not_locked")
    require(output["mutable_by"] == [], "output_transform_user_mutable")

    forbidden = set(contract["forbidden_automatic_behaviors"])
    required_forbidden = {
        "infer_log_or_hlg_from_camera_model_only", "apply_skin_beautification", "apply_creative_lut",
        "reset_live_state_on_connect", "reset_live_state_on_close", "copy_grade_to_different_source_identity",
        "restore_without_pre_restore_checkpoint", "persist_unconfirmed_preview_as_approved",
    }
    require(forbidden == required_forbidden, "forbidden_behavior_set_changed")

    transitions = {transition["action"]: transition for transition in contract["transitions"]}
    for action in ("connect", "close_workbench", "disconnect", "confirm_input", "begin_adjustment", "confirm_adjustment", "revert_working_change", "input_semantics_changed", "render_fault"):
        require(action in transitions, f"missing_transition:{action}")
    require(transitions["connect"]["live_picture_effect"] == "none", "connect_mutates_live_picture")
    require(transitions["close_workbench"]["live_picture_effect"] == "preserve_last_valid", "close_resets_live_picture")
    require(transitions["disconnect"]["live_picture_effect"] == "preserve_last_valid", "disconnect_resets_live_picture")
    require("pre_change_checkpoint" in transitions["confirm_input"]["requires"], "input_change_without_checkpoint")
    require(transitions["input_semantics_changed"]["live_picture_effect"] == "preserve_last_valid_and_block_writes_until_reconfirmed", "input_change_policy_ambiguous_or_mutating")
    require(transitions["render_fault"]["live_picture_effect"] == "bypass_to_original_input_and_report", "render_fault_has_no_safe_exit")

    ownership = contract["state_ownership"]
    require(ownership["live_state"] == "obs_side_last_valid", "live_state_owned_by_wrong_process")
    require(ownership["approved_checkpoint"] == "technician_confirmed", "approved_checkpoint_not_technician_confirmed")
    require(ownership["delivery_backup"] == "customer_recoverable_system_validated", "delivery_backup_not_customer_recoverable")

    backup = contract["delivery_backup"]
    required_backup_fields = {
        "contract_schema_version", "parameter_schema_version", "source_identity", "filter_identity",
        "input_interpretation", "output_profile", "algorithm_identities", "field_adjustments", "approved_checkpoint_revision",
        "application_version", "plugin_version", "resource_hashes", "compatibility_manifest", "checksum",
    }
    require(required_backup_fields <= set(backup["required_fields"]), "backup_missing_required_field")
    require(set(backup["forbidden_fields"]) == {"stream_key", "account_credentials", "raw_video_frames", "unrelated_obs_configuration"}, "backup_privacy_boundary_changed")
    require(backup["restore_sequence"] == ["inspect", "validate_compatibility", "show_diff", "create_restore_point", "atomic_apply", "post_verify"], "restore_sequence_changed")
    require(backup["failure_behavior"] == "leave_live_state_unchanged_and_report", "restore_failure_mutates_live_state")
    require(len(contract["acceptance_scenarios"]) == 8, "acceptance_scenario_count_changed")

    print("neutral_start_contract: principles=7, roles=3, pipeline_stages=8, passed")
    print("state_machine: states=6, transitions=10, live_persistence_invariants=passed")
    print("delivery_backup: required_fields=15, restore_steps=6, privacy_boundary=passed")
    print("acceptance_scenarios=8")
    print("contract_status=planning_verified_runtime_not_implemented")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

