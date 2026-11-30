#!/usr/bin/env python3
"""Cross-check the P3 domain contracts and owner-review gate manifest."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def transition(contract: dict, action: str) -> dict:
    return next(item for item in contract["transitions"] if item["action"] == action)


def main() -> int:
    neutral = load("contracts/neutral-start-field-control-v0.json")
    binding = load("contracts/session-source-binding-v0.json")
    recovery = load("contracts/checkpoint-undo-recovery-v0.json")
    version = load("contracts/version-compatibility-migration-v0.json")
    review = load("review/p3-gate-review-v0.json")

    contracts = (neutral, binding, recovery, version)
    require(all(item["status"] == "planning_contract_not_runtime_implementation" for item in contracts), "runtime_status_overclaimed")
    require(set(review["scope_contracts"]) == {"neutral-start-field-control-v0", "session-source-binding-v0", "checkpoint-undo-recovery-v0", "version-compatibility-migration-v0"}, "gate_scope_changed")

    require(neutral["state_ownership"]["live_state"] == "obs_side_last_valid", "neutral_live_state_owner_changed")
    require(recovery["principles"]["obs_live_state_is_authoritative"] is True, "recovery_live_state_owner_changed")
    require(transition(neutral, "connect")["live_picture_effect"] == "none", "connect_mutates_live_picture")
    require(transition(neutral, "close_workbench")["live_picture_effect"] == "preserve_last_valid", "close_resets_live_picture")
    require(recovery["principles"]["autosave_journal_never_auto_replays"] is True, "journal_can_auto_replay")
    require(version["principles"]["application_update_never_auto_migrates_live_picture"] is True, "update_auto_migrates_live_picture")

    expected_input_change = "preserve_last_valid_and_block_writes_until_reconfirmed"
    require(transition(neutral, "input_semantics_changed")["live_picture_effect"] == expected_input_change, "neutral_input_change_policy_mismatch")
    binding_input_change = next(item for item in binding["binding_transitions"] if item["action"] == "input_semantics_changed")
    require(binding_input_change["live_state_effect"] == expected_input_change, "binding_input_change_policy_mismatch")

    binding_confirm = next(item for item in binding["binding_transitions"] if item["action"] == "confirm_binding_and_input")
    require(set(binding_confirm["requires"]) == {"technician_confirmation", "input_interpretation", "pre_change_checkpoint"}, "binding_confirm_guard_mismatch")
    require("pre_change_checkpoint" in transition(neutral, "confirm_input")["requires"], "neutral_confirm_without_checkpoint")

    expected_backup_fields = {
        "contract_schema_version", "parameter_schema_version", "created_at", "source_identity", "filter_identity",
        "input_interpretation", "output_profile", "algorithm_identities", "field_adjustments",
        "approved_checkpoint_revision", "application_version", "plugin_version", "resource_hashes",
        "compatibility_manifest", "checksum",
    }
    backup_fields = set(neutral["delivery_backup"]["required_fields"])
    require(backup_fields == expected_backup_fields, "delivery_backup_field_set_mismatch")
    filter_tuple = binding["identity_tuples"]["filter_identity"]
    exact_restore = binding["restore_matching"]["client_exact_restore"]["required_equal"]
    require(exact_restore == filter_tuple, "restore_identity_does_not_match_filter_identity")

    neutral_customer = set(neutral["roles"]["customer"]["permissions"])
    require(neutral_customer == {"view_delivery_status", "create_delivery_backup", "restore_delivery_backup"}, "neutral_customer_permission_expansion")
    version_customer = set(version["actor_permissions"]["customer"])
    require(version_customer == {"inspect_compatibility", "restore_exact", "restore_read_compatible"}, "version_customer_permission_expansion")
    require(recovery["principles"]["customer_has_no_undo_or_redo"] is True, "customer_can_undo_or_redo")

    restore_transition = transition(recovery, "request_explicit_restore")
    require(restore_transition["creates"] == ["restore_point"], "restore_without_restore_point")
    require(neutral["delivery_backup"]["restore_sequence"] == ["inspect", "validate_compatibility", "show_diff", "create_restore_point", "atomic_apply", "post_verify"], "restore_sequence_mismatch")
    require(set(version["derived_artifact"]["apply_requires"]) == {"exact_binding_identity", "pre_migration_restore_point", "atomic_swap", "post_verify"}, "migration_apply_guard_mismatch")

    neutral_private = set(neutral["delivery_backup"]["forbidden_fields"])
    recovery_private = set(recovery["privacy"]["forbidden"])
    require(neutral_private == recovery_private == {"raw_video_frames", "stream_key", "account_credentials", "unrelated_obs_configuration"}, "privacy_boundary_mismatch")
    require(version["derived_artifact"]["original_remains_unchanged"] is True, "migration_changes_original")

    acceptance_sets = [set(item["acceptance_scenarios"]) for item in contracts]
    require(all(any(scenario.startswith("future_second_camera") for scenario in scenarios) for scenarios in acceptance_sets), "future_multi_camera_not_covered_by_all_contracts")

    require(len(review["end_to_end_state_chain"]) == 10, "end_to_end_chain_count_changed")
    require(len(review["shared_invariants"]) == 12, "shared_invariant_count_changed")
    require(len(review["resolved_findings"]) == 4, "resolved_finding_count_changed")
    require(len(review["gate_criteria"]) == 8 and all(item["status"] == "passed" for item in review["gate_criteria"]), "gate_criteria_not_passed")
    require(review["p3_contract_blockers"] == [], "p3_contract_blocker_remaining")
    require(len(review["p4_validation_dependencies"]) == 5, "p4_dependency_count_changed")
    require(review["owner_decision"]["status"] == "approved", "owner_approval_missing")
    require(bool(review["owner_decision"].get("evidence")), "owner_approval_evidence_missing")
    require(review["gate_result"] == "passed_planning_only_v0_frozen", "gate_result_mismatch")

    print("p3_cross_contract: contracts=4, shared_invariants=12, passed")
    print("end_to_end_chain: stages=10, identity_checkpoint_restore_migration=consistent")
    print("audit_findings: resolved=4, contract_blockers=0")
    print("gate_criteria: passed=8, p4_validation_dependencies=5")
    print("owner_decision=approved")
    print("p3_gate_status=passed_planning_only_v0_frozen")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

