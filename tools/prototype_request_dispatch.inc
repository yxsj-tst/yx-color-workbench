/* Trusted lab file gateway -> OBS UI-thread scratch execution adapter.
 * Raw untrusted JSON must pass Python strict parsing before this pinned batch.
 * No IPC/auth, color processing, recovery approval or committed claims.
 */
static obs_data_t *dispatch_load(void)
{
    const char *path = getenv("YX_P4_DISPATCH_BATCH"), *pin = getenv("YX_P4_DISPATCH_PIN");
    if (!path || !result_sha(pin)) return NULL;
    FILE *file = _fsopen(path, "rb", _SH_DENYWR);
    if (!file) return NULL;
    char *text = malloc(1024 * 1024 + 1);
    size_t size = text ? fread(text, 1, 1024 * 1024 + 1, file) : 0;
    bool ok = text && size && size <= 1024 * 1024 && !ferror(file);
    fclose(file);
    char hash[65];
    if (ok) { text[size] = 0; ok = strlen(text) == size && tx_hash(text, hash) && !strcmp(hash, pin); }
    obs_data_t *batch = ok ? tx_from_json(text) : NULL;
    free(text);
    return batch;
}

static bool dispatch_binding(obs_data_t *binding)
{
    obs_data_t *expected = gate_read_json(getenv("YX_P4_IDENTITY_REQUEST"));
    bool valid = binding && expected && identity_request_valid() && gate_context_count() == 1;
    const char *keys[] = {"installation_id", "obs_context_id", "obs_source_uuid", "filter_instance_id"};
    for (unsigned i = 0; valid && i < 4; ++i)
        valid = !strcmp(data_get_string(binding, keys[i]), data_get_string(expected, keys[i]));
    if (expected) data_release(expected);
    return valid;
}

static bool dispatch_fingerprint(obs_data_t *request, char hash[65])
{
    obs_data_t *binding = data_get_obj(request, "requested_binding");
    obs_data_t *compat = data_get_obj(request, "compatibility");
    obs_data_t *payload = data_get_obj(request, "payload");
    char input[65];
    bool ok = binding && compat && payload && tx_hash("scratch-input-v0", input) &&
        !strcmp(data_get_string(request, "schema"), "yx-color-workbench.scratch-command-request.v0-draft") &&
        (!strcmp(data_get_string(request, "action"), "set_scratch") ||
         !strcmp(data_get_string(request, "action"), "restore_scratch")) &&
        !strcmp(data_get_string(request, "input_semantics_hash"), input) &&
        !strcmp(data_get_string(compat, "algorithm"), "no-render-v0") &&
        !strcmp(data_get_string(compat, "parameter_schema"), "scratch-product-v0");
    if (ok) {
        /* Same integer-only canonical form as the strict gateway. All inserted
         * text is fixed ASCII or verified live UUIDs, not arbitrary JSON text. */
        char canonical[2048], payload_json[512];
        bool restore = !strcmp(data_get_string(request, "action"), "restore_scratch");
        if (restore) {
            const char *target = data_get_string(payload, "target_resource_id"), *protect = data_get_string(payload, "protection_resource_id");
            const char *thash = data_get_string(payload, "target_sha256"), *phash = data_get_string(payload, "protection_sha256");
            ok = identity_uuid(target) && identity_uuid(protect) && strcmp(target, protect) && result_sha(thash) && result_sha(phash);
            if (ok) snprintf(payload_json, sizeof(payload_json),
                "{\"protection_resource_id\":\"%s\",\"protection_sha256\":\"%s\",\"target_resource_id\":\"%s\",\"target_sha256\":\"%s\"}",
                protect, phash, target, thash);
        } else snprintf(payload_json, sizeof(payload_json), "{\"a\":%lld,\"b\":%lld}", gate_get_int(payload, "a"), gate_get_int(payload, "b"));
        if (!ok) goto fingerprint_done;
        int size = snprintf(canonical, sizeof(canonical),
            "yx-color-workbench.scratch-command-request.v0-draft\n"
            "{\"action\":\"%s\",\"compatibility\":{\"algorithm\":\"no-render-v0\",\"parameter_schema\":\"scratch-product-v0\"},"
            "\"expected_revision\":%lld,\"input_semantics_hash\":\"%s\",\"payload\":%s,"
            "\"requested_binding\":{\"filter_instance_id\":\"%s\",\"installation_id\":\"%s\",\"obs_context_id\":\"%s\",\"obs_source_uuid\":\"%s\"}}",
            restore ? "restore_scratch" : "set_scratch", gate_get_int(request, "expected_revision"), input, payload_json,
            data_get_string(binding, "filter_instance_id"), data_get_string(binding, "installation_id"),
            data_get_string(binding, "obs_context_id"), data_get_string(binding, "obs_source_uuid"));
        ok = size > 0 && size < sizeof(canonical) && tx_hash(canonical, hash);
    }
fingerprint_done:
    if (binding) data_release(binding);
    if (compat) data_release(compat);
    if (payload) data_release(payload);
    return ok;
}

static int dispatch_restore(obs_data_t *entry, obs_data_t *request, const char *hash)
{
    obs_data_t *resources = data_get_obj(entry, "resources"), *payload = data_get_obj(request, "payload");
    obs_data_t *target = resources ? data_get_obj(resources, "target") : NULL;
    obs_data_t *protection = resources ? data_get_obj(resources, "protection") : NULL;
    FILE *target_lock = NULL, *protection_lock = NULL;
    int applied = 0;
    if (!target || !protection || strcmp(data_get_string(target, "kind"), "target") ||
        strcmp(data_get_string(protection, "kind"), "protection")) goto restore_done;
    const char *tp = data_get_string(target, "path"), *pp = data_get_string(protection, "path");
    const char *work = data_get_string(resources, "working_path"), *intent = data_get_string(resources, "intent_path");
    if (!tp[0] || !pp[0] || !work[0] || !intent[0] || !strcmp(tp, pp)) goto restore_done;
    target_lock = _fsopen(tp, "rb", _SH_DENYWR);
    protection_lock = _fsopen(pp, "rb", _SH_DENYWR);
    char thash[65], phash[65];
    if (!target_lock || !protection_lock || !gate_file_hash(tp, thash) || !gate_file_hash(pp, phash) ||
        strcmp(thash, data_get_string(payload, "target_sha256")) || strcmp(phash, data_get_string(payload, "protection_sha256")) ||
        strcmp(thash, data_get_string(target, "sha256")) || strcmp(phash, data_get_string(protection, "sha256"))) goto restore_done;
    /* Trusted resource catalog owns these paths; locks prevent ordinary writes
     * while the existing checkpoint/protection gates reread their content. */
    applied = explicit_restore_core("technician", true, tp, thash, data_get_string(request, "command_id"),
        gate_get_int(request, "expected_revision"), pp, work, hash, intent);
restore_done:
    if (target_lock) fclose(target_lock);
    if (protection_lock) fclose(protection_lock);
    if (target) data_release(target);
    if (protection) data_release(protection);
    if (resources) data_release(resources);
    if (payload) data_release(payload);
    return applied;
}

static bool dispatch_one(obs_data_t *entry)
{
    obs_data_t *request = data_get_obj(entry, "request");
    obs_data_t *binding = request ? data_get_obj(request, "requested_binding") : NULL;
    if (!binding) { if (request) data_release(request); return false; }
    bool submit = !strcmp(data_get_string(request, "operation"), "submit");
    bool verified = dispatch_binding(binding);
    bool read = getenv("YX_P4_DISPATCH_READ") && !strcmp(getenv("YX_P4_DISPATCH_READ"), "1");
    bool write = getenv("YX_P4_DISPATCH_WRITE") && !strcmp(getenv("YX_P4_DISPATCH_WRITE"), "1");
    const char *command = data_get_string(request, "command_id");
    const char *outcome = submit ? "rejected" : "unknown";
    const char *execution = submit ? "rejected" : "unknown";
    const char *persistence = submit ? "not_applicable" : "unknown";
    const char *admission = "rejected", *reason = submit ? "verified_pre_mutation_rejection" :
        (read && !verified ? "identity_mismatch" : "evidence_incomplete_or_divergent");
    obs_data_t *live = NULL, *receipts = NULL, *ack = NULL, *result = NULL, *observed = NULL;
    bool expose = read && verified;
    if (expose && submit && write && !tx_faulted) {
        char hash[65];
        if (dispatch_fingerprint(request, hash) && !strcmp(hash, data_get_string(entry, "semantic_hash"))) {
            obs_data_t *payload = data_get_obj(request, "payload");
            tx_ready = true; /* Trusted isolated session only, never request-provided. */
            int applied = !strcmp(data_get_string(request, "action"), "restore_scratch") ? dispatch_restore(entry, request, hash) :
                tx_command_core("technician", context_id, gate_bound_source, "scratch-input-v0", command,
                gate_get_int(request, "expected_revision"), gate_get_int(payload, "a"), gate_get_int(payload, "b"), hash);
            tx_ready = false;
            data_release(payload);
            if (applied) { admission = "handled"; outcome = "accepted"; }
            else if (tx_faulted) {
                admission = "handled"; outcome = "unknown"; execution = "unknown";
                persistence = "unknown"; reason = "evidence_incomplete_or_divergent";
            }
        }
    }
    live = expose ? tx_read() : NULL;
    if (tx_valid(live)) {
        receipts = data_get_obj(live, "receipts");
        ack = receipts ? data_get_obj(receipts, command) : NULL;
        bool valid_ack = ack && result_sha(data_get_string(ack, "request_hash")) &&
            result_sha(data_get_string(ack, "result_hash")) && tx_has_value(ack, "result_revision") &&
            gate_get_int(ack, "result_revision") >= 0 &&
            gate_get_int(ack, "result_revision") <= gate_get_int(live, "revision");
        if (valid_ack && gate_get_int(ack, "result_revision") == gate_get_int(live, "revision"))
            valid_ack = !strcmp(data_get_string(ack, "result_hash"), data_get_string(live, "state_hash"));
        if (!submit) {
            if (ack && (!valid_ack || strcmp(data_get_string(ack, "request_hash"), data_get_string(request, "expected_request_hash"))))
                expose = false;
            else { admission = "handled"; reason = "no_durable_execution_evidence"; if (valid_ack) outcome = "accepted"; }
        }
        if (!strcmp(outcome, "accepted") && valid_ack) {
            execution = "accepted"; persistence = "pending"; reason = "awaiting_save_confirmation";
            result = data_create();
            gate_set_int(result, "revision", gate_get_int(ack, "result_revision"));
            data_set_string(result, "state_hash", data_get_string(ack, "result_hash"));
        } else if (submit && tx_faulted && valid_ack && !strcmp(outcome, "unknown") &&
                   !strcmp(data_get_string(ack, "request_hash"), data_get_string(entry, "semantic_hash"))) {
            execution = "accepted"; persistence = "unknown"; reason = "save_confirmation_unavailable";
            result = data_create();
            gate_set_int(result, "revision", gate_get_int(ack, "result_revision"));
            data_set_string(result, "state_hash", data_get_string(ack, "result_hash"));
        } else if (!strcmp(outcome, "accepted")) {
            outcome = "unknown"; execution = "unknown"; persistence = "unknown"; reason = "evidence_incomplete_or_divergent";
        }
        if (expose) {
            UUID id; RPC_CSTR text = NULL; char input[65];
            if (UuidCreate(&id) == RPC_S_OK && UuidToStringA(&id, &text) == RPC_S_OK && tx_hash("scratch-input-v0", input)) {
                observed = data_create();
                data_set_obj(observed, "verified_binding", binding);
                gate_set_int(observed, "revision", gate_get_int(live, "revision"));
                data_set_string(observed, "state_hash", data_get_string(live, "state_hash"));
                data_set_string(observed, "input_semantics_hash", input);
                data_set_string(observed, "observation_id", (const char *)text);
            }
            if (text) RpcStringFreeA(&text);
        }
    }
    obs_data_t *header = data_create();
    data_set_string(header, "schema", "yx-color-workbench.command-result.v0-draft");
    data_set_string(header, "operation", data_get_string(request, "operation"));
    data_set_string(header, "request_id", data_get_string(request, "request_id"));
    data_set_string(header, "command_id", command);
    data_set_obj(header, "requested_binding", binding);
    data_set_string(header, "request_status", admission);
    data_set_string(header, "outcome", outcome);
    data_set_string(header, "execution_status", execution);
    data_set_string(header, "persistence_status", persistence);
    data_set_string(header, "persistence_scope", "none");
    data_set_string(header, "reason", reason);
    data_set_string(header, "write_gate", "blocked");
    const char *json = tx_json(header);
    size_t length = strlen(json);
    const char *path = getenv("YX_P4_DISPATCH_RESULTS");
    FILE *file = path && length && json[length-1] == '}' ? _fsopen(path, "ab", _SH_DENYNO) : NULL;
    bool ok = false;
    if (file) {
        char hash[68] = "null";
        if (result) snprintf(hash, sizeof(hash), "\"%s\"", data_get_string(ack, "request_hash"));
        ok = fwrite(json, 1, length-1, file) == length-1 &&
            fprintf(file, ",\"request_hash\":%s,\"result\":%s,\"observed\":%s}\n", hash,
                    result ? tx_json(result) : "null", observed ? tx_json(observed) : "null") > 0;
        if (fflush(file)) ok = false;
        if (fclose(file)) ok = false;
    }
    data_release(header);
    if (result) data_release(result);
    if (observed) data_release(observed);
    if (ack) data_release(ack);
    if (receipts) data_release(receipts);
    if (live) data_release(live);
    data_release(binding); data_release(request);
    return ok;
}

static void gate_dispatch_scenario(void)
{
    unsigned before = gate_applied;
    obs_data_t *batch = dispatch_load();
    bool valid = batch && getenv("YX_P4_FULL_IDENTITY") &&
        !strcmp(data_get_string(batch, "schema"), "scratch-pinned-batch-v0");
    obs_data_array_t *entries = valid ? persist_get_array(batch, "entries") : NULL;
    if (entries && persist_array_count(entries) <= 64) {
        for (size_t i = 0; i < persist_array_count(entries); ++i) {
            obs_data_t *entry = persist_array_item(entries, i);
            bool ok = dispatch_one(entry);
            data_release(entry);
            gate_check("dispatch_response_written", ok);
            if (!ok) { tx_faulted = true; break; }
        }
    } else record("dispatch_batch", "rejected_before_execution");
    if (entries) persist_array_release(entries);
    if (batch) data_release(batch);
    tx_ready = false;
    save_collection();
    char summary[128];
    snprintf(summary, sizeof(summary), "passed=%u failed=%u applied=%u", gate_passed, gate_failed, gate_applied-before);
    record("dispatch_summary", summary);
    close_scratch_host(NULL);
}
