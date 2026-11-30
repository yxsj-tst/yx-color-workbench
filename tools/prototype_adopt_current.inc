/* Scratch-only manual adoption. Captures scene settings, NOT a product backup. */
static bool adopt_record_valid(const char *checkpoint, const char *decision)
{
    obs_data_t *cp = gate_read_json(checkpoint);
    obs_data_t *entry = gate_read_json(decision);
    char hash[65];
    bool valid = cp && entry && gate_file_hash(checkpoint, hash) &&
        !strcmp(data_get_string(entry, "checkpoint_sha256"), hash) &&
        !strcmp(data_get_string(entry, "checkpoint"), checkpoint) &&
        !strcmp(data_get_string(entry, "state"), "awaiting_reconfirmation") &&
        !strcmp(data_get_string(cp, "context"), context_id) &&
        !strcmp(data_get_string(cp, "source_uuid"), gate_bound_source) &&
        !strcmp(data_get_string(entry, "context"), context_id) &&
        !strcmp(data_get_string(entry, "source_uuid"), gate_bound_source) &&
        gate_get_int(cp, "scratch_value") == gate_value();
    if (cp) data_release(cp);
    if (entry) data_release(entry);
    return valid;
}

static bool adopt_current(const char *actor, bool confirmed, const char *expected_context,
                          const char *expected_source, long long expected_value,
                          const char *checkpoint, const char *decision)
{
    if (!gate_recovery_pending || strcmp(actor, "technician") || !confirmed ||
        !checkpoint || !decision || !context_id[0] || gate_context_count() != 1 ||
        strcmp(expected_context, context_id) || strcmp(expected_source, gate_bound_source) ||
        expected_value != gate_value() ||
        GetFileAttributesA(checkpoint) != INVALID_FILE_ATTRIBUTES ||
        GetFileAttributesA(decision) != INVALID_FILE_ATTRIBUTES) return false;
    obs_source_t *scene = gate_scene();
    if (!scene) return false;
    if (strcmp(gate_source_uuid(scene), expected_source)) { gate_release_source(scene); return false; }
    obs_data_t *settings = gate_settings(scene);
    obs_data_t *cp = data_create();
    data_set_string(cp, "schema", "scratch-adopt-work-checkpoint-v0");
    data_set_string(cp, "context", context_id);
    data_set_string(cp, "source_uuid", expected_source);
    data_set_obj(cp, "scratch_settings", settings);
    gate_set_int(cp, "scratch_value", expected_value);
    bool saved = gate_save_json(cp, checkpoint, "tmp", "bak");
    data_release(cp);
    data_release(settings);
    gate_release_source(scene);
    if (!saved) return false;
    char hash[65];
    if (!gate_file_hash(checkpoint, hash)) return false;
    obs_data_t *entry = data_create();
    data_set_string(entry, "action", "adopt_current");
    data_set_string(entry, "state", "awaiting_reconfirmation");
    data_set_string(entry, "context", context_id);
    data_set_string(entry, "source_uuid", expected_source);
    data_set_string(entry, "checkpoint", checkpoint);
    data_set_string(entry, "checkpoint_sha256", hash);
    saved = gate_save_json(entry, decision, "tmp", "bak");
    data_release(entry);
    if (!saved || !adopt_record_valid(checkpoint, decision)) return false;
    /* Deliberately do not release recovery_pending or grant input/binding readiness. */
    record("adopt_state", "awaiting_reconfirmation");
    return true;
}

static void gate_adopt_scenario(void)
{
    const char *cp = getenv("YX_P4_ADOPT_CHECKPOINT");
    const char *decision = getenv("YX_P4_ADOPT_DECISION");
    const char *mode = getenv("YX_P4_ADOPT_SCENARIO");
    long long before = gate_value();
    if (!strcmp(mode, "restart")) {
        gate_check("adopt_restart_record_valid", adopt_record_valid(cp, decision));
        gate_check("adopt_restart_remains_unconfirmed", gate_recovery_pending && !gate_bound && !gate_input_confirmed);
        gate_check("adopt_restart_command_denied", !gate_write("technician", context_id, gate_bound_source, 401));
        gate_check("adopt_restart_value_preserved", gate_value() == before);
        return;
    }
    char missing[MAX_PATH], orphan[MAX_PATH];
    snprintf(missing, sizeof(missing), "%s/missing-parent/file.json", cp);
    snprintf(orphan, sizeof(orphan), "%s.orphan", cp);
    gate_check("adopt_customer_denied", !adopt_current("customer", true, context_id, gate_bound_source, before, cp, decision));
    gate_check("adopt_requires_confirmation", !adopt_current("technician", false, context_id, gate_bound_source, before, cp, decision));
    gate_check("adopt_stale_value_denied", !adopt_current("technician", true, context_id, gate_bound_source, before + 1, cp, decision));
    gate_check("adopt_wrong_context_denied", !adopt_current("technician", true, "wrong", gate_bound_source, before, cp, decision));
    gate_check("adopt_wrong_source_denied", !adopt_current("technician", true, context_id, "wrong", before, cp, decision));
    gate_check("adopt_checkpoint_failure_denied", !adopt_current("technician", true, context_id, gate_bound_source, before, missing, decision));
    gate_check("adopt_decision_failure_denied", !adopt_current("technician", true, context_id, gate_bound_source, before, orphan, missing));
    gate_check("adopt_failures_keep_latch", gate_recovery_pending && !gate_bound && !gate_input_confirmed && gate_value() == before);
    gate_check("adopt_current_saved", adopt_current("technician", true, context_id, gate_bound_source, before, cp, decision));
    gate_check("adopt_record_readback", adopt_record_valid(cp, decision));
    gate_check("adopt_success_still_denies_write", !gate_write("technician", context_id, gate_bound_source, 301));
    gate_bound = gate_input_confirmed = true;
    gate_check("adopt_stale_ready_flags_denied", !gate_write("technician", context_id, gate_bound_source, 302));
    gate_bound = gate_input_confirmed = false;
    gate_check("adopt_live_value_preserved", gate_value() == before);
}
