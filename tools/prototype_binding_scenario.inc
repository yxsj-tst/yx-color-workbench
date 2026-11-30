static void gate_identity_scenario(void)
{
    const char *mode = getenv("YX_P4_IDENTITY_SCENARIO");
    obs_source_t *parent = gate_scene(), *filter = identity_target();
    if (filter && !strcmp(mode, "rename")) identity_rename(filter, "P4 renamed filter");
    if (filter && (!strcmp(mode, "duplicate_same") || !strcmp(mode, "duplicate_distinct"))) {
        obs_data_t *settings = gate_settings(filter);
        obs_data_t *copy = tx_from_json(tx_json(settings));
        data_release(settings);
        if (!strcmp(mode, "duplicate_distinct")) data_set_string(copy, "p4_filter_instance_id", "");
        obs_source_t *second = identity_create("p4-identity-filter", "P4 second filter", copy);
        data_release(copy);
        if (second) { identity_add(parent, second); gate_release_source(second); }
    }
    if (filter && (!strcmp(mode, "rebuild") || !strcmp(mode, "missing"))) {
        identity_remove(parent, filter);
        if (!strcmp(mode, "rebuild")) {
            obs_source_t *replacement = identity_create("p4-identity-filter", "P4 rebuilt filter", NULL);
            if (replacement) { identity_add(parent, replacement); gate_release_source(replacement); }
        }
    }
    if (filter) gate_release_source(filter);
    if (parent) gate_release_source(parent);
    tx_ready = true;
    if (!strcmp(mode, "allow") || !strcmp(mode, "rename")) {
        gate_check("identity_exact_tuple_valid", identity_request_valid());
        gate_check("identity_snapshot_stamped", tx_snapshot(getenv("YX_P4_IDENTITY_SNAPSHOT")));
        gate_check("identity_filter_command_accepted", tx_command("technician", context_id, gate_bound_source, "scratch-input-v0", "binding1", 2, 8, 9) == 1);
        gate_check("identity_filter_readback", tx_matches(8, 9, 3));
        gate_check("identity_still_exact", identity_request_valid());
        gate_check("identity_stale_revision_rejected", tx_command("technician", context_id, gate_bound_source, "scratch-input-v0", "stale", 2, 10, 11) == 0);
        gate_check("identity_one_update", gate_applied == 1);
    } else {
        gate_check("identity_mismatch_or_conflict_detected", !identity_request_valid());
        gate_check("identity_command_rejected", tx_command("technician", context_id, gate_bound_source, "scratch-input-v0", "binding1", 2, 8, 9) == 0);
        gate_check("identity_snapshot_rejected", !tx_snapshot(getenv("YX_P4_IDENTITY_SNAPSHOT")));
        gate_check("identity_disk_confirmation_rejected", !persist_disk_matches());
        gate_check("identity_result_query_rejected", !strcmp(persist_query(), "identity_mismatch"));
        gate_check("identity_zero_updates", gate_applied == 0);
    }
    tx_ready = false;
    char summary[128];
    snprintf(summary, sizeof(summary), "passed=%u failed=%u applied=%u", gate_passed, gate_failed, gate_applied);
    record("identity_summary", summary);
    close_scratch_host(NULL);
}
