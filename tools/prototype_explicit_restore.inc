/* Explicit technician restore of no-render scratch parameters only. */
typedef struct restore_params { long long a, b, revision; } restore_params;
static bool restore_interrupt_pending;

static void CALLBACK restore_saved_interrupt(HWND hwnd, UINT msg, UINT_PTR timer, DWORD now)
{
    (void)hwnd; (void)msg; (void)now;
    KillTimer(NULL, timer);
    gate_fault_point(getenv("YX_P4_INTERRUPT_AT"));
}

static bool restore_schedule_saved_interrupt(const char *point)
{
    const char *selected = getenv("YX_P4_INTERRUPT_AT");
    if (!selected || strcmp(selected, point)) return false;
    save_collection();
    restore_interrupt_pending = SetTimer(NULL, 0, 750, restore_saved_interrupt) != 0;
    if (!restore_interrupt_pending) { record("gate_check_FAIL", "restore_interrupt_timer"); }
    return true;
}

static bool restore_read(const char *path, const char *expected_hash, restore_params *out)
{
    char hash[65];
    if (!path || !gate_file_hash(path, hash) || (expected_hash && strcmp(expected_hash, hash))) return false;
    obs_data_t *cp = gate_read_json(path);
    obs_data_t *params = cp ? data_get_obj(cp, "params") : NULL;
    bool valid = cp && identity_envelope_valid(cp) && params && tx_has_value(params, "a") && tx_has_value(params, "b") &&
        tx_has_value(cp, "observed_revision") &&
        !strcmp(data_get_string(cp, "schema"), "scratch-product-checkpoint-v0") &&
        !strcmp(data_get_string(cp, "parameter_schema"), "scratch-product-v0") &&
        !strcmp(data_get_string(cp, "algorithm"), "no-render-v0") &&
        !strcmp(data_get_string(cp, "input"), "scratch-input-v0") &&
        !strcmp(data_get_string(cp, "context"), context_id) &&
        !strcmp(data_get_string(cp, "source_uuid"), gate_bound_source);
    if (valid) {
        out->a = gate_get_int(params, "a"); out->b = gate_get_int(params, "b");
        out->revision = gate_get_int(cp, "observed_revision");
        valid = out->a >= 0 && out->a <= 100 && out->b >= 0 && out->b <= 100 && out->revision >= 0 &&
            tx_state_hash(out->a, out->b, hash) && !strcmp(data_get_string(cp, "state_hash"), hash);
    }
    if (params) data_release(params);
    if (cp) data_release(cp);
    return valid;
}

static int explicit_restore_core(const char *actor, bool confirmed, const char *snapshot,
                             const char *snapshot_hash, const char *command,
                             long long base, const char *protection, const char *working,
                             const char *semantic_digest, const char *provided_intent)
{
    if (!tx_ready || tx_faulted || !identity_request_valid() || strcmp(actor, "technician") || !confirmed ||
        !snapshot_hash || !protection || !working || !strcmp(protection, working) ||
        !strcmp(snapshot, protection) || !strcmp(snapshot, working)) return 0;
    restore_params target;
    if (!restore_read(snapshot, snapshot_hash, &target)) return 0;
    obs_data_t *live = tx_read();
    if (!tx_valid(live)) { if (live) data_release(live); return 0; }
    long long a = gate_get_int(live, "a"), b = gate_get_int(live, "b"), revision = gate_get_int(live, "revision");
    obs_data_t *receipts = data_get_obj(live, "receipts");
    obs_data_t *prior = receipts ? data_get_obj(receipts, command) : NULL;
    bool replay = prior != NULL;
    if (prior) data_release(prior);
    if (receipts) data_release(receipts);
    data_release(live);
    if (!replay && base != revision) return 0;
    if (GetFileAttributesA(protection) == INVALID_FILE_ATTRIBUTES) {
        if (replay || !tx_snapshot(protection)) return 0;
    }
    char protection_hash[65];
    restore_params before;
    if (!gate_file_hash(protection, protection_hash) || !restore_read(protection, protection_hash, &before) ||
        before.revision != base || (!replay && (before.a != a || before.b != b))) return 0;
    record("restore_protection", "validated_before_submit");
    gate_fault_point("restore_protected");
    const char *intent_path = provided_intent ? provided_intent : getenv("YX_P4_RESTORE_INTENT");
    if (!intent_path) return 0;
    if (GetFileAttributesA(intent_path) == INVALID_FILE_ATTRIBUTES) {
        if (replay) return 0;
        obs_data_t *intent = data_create();
        data_set_string(intent, "schema", "scratch-restore-intent-v0");
        data_set_string(intent, "context", context_id);
        data_set_string(intent, "source_uuid", gate_bound_source);
        identity_stamp(intent);
        data_set_string(intent, "command_id", command);
        if (semantic_digest) data_set_string(intent, "request_hash", semantic_digest);
        data_set_string(intent, "target_sha256", snapshot_hash);
        data_set_string(intent, "protection_sha256", protection_hash);
        gate_set_int(intent, "base_revision", base);
        bool saved = gate_save_json(intent, intent_path, "tmp", "bak");
        data_release(intent);
        if (!saved) return 0;
    }
    obs_data_t *intent = gate_read_json(intent_path);
    bool intent_valid = intent && identity_envelope_valid(intent) && !strcmp(data_get_string(intent, "schema"), "scratch-restore-intent-v0") &&
        !strcmp(data_get_string(intent, "context"), context_id) &&
        !strcmp(data_get_string(intent, "source_uuid"), gate_bound_source) &&
        !strcmp(data_get_string(intent, "command_id"), command) &&
        (!semantic_digest || !strcmp(data_get_string(intent, "request_hash"), semantic_digest)) &&
        !strcmp(data_get_string(intent, "target_sha256"), snapshot_hash) &&
        !strcmp(data_get_string(intent, "protection_sha256"), protection_hash) &&
        gate_get_int(intent, "base_revision") == base;
    if (intent) data_release(intent);
    if (!intent_valid) return 0;
    gate_fault_point("restore_intent");
    int result = tx_command_core(actor, context_id, gate_bound_source, "scratch-input-v0", command,
                                 base, target.a, target.b, semantic_digest);
    if (result == 1) {
        gate_fault_point("restore_accepted_unsaved");
        if (restore_schedule_saved_interrupt("restore_accepted_saved")) return 0;
    }
    if (result == 1 && !tx_snapshot(working)) {
        tx_faulted = true; tx_ready = false;
        record("tx_outcome", "restore_work_checkpoint_failed_preserve_live");
        return 0;
    }
    if (result) {
        restore_params work;
        if (!restore_read(working, NULL, &work) || work.a != target.a || work.b != target.b || work.revision != tx_ack_revision) {
            tx_faulted = true; tx_ready = false;
            record("tx_outcome", "restore_work_checkpoint_unknown_preserve_live");
            return 0;
        }
    }
    if (result == 1 && restore_schedule_saved_interrupt("restore_work_saved")) return 0;
    return result;
}

static int explicit_restore(const char *actor, bool confirmed, const char *snapshot,
                             const char *snapshot_hash, const char *command,
                             long long base, const char *protection, const char *working)
{
    return explicit_restore_core(actor, confirmed, snapshot, snapshot_hash, command, base,
                                 protection, working, NULL, NULL);
}

/* Re-derive the safety latch from durable evidence and currently loaded OBS
 * state on every reconnect. No replay, checkpoint repair or auto compensation.
 */
static const char *restore_reconcile(void)
{
    tx_ready = false;
    tx_faulted = true;
    gate_recovery_pending = true;
    const char *intent_path = getenv("YX_P4_RESTORE_INTENT");
    if (!intent_path || GetFileAttributesA(intent_path) == INVALID_FILE_ATTRIBUTES) return "protection_without_intent";
    obs_data_t *intent = gate_read_json(intent_path);
    if (!intent) return "invalid_intent";
    const char *status = "invalid_intent";
    if (!identity_envelope_valid(intent) || strcmp(data_get_string(intent, "schema"), "scratch-restore-intent-v0") ||
        strcmp(data_get_string(intent, "context"), context_id) ||
        strcmp(data_get_string(intent, "source_uuid"), gate_bound_source) ||
        !tx_has_value(intent, "base_revision") || !data_get_string(intent, "command_id")[0]) goto done;
    long long base = gate_get_int(intent, "base_revision");
    restore_params before, target, work;
    if (base < 0 || base == LLONG_MAX) goto done;
    if (!restore_read(getenv("YX_P4_RESTORE_PROTECT"), data_get_string(intent, "protection_sha256"), &before) || before.revision != base) {
        status = "invalid_protection"; goto done;
    }
    if (!restore_read(getenv("YX_P4_RESTORE_TARGET"), data_get_string(intent, "target_sha256"), &target)) {
        status = "invalid_target"; goto done;
    }
    obs_data_t *live = tx_read();
    if (!tx_valid(live)) { if (live) data_release(live); status = "invalid_live_state"; goto done; }
    obs_data_t *receipts = data_get_obj(live, "receipts");
    obs_data_t *ack = receipts ? data_get_obj(receipts, data_get_string(intent, "command_id")) : NULL;
    if (receipts) data_release(receipts);
    long long revision = gate_get_int(live, "revision"), a = gate_get_int(live, "a"), b = gate_get_int(live, "b");
    status = "state_evidence_divergence";
    const char *working = getenv("YX_P4_RESTORE_WORK");
    if (!ack) {
        if (revision == base && a == before.a && b == before.b &&
            GetFileAttributesA(working) == INVALID_FILE_ATTRIBUTES) status = "pre_state_no_durable_ack";
    } else {
        char request[512], request_hash[65], result_hash[65];
        bool matches = identity_request_text(request, sizeof(request), context_id, gate_bound_source, "scratch-input-v0", base, target.a, target.b) &&
            tx_hash(request, request_hash) && tx_state_hash(target.a, target.b, result_hash) &&
            !strcmp(data_get_string(ack, "request_hash"), request_hash) &&
            !strcmp(data_get_string(ack, "result_hash"), result_hash) &&
            gate_get_int(ack, "result_revision") == base + 1 && revision == base + 1 && a == target.a && b == target.b;
        if (matches) {
            if (GetFileAttributesA(working) == INVALID_FILE_ATTRIBUTES) status = "applied_missing_work_checkpoint";
            else if (!restore_read(working, NULL, &work) || work.revision != revision || work.a != a || work.b != b)
                status = "invalid_work_checkpoint";
            else { status = "completed_unconfirmed"; tx_faulted = false; }
        }
        data_release(ack);
    }
    data_release(live);
done:
    data_release(intent);
    return status;
}

static void gate_restore_scenario(void)
{
    const char *target = getenv("YX_P4_RESTORE_TARGET");
    const char *hash = getenv("YX_P4_RESTORE_TARGET_HASH");
    const char *protection = getenv("YX_P4_RESTORE_PROTECT");
    const char *working = getenv("YX_P4_RESTORE_WORK");
    bool restart = !strcmp(getenv("YX_P4_RESTORE_SCENARIO"), "restart");
    if (!strcmp(getenv("YX_P4_RESTORE_SCENARIO"), "reconcile")) {
        obs_data_t *live = tx_read();
        long long a = live ? gate_get_int(live, "a") : -1, b = live ? gate_get_int(live, "b") : -1;
        long long revision = live ? gate_get_int(live, "revision") : -1;
        if (live) data_release(live);
        const char *status = restore_reconcile();
        record("restore_reconcile_status", status);
        gate_check("restore_reconcile_expected_status", !strcmp(status, getenv("YX_P4_RESTORE_EXPECTED")));
        gate_check("restore_reconcile_starts_unconfirmed", !tx_ready && gate_recovery_pending);
        gate_check("restore_reconcile_no_auto_command", tx_command("technician", context_id, gate_bound_source, "scratch-input-v0", "unexpected", revision, 8, 9) == 0);
        if (strcmp(status, "completed_unconfirmed")) {
            tx_ready = true; /* Deliberately replay a stale UI ready flag. */
            gate_check("restore_reconcile_stale_ready_blocked", tx_faulted && tx_command("technician", context_id, gate_bound_source, "scratch-input-v0", "unexpected", revision, 8, 9) == 0);
        } else gate_check("restore_reconcile_complete_not_auto_ready", !tx_ready);
        tx_ready = false;
        gate_check("restore_reconcile_live_preserved", tx_matches(a, b, revision));
        gate_check("restore_reconcile_zero_updates", gate_applied == 0);
    } else if (!strcmp(getenv("YX_P4_RESTORE_SCENARIO"), "interrupt")) {
        tx_ready = true;
        explicit_restore("technician", true, target, hash, "restore1", 2, protection, working);
        if (restore_interrupt_pending) return;
        gate_check("restore_fault_point_reached", false);
    } else if (!strcmp(getenv("YX_P4_RESTORE_SCENARIO"), "degraded")) {
        tx_ready = true;
        gate_check("restore_postcommit_record_failure_reported", explicit_restore("technician", true, target, hash, "restore1", 2, protection, working) == 0);
        gate_check("restore_postcommit_preserves_accepted_live", tx_matches(3, 7, 3) && gate_applied == 1);
        gate_check("restore_postcommit_blocks_commands", tx_faulted && !tx_ready && tx_command("technician", context_id, gate_bound_source, "scratch-input-v0", "followup", 3, 8, 9) == 0);
        gate_check("restore_postcommit_no_auto_rollback", tx_matches(3, 7, 3) && gate_applied == 1);
        save_collection();
    } else if (restart) {
        gate_check("restore_restart_state", tx_matches(3, 7, 3));
        gate_check("restore_restart_unconfirmed", !tx_ready && gate_recovery_pending);
        gate_check("restore_restart_without_confirmation_denied", explicit_restore("technician", true, target, hash, "restore1", 2, protection, working) == 0);
        tx_ready = true;
        record("tx_confirmation", "test_only_explicit_restore_retry");
        gate_check("restore_restart_replay_only", explicit_restore("technician", true, target, hash, "restore1", 2, protection, working) == 2 && tx_ack_revision == 3);
        gate_check("restore_restart_no_update", gate_applied == 0 && tx_matches(3, 7, 3));
    } else {
        gate_check("restore_initial_state", tx_matches(33, 44, 2));
        gate_check("restore_unconfirmed_denied", explicit_restore("technician", true, target, hash, "restore1", 2, protection, working) == 0);
        tx_ready = true;
        gate_check("restore_customer_denied", explicit_restore("customer", true, target, hash, "restore1", 2, protection, working) == 0);
        gate_check("restore_requires_explicit_choice", explicit_restore("technician", false, target, hash, "restore1", 2, protection, working) == 0);
        gate_check("restore_bad_file_hash_denied", explicit_restore("technician", true, target, "wrong", "restore1", 2, protection, working) == 0);
        const char *bad[] = {"context", "source", "input", "schema", "params"};
        for (unsigned i = 0; i < 5; ++i) {
            char path[MAX_PATH], key[96], badhash[65];
            snprintf(path, sizeof(path), "%s.%s", target, bad[i]);
            snprintf(key, sizeof(key), "restore_bad_%s_denied", bad[i]);
            gate_check(key, gate_file_hash(path, badhash) && explicit_restore("technician", true, path, badhash, "restore1", 2, protection, working) == 0);
        }
        gate_check("restore_stale_revision_denied", explicit_restore("technician", true, target, hash, "restore1", 1, protection, working) == 0);
        char missing[MAX_PATH];
        snprintf(missing, sizeof(missing), "%s/missing-parent/protection.json", protection);
        gate_check("restore_protection_failure_denied", explicit_restore("technician", true, target, hash, "restore1", 2, missing, working) == 0);
        gate_check("restore_rejections_preserve_live", tx_matches(33, 44, 2) && gate_applied == 0 && GetFileAttributesA(protection) == INVALID_FILE_ATTRIBUTES);
        gate_check("restore_explicit_commit", explicit_restore("technician", true, target, hash, "restore1", 2, protection, working) == 1 && tx_matches(3, 7, 3));
        gate_check("restore_retry_no_second_commit", explicit_restore("technician", true, target, hash, "restore1", 2, protection, working) == 2 && gate_applied == 1);
        gate_check("restore_revision_not_rolled_back", tx_ack_revision == 3 && tx_matches(3, 7, 3));
        save_collection();
    }
    tx_ready = false;
    char summary[128];
    snprintf(summary, sizeof(summary), "passed=%u failed=%u applied=%u", gate_passed, gate_failed, gate_applied);
    record("restore_summary", summary);
    close_scratch_host(NULL);
}
