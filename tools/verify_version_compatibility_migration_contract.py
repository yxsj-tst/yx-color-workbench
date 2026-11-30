#!/usr/bin/env python3
"""Verify version compatibility, migration, and immutable-artifact invariants."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / "contracts" / "version-compatibility-migration-v0.json"
NEUTRAL_PATH = ROOT / "contracts" / "neutral-start-field-control-v0.json"
BINDING_PATH = ROOT / "contracts" / "session-source-binding-v0.json"
RECOVERY_PATH = ROOT / "contracts" / "checkpoint-undo-recovery-v0.json"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    contract = load(CONTRACT_PATH)
    principles = contract["principles"]
    expected_principles = {"software_version_does_not_prove_state_compatibility", "compatibility_is_classified_before_any_write", "application_update_never_auto_migrates_live_picture", "original_artifacts_are_immutable", "migrations_create_derived_artifacts_with_provenance", "pixel_or_parameter_semantic_change_requires_new_algorithm_identity", "resource_content_must_match_hash", "unknown_newer_data_is_never_downgraded_or_guessed", "migration_failure_preserves_pre_migration_live_state"}
    require(set(principles) == expected_principles, "principle_set_changed")
    require(all(principles.values()), "required_principle_disabled")

    axes = contract["version_axes"]
    require(set(axes) == {"contract_schema_version", "parameter_schema_version", "algorithm_identity", "resource_hashes", "protocol_version", "application_and_plugin_versions"}, "version_axis_set_changed")
    require(axes["application_and_plugin_versions"] == "release_provenance_not_compatibility_by_themselves", "software_version_used_as_compatibility_proof")

    algorithm = contract["algorithm_identity_rules"]
    require(len(algorithm["identity_must_change_when"]) == 5, "algorithm_change_rule_count_changed")
    require("parameter_meaning_or_unit_changes" in algorithm["identity_must_change_when"], "parameter_semantics_can_change_in_place")
    require("colour_space_or_transfer_assumption_changes" in algorithm["identity_must_change_when"], "colour_semantics_can_change_in_place")
    require(algorithm["old_identity_never_reinterpreted_by_new_implementation"] is True, "old_algorithm_identity_can_be_reinterpreted")

    classes = contract["compatibility_classes"]
    expected_classes = {"exact", "read_compatible", "schema_migration_required", "visual_migration_required", "unsupported_newer", "missing_or_mismatched_resource", "corrupted", "identity_mismatch"}
    require(set(classes) == expected_classes, "compatibility_class_set_changed")
    require(classes["exact"]["customer_restore"] == "allowed_after_standard_validation", "exact_restore_blocked")
    require(classes["read_compatible"]["customer_restore"] == "allowed_after_standard_validation", "read_compatible_restore_blocked")
    for class_id in expected_classes - {"exact", "read_compatible"}:
        require(classes[class_id]["customer_restore"].startswith("blocked"), f"unsafe_customer_restore:{class_id}")

    permissions = contract["actor_permissions"]
    require(set(permissions) == {"customer", "technician", "system"}, "actor_set_changed")
    require(set(permissions["customer"]) == {"inspect_compatibility", "restore_exact", "restore_read_compatible"}, "customer_permission_expansion")
    require("run_registered_visual_migration" in permissions["technician"], "technician_cannot_run_visual_migration")
    require("execute_registered_step" in permissions["system"], "system_cannot_execute_registered_step")

    chain = contract["migration_chain"]
    require(chain["only_registered_directed_edges"] is True, "unregistered_migration_allowed")
    require(chain["cannot_skip_unknown_intermediate"] is True, "unknown_intermediate_can_be_skipped")
    require(set(chain["schema_step_requires"]) == {"idempotent", "no_intended_visual_change", "explicit_values_for_new_required_fields"}, "schema_migration_guard_changed")
    require(set(chain["visual_step_requires"]) == {"new_algorithm_identity", "before_after_comparison", "technician_confirmation"}, "visual_migration_guard_changed")
    require(chain["reverse_or_downgrade_requires_separately_registered_edge"] is True, "implicit_downgrade_allowed")

    derived = contract["derived_artifact"]
    require(derived["original_remains_unchanged"] is True, "migration_rewrites_original")
    require(len(derived["required_provenance"]) == 10, "migration_provenance_field_count_changed")
    require(set(derived["apply_requires"]) == {"exact_binding_identity", "pre_migration_restore_point", "atomic_swap", "post_verify"}, "migration_apply_guard_changed")
    require(derived["failure_behavior"] == "discard_unapplied_derived_copy_and_preserve_live_state", "migration_failure_mutates_live_state")

    preflight = contract["upgrade_preflight"]
    require(len(preflight["target_must_prove"]) == 5, "upgrade_preflight_check_count_changed")
    require("all_active_algorithm_identities_executable" in preflight["target_must_prove"], "upgrade_can_drop_active_algorithm")
    require(preflight["preflight_failure"] == "block_upgrade_before_stopping_or_mutating_live_components", "upgrade_blocks_too_late")
    require(preflight["successful_install_effect_on_live_state"] == "none_until_explicit_technician_migration", "install_auto_migrates_live_state")

    protocol = contract["protocol_rules"]
    require(protocol["major_mismatch"] == "read_only_diagnostics_and_block_mutations", "protocol_major_mismatch_can_write")
    require(protocol["minor_difference"] == "negotiate_declared_capabilities", "protocol_minor_not_negotiated")
    require(protocol["protocol_compatibility_does_not_imply_state_compatibility"] is True, "protocol_implies_state_compatibility")
    require(protocol["unknown_command_or_field"] == "reject_without_partial_apply", "unknown_protocol_partially_applies")

    states = set(contract["migration_states"])
    require(states == {"uninspected", "classified", "plan_ready", "awaiting_technician", "migrating_copy", "validated", "applied", "blocked", "failed"}, "migration_state_set_changed")
    transitions = {item["action"]: item for item in contract["transitions"]}
    require(len(transitions) == 12, "migration_transition_count_changed")
    require(transitions["inspect_and_validate"]["live_picture_effect"] == "none", "inspection_changes_live_picture")
    require(transitions["approve_migration"]["requires"] == ["technician", "pre_migration_restore_point"], "migration_without_technician_or_restore_point")
    require(set(transitions["atomic_apply"]["requires"]) == {"exact_binding_identity", "compatible_runtime", "post_verify"}, "migration_apply_not_guarded")
    require(transitions["validation_failed"]["live_picture_effect"] == "preserve_pre_migration_state", "validation_failure_changes_live_state")

    forbidden = set(contract["forbidden_behaviors"])
    require(len(forbidden) == 10, "forbidden_behavior_count_changed")
    require("auto_migrate_live_state_on_connect_or_update" in forbidden, "automatic_live_migration_allowed")
    require("rewrite_original_backup_in_place" in forbidden, "in_place_backup_rewrite_allowed")
    require("substitute_resource_by_filename_or_display_name" in forbidden, "resource_name_substitution_allowed")
    require(len(contract["acceptance_scenarios"]) == 16, "acceptance_scenario_count_changed")

    neutral = load(NEUTRAL_PATH)
    backup_fields = set(neutral["delivery_backup"]["required_fields"])
    require({"contract_schema_version", "parameter_schema_version", "algorithm_identities", "resource_hashes", "compatibility_manifest"} <= backup_fields, "delivery_backup_missing_compatibility_fields")
    require("filter_identity" in backup_fields, "delivery_backup_missing_filter_identity")
    binding = load(BINDING_PATH)
    require(binding["restore_matching"]["mismatch_behavior_for_customer"] == "stop_without_mutation_and_request_technician", "binding_mismatch_policy_conflicts")
    recovery = load(RECOVERY_PATH)
    restore_transition = next(item for item in recovery["transitions"] if item["action"] == "request_explicit_restore")
    require(restore_transition["creates"] == ["restore_point"], "recovery_contract_does_not_create_restore_point")

    print("version_contract: principles=9, axes=6, compatibility_classes=8, passed")
    print("migration_chain: states=9, transitions=12, provenance_fields=10, immutable_original=passed")
    print("upgrade_protocol: preflight_checks=5, major_write_block=passed, minor_negotiation=passed")
    print("cross_contract: backup_fields=binding_mismatch=restore_point=passed")
    print("acceptance_scenarios=16")
    print("contract_status=planning_verified_runtime_not_implemented")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

