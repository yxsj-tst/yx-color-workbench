#!/usr/bin/env python3
"""Verify checkpoint, undo/redo, autosave, and crash-recovery invariants."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / "contracts" / "checkpoint-undo-recovery-v0.json"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))

    principles = contract["principles"]
    expected_principles = {
        "obs_live_state_is_authoritative", "reconnect_reads_before_any_write",
        "close_disconnect_or_crash_never_auto_reverts", "unconfirmed_state_never_auto_becomes_approved",
        "autosave_journal_never_auto_replays", "undo_requires_same_binding_and_input_semantics",
        "every_restore_has_pre_restore_point", "customer_has_no_undo_or_redo", "state_transactions_are_atomic",
    }
    require(set(principles) == expected_principles, "principle_set_changed")
    require(all(principles.values()), "required_principle_disabled")

    revision = contract["revision_contract"]
    require(revision["live_revision"] == "monotonic_per_filter_instance", "revision_scope_changed")
    require(revision["state_hash"] == "canonical_full_product_state", "state_hash_not_full_state")
    require(revision["command_id"] == "unique_and_idempotent", "commands_not_idempotent")
    require(revision["mutation_requires"] == ["exact_binding_identity", "confirmed_input_interpretation", "expected_base_revision", "command_id"], "mutation_guard_changed")
    require(revision["revision_mismatch_behavior"] == "block_write_read_obs_and_enter_divergent", "revision_mismatch_can_write")

    artifacts = contract["artifacts"]
    require(set(artifacts) == {"working_checkpoint", "undo_step", "approved_checkpoint", "restore_point", "autosave_journal", "delivery_backup"}, "artifact_set_changed")
    require(artifacts["working_checkpoint"]["approval"] == "not_approved", "working_checkpoint_is_approved")
    require(artifacts["undo_step"]["approval"] == "not_approved", "undo_step_is_approved")
    require(artifacts["approved_checkpoint"]["created_by"] == "explicit_technician_confirmation", "approved_checkpoint_not_explicit")
    require(artifacts["autosave_journal"]["approval"] == "never_approval_evidence", "autosave_can_approve")
    require(artifacts["delivery_backup"]["created_by"] == "explicit_technician_or_customer_request_from_approved_checkpoint", "delivery_not_from_approved_checkpoint")

    transaction = contract["transaction_contract"]
    require(transaction["live_mutation_sequence"] == ["validate_exact_binding_and_input", "capture_before_state", "submit_atomic_command_with_expected_revision", "obs_commit_or_reject", "read_acknowledged_revision_and_hash", "append_journal_ack"], "live_mutation_sequence_changed")
    gesture = transaction["continuous_gesture"]
    require(gesture["undo_unit"] == "one_complete_gesture", "gesture_creates_multiple_undo_steps")
    require(gesture["before_state_captured"] == "gesture_start", "gesture_before_state_wrong")
    require(gesture["intermediate_values"] == "live_but_not_individual_undo_steps", "intermediate_values_pollute_history")
    require(transaction["undo"]["applies_as"] == "new_atomic_live_transaction", "undo_not_atomic_transaction")
    require(set(transaction["undo"]["requires"]) == {"same_binding_identity", "same_input_interpretation", "matching_base_revision"}, "undo_guard_changed")
    require(transaction["redo"]["invalidated_by"] == "new_edit_after_undo", "redo_branch_not_invalidated")
    require(transaction["journal_failure_behavior"] == "preserve_last_obs_state_enter_recovery_degraded_and_block_new_adjustments", "journal_failure_can_continue_or_revert")

    states = set(contract["persistence_states"])
    expected_states = {"clean_ready", "adjusting", "interrupted_unconfirmed", "recovery_degraded", "divergent", "restore_in_progress", "faulted"}
    require(states == expected_states, "persistence_state_set_changed")
    transitions = {item["action"]: item for item in contract["transitions"]}
    expected_transitions = {"begin_adjustment", "apply_live_transaction", "undo", "redo", "confirm_adjustment", "close_disconnect_or_crash_while_adjusting", "reconnect_exact_revision_and_hash", "reconnect_with_difference", "journal_write_failed", "adopt_obs_as_new_working_base", "request_explicit_restore", "restore_succeeded", "restore_failed", "binding_or_input_changed"}
    require(set(transitions) == expected_transitions, "transition_set_changed")
    require(transitions["close_disconnect_or_crash_while_adjusting"]["to"] == "interrupted_unconfirmed", "interruption_not_unconfirmed")
    require(transitions["close_disconnect_or_crash_while_adjusting"]["live_picture_effect"] == "preserve_last_obs_state", "interruption_changes_live_picture")
    require(transitions["reconnect_exact_revision_and_hash"]["live_picture_effect"] == "none", "exact_reconnect_writes_live_state")
    require(transitions["reconnect_with_difference"]["to"] == "divergent", "difference_not_divergent")
    require(transitions["journal_write_failed"]["to"] == "recovery_degraded", "journal_failure_not_degraded")
    require(transitions["request_explicit_restore"]["creates"] == ["restore_point"], "restore_without_restore_point")
    require(set(transitions["restore_succeeded"]["requires"]) == {"atomic_apply", "post_verify"}, "restore_success_not_verified_atomic")
    require(transitions["binding_or_input_changed"]["live_picture_effect"] == "no_journal_replay", "old_history_replayed_after_semantic_change")

    recovery = contract["recovery_cases"]
    require(recovery["exact_identity_revision_and_hash"] == "restore_work_context_without_live_write", "exact_recovery_writes_obs")
    require(recovery["obs_live_state_newer_or_different"] == "enter_divergent_show_diff_no_auto_replay", "difference_auto_replays")
    require(recovery["journal_missing_or_corrupt"] == "read_obs_preserve_live_state_and_lose_only_unavailable_work_history", "corrupt_journal_overwrites_obs")
    require(recovery["obs_unavailable"] == "wait_read_only_no_restore_attempt", "restore_attempted_without_obs")

    retention = set(contract["retention_rules"])
    require("latest_approved_checkpoint_cannot_be_removed_by_journal_compaction" in retention, "approved_checkpoint_can_be_compacted")
    require("checkpoint_referenced_by_delivery_backup_cannot_be_removed_while_backup_is_supported" in retention, "delivery_checkpoint_can_be_removed")
    require("working_checkpoint_survives_interruption_until_confirm_revert_or_explicit_abandon" in retention, "working_checkpoint_lost_on_interruption")

    privacy = contract["privacy"]
    require(set(privacy["forbidden"]) == {"raw_video_frames", "stream_key", "account_credentials", "unrelated_obs_configuration"}, "privacy_boundary_changed")
    require(len(contract["acceptance_scenarios"]) == 14, "acceptance_scenario_count_changed")

    print("checkpoint_contract: principles=9, artifacts=6, passed")
    print("transaction_contract: revision_guards=4, gesture_coalescing=passed, undo_redo=passed")
    print("recovery_state_machine: states=7, transitions=14, no_auto_replay=passed")
    print("retention_privacy: protected_checkpoints=passed, forbidden_fields=4")
    print("acceptance_scenarios=14")
    print("contract_status=planning_verified_runtime_not_implemented")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

