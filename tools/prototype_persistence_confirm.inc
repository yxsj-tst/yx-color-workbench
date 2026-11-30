/* Process-restart persistence confirmation experiment, not power-loss proof.
 * The low-level tx_command acknowledgement remains runtime-only.
 */
static unsigned persist_attempts;

static bool persist_disk_matches(void)
{
    if (!identity_request_valid()) return false;
    obs_data_t *disk = gate_read_json(getenv("YX_P4_ACTIVE_FILE"));
    if (!disk) return false;
    obs_data_t *modules = data_get_obj(disk, "modules");
    obs_data_t *own = modules ? data_get_obj(modules, "yx_p4_context") : NULL;
    bool context_match = own && !strcmp(data_get_string(own, "obs_context_id"), context_id);
    if (own) data_release(own);
    if (modules) data_release(modules);
    obs_data_array_t *sources = persist_get_array(disk, "sources");
    obs_data_t *persisted = NULL;
    unsigned matches = 0;
    if (sources) {
        for (size_t i = 0; i < persist_array_count(sources); ++i) {
            obs_data_t *source = persist_array_item(sources, i);
            if (!strcmp(data_get_string(source, "uuid"), gate_bound_source)) {
                ++matches;
                obs_data_t *settings = data_get_obj(source, "settings");
                if (persisted) data_release(persisted);
                persisted = settings ? data_get_obj(settings, "yx_p4_product") : NULL;
                if (getenv("YX_P4_FULL_IDENTITY")) {
                    if (persisted) { data_release(persisted); persisted = NULL; }
                    obs_data_array_t *filters = persist_get_array(source, "filters");
                    unsigned filter_count = 0;
                    obs_data_t *request = gate_read_json(getenv("YX_P4_IDENTITY_REQUEST"));
                    if (filters) {
                        for (size_t j = 0; j < persist_array_count(filters); ++j) {
                            obs_data_t *filter = persist_array_item(filters, j);
                            if (!strcmp(data_get_string(filter, "id"), "p4-identity-filter")) {
                                ++filter_count;
                                obs_data_t *fs = data_get_obj(filter, "settings");
                                if (fs && request && !strcmp(data_get_string(fs, "p4_filter_instance_id"), data_get_string(request, "filter_instance_id"))) {
                                    if (persisted) data_release(persisted);
                                    persisted = data_get_obj(fs, "yx_p4_product");
                                }
                                if (fs) data_release(fs);
                            }
                            data_release(filter);
                        }
                        persist_array_release(filters);
                    }
                    if (filter_count != 1 && persisted) { data_release(persisted); persisted = NULL; }
                    if (request) data_release(request);
                }
                if (settings) data_release(settings);
            }
            data_release(source);
        }
        persist_array_release(sources);
    }
    data_release(disk);
    obs_data_t *live = tx_read();
    bool valid = context_match && matches == 1 && tx_valid(persisted) && tx_valid(live) &&
        gate_get_int(persisted, "a") == gate_get_int(live, "a") &&
        gate_get_int(persisted, "b") == gate_get_int(live, "b") &&
        gate_get_int(persisted, "revision") == gate_get_int(live, "revision") &&
        !strcmp(data_get_string(persisted, "state_hash"), data_get_string(live, "state_hash"));
    obs_data_t *disk_receipts = persisted ? data_get_obj(persisted, "receipts") : NULL;
    obs_data_t *live_receipts = live ? data_get_obj(live, "receipts") : NULL;
    obs_data_t *disk_ack = disk_receipts ? data_get_obj(disk_receipts, "restore1") : NULL;
    obs_data_t *live_ack = live_receipts ? data_get_obj(live_receipts, "restore1") : NULL;
    valid = valid && disk_ack && live_ack &&
        gate_get_int(disk_ack, "result_revision") == gate_get_int(live_ack, "result_revision") &&
        !strcmp(data_get_string(disk_ack, "request_hash"), data_get_string(live_ack, "request_hash")) &&
        !strcmp(data_get_string(disk_ack, "result_hash"), data_get_string(live_ack, "result_hash"));
    if (disk_ack) data_release(disk_ack);
    if (live_ack) data_release(live_ack);
    if (disk_receipts) data_release(disk_receipts);
    if (live_receipts) data_release(live_receipts);
    if (persisted) data_release(persisted);
    if (live) data_release(live);
    return valid;
}

static bool persist_report(bool create)
{
    if (!identity_request_valid()) return false;
    const char *path = getenv("YX_P4_PERSIST_REPORT");
    char intent_hash[65], protection_hash[65], work_hash[65];
    if (!path || !gate_file_hash(getenv("YX_P4_RESTORE_INTENT"), intent_hash) ||
        !gate_file_hash(getenv("YX_P4_RESTORE_PROTECT"), protection_hash) ||
        !gate_file_hash(getenv("YX_P4_RESTORE_WORK"), work_hash)) return false;
    obs_data_t *live = tx_read();
    if (!tx_valid(live)) { if (live) data_release(live); return false; }
    obs_data_t *receipts = data_get_obj(live, "receipts");
    obs_data_t *ack = receipts ? data_get_obj(receipts, "restore1") : NULL;
    if (!ack) { if (receipts) data_release(receipts); data_release(live); return false; }
    if (create && GetFileAttributesA(path) == INVALID_FILE_ATTRIBUTES) {
        obs_data_t *entry = data_create();
        data_set_string(entry, "schema", "scratch-process-save-confirmation-v0");
        data_set_string(entry, "scope", "process_restart_readback_not_power_loss");
        data_set_string(entry, "status", "committed_unconfirmed");
        data_set_string(entry, "command_id", "restore1");
        data_set_string(entry, "context", context_id);
        data_set_string(entry, "source_uuid", gate_bound_source);
        identity_stamp(entry);
        data_set_string(entry, "state_hash", data_get_string(live, "state_hash"));
        data_set_string(entry, "request_hash", data_get_string(ack, "request_hash"));
        data_set_string(entry, "intent_sha256", intent_hash);
        data_set_string(entry, "protection_sha256", protection_hash);
        data_set_string(entry, "work_sha256", work_hash);
        gate_set_int(entry, "revision", gate_get_int(live, "revision"));
        bool saved = gate_save_json(entry, path, "tmp", "bak");
        data_release(entry);
        if (!saved) { data_release(ack); data_release(receipts); data_release(live); return false; }
    }
    obs_data_t *entry = gate_read_json(path);
    bool valid = entry && identity_envelope_valid(entry) && !strcmp(data_get_string(entry, "schema"), "scratch-process-save-confirmation-v0") &&
        !strcmp(data_get_string(entry, "scope"), "process_restart_readback_not_power_loss") &&
        !strcmp(data_get_string(entry, "status"), "committed_unconfirmed") &&
        !strcmp(data_get_string(entry, "command_id"), "restore1") &&
        !strcmp(data_get_string(entry, "context"), context_id) &&
        !strcmp(data_get_string(entry, "source_uuid"), gate_bound_source) &&
        !strcmp(data_get_string(entry, "state_hash"), data_get_string(live, "state_hash")) &&
        !strcmp(data_get_string(entry, "request_hash"), data_get_string(ack, "request_hash")) &&
        !strcmp(data_get_string(entry, "intent_sha256"), intent_hash) &&
        !strcmp(data_get_string(entry, "protection_sha256"), protection_hash) &&
        !strcmp(data_get_string(entry, "work_sha256"), work_hash) &&
        tx_has_value(entry, "revision") && gate_get_int(entry, "revision") == gate_get_int(live, "revision");
    if (entry) data_release(entry);
    data_release(ack); data_release(receipts); data_release(live);
    return valid;
}

static const char *persist_query(void)
{
    if (!identity_request_valid()) { tx_ready = false; tx_faulted = true; return "identity_mismatch"; }
    const char *restore_status = restore_reconcile();
    tx_ready = false; tx_faulted = true;
    record("persist_restore_status", restore_status);
    if (strcmp(restore_status, "completed_unconfirmed")) return "restore_incomplete_or_divergent";
    if (!persist_disk_matches()) return "disk_live_mismatch";
    if (GetFileAttributesA(getenv("YX_P4_PERSIST_REPORT")) == INVALID_FILE_ATTRIBUTES) return "saved_no_completion_record";
    return persist_report(false) ? "committed_unconfirmed" : "invalid_completion_record";
}

static void persist_finish(const char *status)
{
    tx_ready = false; tx_faulted = true;
    record("persist_state", status);
    if (strcmp(status, "committed_unconfirmed")) command_result_emit("submit", status);
    gate_check("persist_expected_status", !strcmp(status, getenv("YX_P4_PERSIST_EXPECTED")));
    gate_check("persist_live_preserved", tx_matches(3, 7, 3));
    gate_check("persist_single_update", gate_applied == 1);
    gate_check("persist_followup_blocked", tx_command("technician", context_id, gate_bound_source, "scratch-input-v0", "unexpected", 3, 8, 9) == 0);
    char summary[128];
    snprintf(summary, sizeof(summary), "passed=%u failed=%u applied=%u", gate_passed, gate_failed, gate_applied);
    record("persist_summary", summary);
    close_scratch_host(NULL);
}

static void CALLBACK persist_poll(HWND hwnd, UINT msg, UINT_PTR timer, DWORD now)
{
    (void)hwnd; (void)msg; (void)now;
    ++persist_attempts;
    bool complete = !strcmp(restore_reconcile(), "completed_unconfirmed") && persist_disk_matches();
    tx_ready = false; tx_faulted = true;
    if (!complete) {
        if (persist_attempts < 20) return;
        KillTimer(NULL, timer);
        persist_finish("persistence_unknown");
        return;
    }
    KillTimer(NULL, timer);
    record("persist_observation", "disk_state_receipt_and_work_verified");
    gate_fault_point("persist_verified");
    if (!persist_report(true) || strcmp(restore_reconcile(), "completed_unconfirmed") || !persist_disk_matches()) {
        persist_finish("completion_record_failed");
        return;
    }
    tx_ready = false; tx_faulted = true;
    gate_fault_point("persist_report_saved");
    record("persist_committed", "process_restart_readback_not_power_loss");
    command_result_emit("submit", "committed_unconfirmed");
    gate_fault_point("persist_committed");
    persist_finish("committed_unconfirmed");
}

static void gate_persist_scenario(void)
{
    if (!strcmp(getenv("YX_P4_PERSIST_SCENARIO"), "query")) {
        obs_data_t *live = tx_read();
        long long a = gate_get_int(live, "a"), b = gate_get_int(live, "b"), revision = gate_get_int(live, "revision");
        data_release(live);
        const char *status = persist_query();
        record("persist_query", status);
        command_result_emit("query", status);
        gate_check("persist_query_expected", !strcmp(status, getenv("YX_P4_PERSIST_EXPECTED")));
        gate_check("persist_query_unconfirmed", !tx_ready && gate_recovery_pending);
        tx_ready = true; /* A stale UI flag must not bypass unresolved confirmation. */
        gate_check("persist_query_stale_ready_blocked", tx_faulted && tx_command("technician", context_id, gate_bound_source, "scratch-input-v0", "unexpected", revision, 8, 9) == 0);
        tx_ready = false;
        gate_check("persist_query_live_preserved", tx_matches(a, b, revision));
        gate_check("persist_query_no_updates", gate_applied == 0);
        char summary[128];
        snprintf(summary, sizeof(summary), "passed=%u failed=%u applied=%u", gate_passed, gate_failed, gate_applied);
        record("persist_summary", summary);
        close_scratch_host(NULL);
        return;
    }
    tx_ready = true;
    int accepted = explicit_restore("technician", true, getenv("YX_P4_RESTORE_TARGET"),
        getenv("YX_P4_RESTORE_TARGET_HASH"), "restore1", 2,
        getenv("YX_P4_RESTORE_PROTECT"), getenv("YX_P4_RESTORE_WORK"));
    gate_check("persist_runtime_accepted_only", accepted == 1 && gate_applied == 1);
    tx_ready = false; tx_faulted = true;
    record("persist_state", "accepted_pending_persistence");
    if (accepted == 1) command_result_emit("submit", "accepted_pending_persistence");
    gate_check("persist_pending_blocks_updates", tx_command("technician", context_id, gate_bound_source, "scratch-input-v0", "unexpected", 3, 8, 9) == 0);
    if (accepted != 1) { persist_finish("restore_not_accepted"); return; }
    gate_fault_point("persist_before_save");
    if (!getenv("YX_P4_PERSIST_SKIP_SAVE")) save_collection();
    if (!SetTimer(NULL, 0, 100, persist_poll)) persist_finish("persistence_unknown");
}
