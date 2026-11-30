/* Disposable frontend experiment: complete metadata registration, never pixels. */
static char continue_expected[64];
static long long continue_value;
static bool continue_reuse_decision;

static bool continue_protection(const char *active, const char *protect)
{
    char receipt[MAX_PATH], hash[65], registry_hash[65];
    snprintf(receipt, sizeof(receipt), "%s.receipt", protect);
    if (!gate_file_hash(getenv("YX_P4_REGISTRY"), registry_hash)) return false;
    if (GetFileAttributesA(protect) == INVALID_FILE_ATTRIBUTES) {
        if (GetFileAttributesA(receipt) != INVALID_FILE_ATTRIBUTES || !CopyFileA(active, protect, TRUE)) return false;
        if (!gate_file_hash(protect, hash)) return false;
        obs_data_t *entry = data_create();
        data_set_string(entry, "protection_sha256", hash);
        data_set_string(entry, "registry_sha256", registry_hash);
        data_set_string(entry, "source_uuid", gate_bound_source);
        gate_set_int(entry, "scratch_value", gate_value());
        bool saved = gate_save_json(entry, receipt, "tmp", "bak");
        data_release(entry);
        if (!saved) return false;
    }
    obs_data_t *entry = gate_read_json(receipt);
    bool valid = entry && gate_file_hash(protect, hash) &&
        !strcmp(data_get_string(entry, "protection_sha256"), hash) &&
        !strcmp(data_get_string(entry, "registry_sha256"), registry_hash) &&
        !strcmp(data_get_string(entry, "source_uuid"), gate_bound_source) &&
        gate_get_int(entry, "scratch_value") == gate_value();
    if (entry) data_release(entry);
    return valid;
}

static bool continue_registration(const char *actor, bool confirmed, const char *expected_source)
{
    if (!gate_recovery_pending || strcmp(actor, "technician") || !confirmed ||
        strcmp(expected_source, gate_bound_source)) return false;
    const char *status = gate_classify_recovery();
    bool pending = !strcmp(status, "registration_pending_collection");
    if (!pending && strcmp(status, "registration_saved_unconfirmed")) return false;
    obs_data_t *entry = gate_read_json(getenv("YX_P4_REGISTRY"));
    if (!entry) return false;
    char next[64];
    snprintf(next, sizeof(next), "%s", data_get_string(entry, "new_context"));
    bool distinct = strcmp(next, data_get_string(entry, "previous_context")) != 0;
    UUID parsed;
    bool valid_uuid = UuidFromStringA((RPC_CSTR)next, &parsed) == RPC_S_OK;
    data_release(entry);
    if (!distinct || !valid_uuid || gate_context_count_for(next) != (pending ? 0 : 1)) return false;
    const char *decision = getenv("YX_P4_CONTINUE_DECISION");
    const char *protect = getenv("YX_P4_CONTINUE_PROTECT");
    const char *active = getenv("YX_P4_ACTIVE_FILE");
    if (!decision || !protect || !active) return false;
    obs_data_t *disk = gate_read_json(active);
    obs_data_t *modules = disk ? data_get_obj(disk, "modules") : NULL;
    obs_data_t *own = modules ? data_get_obj(modules, "yx_p4_context") : NULL;
    bool target_match = own && !strcmp(data_get_string(own, "obs_context_id"), context_id);
    if (own) data_release(own);
    if (modules) data_release(modules);
    if (disk) data_release(disk);
    if (!target_match || !continue_protection(active, protect)) return false;
    continue_reuse_decision = false;
    if (GetFileAttributesA(decision) != INVALID_FILE_ATTRIBUTES) {
        obs_data_t *existing = gate_read_json(decision);
        char hash[65];
        bool valid = !pending && existing && gate_file_hash(protect, hash) &&
            !strcmp(data_get_string(existing, "action"), "continue_registration") &&
            !strcmp(data_get_string(existing, "context"), next) &&
            !strcmp(data_get_string(existing, "source_uuid"), gate_bound_source) &&
            !strcmp(data_get_string(existing, "pre_continue_sha256"), hash) &&
            !strcmp(data_get_string(existing, "state"), "awaiting_reconfirmation");
        if (existing) data_release(existing);
        if (!valid) return false;
        continue_reuse_decision = true;
    }
    gate_fault_point("continue_protected");
    snprintf(continue_expected, sizeof(continue_expected), "%s", next);
    if (pending) {
        snprintf(context_id, sizeof(context_id), "%s", next);
        save_collection();
        record("continue_action", "save_original_transaction_context");
        gate_fault_point("continue_save_requested");
    } else {
        record("continue_action", "already_saved_reconcile_only");
    }
    return true;
}

static void CALLBACK continue_finish(HWND hwnd, UINT msg, UINT_PTR timer, DWORD now)
{
    (void)hwnd; (void)msg; (void)now;
    KillTimer(NULL, timer);
    const char *active = getenv("YX_P4_ACTIVE_FILE");
    obs_data_t *disk = gate_read_json(active);
    obs_data_t *modules = disk ? data_get_obj(disk, "modules") : NULL;
    obs_data_t *own = modules ? data_get_obj(modules, "yx_p4_context") : NULL;
    bool saved = own && !strcmp(data_get_string(own, "obs_context_id"), continue_expected) &&
                 !strcmp(context_id, continue_expected) && gate_context_count() == 1;
    if (own) data_release(own);
    if (modules) data_release(modules);
    if (disk) data_release(disk);
    gate_check("continue_original_new_id_saved", saved);
    if (saved) gate_fault_point("continue_saved");
    bool stored = false;
    if (saved && !continue_reuse_decision) {
        obs_data_t *decision = data_create();
        data_set_string(decision, "action", "continue_registration");
        data_set_string(decision, "context", context_id);
        data_set_string(decision, "source_uuid", gate_bound_source);
        data_set_string(decision, "state", "awaiting_reconfirmation");
        char hash[65];
        if (gate_file_hash(getenv("YX_P4_CONTINUE_PROTECT"), hash)) {
            data_set_string(decision, "pre_continue_sha256", hash);
            stored = gate_save_json(decision, getenv("YX_P4_CONTINUE_DECISION"), "tmp", "bak");
        }
        data_release(decision);
        if (stored) gate_fault_point("continue_decision_saved");
        obs_data_t *readback = stored ? gate_read_json(getenv("YX_P4_CONTINUE_DECISION")) : NULL;
        stored = readback && !strcmp(data_get_string(readback, "context"), context_id) &&
                 !strcmp(data_get_string(readback, "state"), "awaiting_reconfirmation");
        if (readback) data_release(readback);
    } else if (saved && continue_reuse_decision) {
        stored = true;
        record("continue_action", "existing_decision_reconciled");
    }
    gate_check("continue_decision_readback", stored);
    gate_check("continue_still_unconfirmed", gate_recovery_pending && !gate_bound && !gate_input_confirmed);
    gate_check("continue_write_denied", !gate_write("technician", context_id, gate_bound_source, 501));
    gate_check("continue_value_preserved", gate_value() == continue_value);
    char summary[128];
    snprintf(summary, sizeof(summary), "passed=%u failed=%u applied=%u", gate_passed, gate_failed, gate_applied);
    record("continue_summary", summary);
    close_scratch_host(NULL);
}

static void gate_continue_scenario(void)
{
    continue_value = gate_value();
    gate_check("continue_customer_denied", !continue_registration("customer", true, gate_bound_source));
    gate_check("continue_requires_confirmation", !continue_registration("technician", false, gate_bound_source));
    gate_check("continue_wrong_source_denied", !continue_registration("technician", true, "wrong"));
    bool accepted = continue_registration("technician", true, gate_bound_source);
    bool expect = !strcmp(getenv("YX_P4_CONTINUE_SCENARIO"), "accept");
    gate_check("continue_expected_decision", accepted == expect);
    if (accepted) {
        if (!SetTimer(NULL, 0, 750, continue_finish)) {
            gate_check("continue_timer_created", false);
            close_scratch_host(NULL);
        }
        return;
    }
    gate_check("continue_rejection_keeps_latch", gate_recovery_pending && !gate_bound && !gate_input_confirmed);
    gate_check("continue_rejection_value_preserved", gate_value() == continue_value);
    char summary[128];
    snprintf(summary, sizeof(summary), "passed=%u failed=%u applied=%u", gate_passed, gate_failed, gate_applied);
    record("continue_summary", summary);
    close_scratch_host(NULL);
}
