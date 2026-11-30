#!/usr/bin/env python3
"""Verify session, camera-position, OBS source, filter, and restore binding invariants."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / "contracts" / "session-source-binding-v0.json"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    canonical = {item["id"] for item in contract["canonical_identifiers"]}
    expected_canonical = {"installation_id", "obs_context_id", "obs_source_uuid", "filter_instance_id", "session_id", "camera_position_id", "binding_id"}
    require(canonical == expected_canonical, "canonical_identifier_set_changed")
    diagnostics = set(contract["diagnostic_identifiers_not_primary_keys"])
    require(not canonical & diagnostics, "diagnostic_identifier_used_as_primary_key")
    require({"obs_process_id", "source_display_name", "scene_item_id", "windows_device_path", "usb_port_path"} <= diagnostics, "unsafe_diagnostic_identifier_missing")

    tuples = contract["identity_tuples"]
    require(tuples["source_identity"] == ["installation_id", "obs_context_id", "obs_source_uuid"], "source_identity_changed")
    require(tuples["filter_identity"] == ["installation_id", "obs_context_id", "obs_source_uuid", "filter_instance_id"], "filter_identity_changed")
    require(tuples["binding_identity"] == ["session_id", "camera_position_id", "binding_id"], "binding_identity_changed")

    first_release = contract["first_release"]
    require(first_release["active_camera_positions_max"] == 1, "first_release_not_single_camera")
    require(first_release["schema_allows_multiple_camera_positions"] is True, "schema_blocks_future_multi_camera")

    entities = contract["entities"]
    require(set(entities) == {"session", "camera_position", "obs_context", "source", "filter_instance", "binding"}, "entity_set_changed")
    require(entities["camera_position"]["active_binding_max"] == 1, "camera_position_allows_multiple_active_bindings")
    require(entities["source"]["may_appear_in_multiple_scene_items"] is True, "scene_item_confused_with_source")
    require(entities["source"]["expected_active_product_filter_instances"] == 1, "source_filter_cardinality_changed")
    require(entities["filter_instance"]["attached_source_count"] == 1, "filter_can_attach_to_multiple_sources")
    require(entities["binding"]["requires_exactly_one"] == ["session_id", "camera_position_id", "source_identity", "filter_identity"], "binding_requirements_changed")

    states = set(contract["binding_states"])
    require(states == {"unbound", "candidate_selected", "bound_unconfirmed", "ready", "stale", "conflict", "missing"}, "binding_state_set_changed")
    transitions = {item["action"]: item for item in contract["binding_transitions"]}
    required_transitions = {"select_candidate", "create_or_adopt_filter", "confirm_binding_and_input", "source_renamed", "scene_item_duplicated", "obs_restarted_exact_identity", "device_fingerprint_changed", "input_semantics_changed", "source_or_filter_missing", "duplicate_product_filter_detected", "resolve_conflict", "explicit_rebind"}
    require(set(transitions) == required_transitions, "binding_transition_set_changed")
    for action in ("source_renamed", "scene_item_duplicated", "obs_restarted_exact_identity"):
        require(transitions[action]["to"] == "ready" and transitions[action]["identity_effect"] == "none", f"stable_identity_transition_changed:{action}")
    require(transitions["device_fingerprint_changed"]["to"] == "stale", "device_change_does_not_stale_binding")
    require(transitions["input_semantics_changed"]["to"] == "stale", "input_change_does_not_stale_binding")
    require(transitions["input_semantics_changed"]["live_state_effect"] == "preserve_last_valid_and_block_writes_until_reconfirmed", "input_change_policy_ambiguous_or_mutating")
    require(set(transitions["confirm_binding_and_input"]["requires"]) == {"technician_confirmation", "input_interpretation", "pre_change_checkpoint"}, "binding_confirmation_without_checkpoint")
    require(transitions["duplicate_product_filter_detected"]["to"] == "conflict", "duplicate_filter_not_conflict")
    require(transitions["duplicate_product_filter_detected"]["live_state_effect"] == "preserve_and_block_writes", "duplicate_filter_does_not_block_writes")
    require(set(transitions["explicit_rebind"]["requires"]) == {"technician_only", "show_identity_diff", "pre_change_checkpoint"}, "rebind_safety_requirements_changed")

    conflicts = set(contract["conflict_rules"])
    expected_conflicts = {"one_camera_position_cannot_have_multiple_active_bindings", "one_filter_instance_cannot_bind_multiple_camera_positions", "multiple_active_product_filters_on_one_source_is_conflict", "source_name_match_does_not_resolve_identity_mismatch", "device_fingerprint_match_does_not_resolve_identity_mismatch", "different_obs_context_never_exact_matches", "different_installation_never_exact_matches"}
    require(conflicts == expected_conflicts, "conflict_rule_set_changed")

    restore = contract["restore_matching"]
    exact = restore["client_exact_restore"]
    require(exact["required_equal"] == ["installation_id", "obs_context_id", "obs_source_uuid", "filter_instance_id"], "customer_restore_identity_changed")
    require(exact["allowed_actor"] == "customer" and exact["source_display_name_ignored"] is True, "customer_exact_restore_policy_changed")
    guided = restore["technician_guided_rebind"]
    require(set(guided["required"]) == {"show_identity_diff", "create_new_binding", "pre_change_checkpoint", "confirm_input_interpretation"}, "guided_rebind_requirements_changed")
    require(guided["allowed_actor"] == "technician" and guided["automatic_apply"] is False, "guided_rebind_actor_or_automation_changed")
    require(restore["mismatch_behavior_for_customer"] == "stop_without_mutation_and_request_technician", "customer_mismatch_can_mutate_live_state")

    fingerprint = contract["device_fingerprint"]
    require(fingerprint["can_authorize_restore"] is False, "device_fingerprint_can_authorize_restore")
    require(fingerprint["may_change_without_new_camera_position"] is True, "physical_device_confused_with_camera_position")
    require(len(contract["acceptance_scenarios"]) == 12, "acceptance_scenario_count_changed")

    print("binding_contract: identifiers=7, identity_tuples=3, entities=6, passed")
    print("binding_state_machine: states=7, transitions=12, conflicts=7, passed")
    print("restore_matching: exact_customer=true, guided_technician=true, mismatch_no_mutation=true")
    print("acceptance_scenarios=12")
    print("contract_status=planning_verified_runtime_not_implemented")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

