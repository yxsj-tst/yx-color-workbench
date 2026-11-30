/* Typed response producer at actual persistence callbacks. File transport is
 * isolated test plumbing, not IPC/authentication or a production request parser.
 */
static bool result_sha(const char *value)
{
    if (!value || strlen(value) != 64) return false;
    for (unsigned i = 0; i < 64; ++i)
        if (!((value[i] >= '0' && value[i] <= '9') || (value[i] >= 'a' && value[i] <= 'f'))) return false;
    return true;
}

static bool command_result_emit(const char *operation, const char *event)
{
    const char *path = getenv("YX_P4_RESULT_STREAM");
    if (!path) return true;
    const char *request_id = getenv("YX_P4_RESULT_REQUEST_ID");
    if (!getenv("YX_P4_FULL_IDENTITY") || !identity_uuid(request_id)) return false;
    obs_data_t *request = gate_read_json(getenv("YX_P4_IDENTITY_REQUEST"));
    if (!request) return false;
    obs_data_t *binding = data_create();
    const char *keys[] = {"installation_id", "obs_context_id", "obs_source_uuid", "filter_instance_id"};
    for (unsigned i = 0; i < 4; ++i) data_set_string(binding, keys[i], data_get_string(request, keys[i]));
    data_release(request);
    bool verified = identity_request_valid();
    bool known = false;
    const char *outcome = "unknown", *execution = "unknown", *persistence = "unknown", *scope = "none";
    const char *admission = "handled", *reason = "evidence_incomplete_or_divergent";
    if (!verified) {
        reason = !strcmp(operation, "query") ? "identity_mismatch" : "binding_changed";
        if (!strcmp(operation, "query")) admission = "rejected";
    } else if (!strcmp(event, "accepted_pending_persistence")) {
        known = true; outcome = "accepted"; execution = "accepted"; persistence = "pending";
        reason = "awaiting_save_confirmation";
    } else if (!strcmp(event, "committed_unconfirmed")) {
        known = true; outcome = "committed"; execution = "accepted"; persistence = "confirmed";
        scope = "process_restart_readback"; reason = "completion_verified";
    } else if (!strcmp(event, "completion_record_failed") || !strcmp(event, "persistence_unknown") || !strcmp(event, "saved_no_completion_record")) {
        known = true; execution = "accepted";
        reason = !strcmp(event, "completion_record_failed") ? "completion_record_unavailable" :
                 !strcmp(event, "persistence_unknown") ? "save_confirmation_unavailable" : "saved_state_without_completion_record";
    } else if (!strcmp(event, "disk_live_mismatch")) reason = "saved_live_state_divergence";
    else if (!strcmp(event, "invalid_completion_record")) reason = "invalid_completion_evidence";
    obs_data_t *live = verified ? tx_read() : NULL;
    obs_data_t *receipts = live ? data_get_obj(live, "receipts") : NULL;
    obs_data_t *ack = receipts ? data_get_obj(receipts, "restore1") : NULL;
    obs_data_t *result = NULL, *observed = NULL;
    char encoded_hash[68] = "null";
    bool ok = true;
    if (known) {
        ok = tx_valid(live) && ack && result_sha(data_get_string(ack, "request_hash")) &&
             result_sha(data_get_string(ack, "result_hash")) && tx_has_value(ack, "result_revision");
        if (ok) {
            result = data_create();
            gate_set_int(result, "revision", gate_get_int(ack, "result_revision"));
            data_set_string(result, "state_hash", data_get_string(ack, "result_hash"));
            snprintf(encoded_hash, sizeof(encoded_hash), "\"%s\"", data_get_string(ack, "request_hash"));
        }
    }
    if (verified && tx_valid(live)) {
        UUID id; RPC_CSTR observation_id = NULL;
        char input_hash[65];
        if (UuidCreate(&id) == RPC_S_OK && UuidToStringA(&id, &observation_id) == RPC_S_OK && tx_hash("scratch-input-v0", input_hash)) {
            observed = data_create();
            data_set_obj(observed, "verified_binding", binding);
            gate_set_int(observed, "revision", gate_get_int(live, "revision"));
            data_set_string(observed, "state_hash", data_get_string(live, "state_hash"));
            data_set_string(observed, "input_semantics_hash", input_hash);
            data_set_string(observed, "observation_id", (const char *)observation_id);
        }
        if (observation_id) RpcStringFreeA(&observation_id);
    }
    obs_data_t *header = data_create();
    data_set_string(header, "schema", "yx-color-workbench.command-result.v0-draft");
    data_set_string(header, "operation", operation);
    data_set_string(header, "request_id", request_id);
    data_set_string(header, "command_id", "restore1");
    data_set_obj(header, "requested_binding", binding);
    data_set_string(header, "request_status", admission);
    data_set_string(header, "outcome", outcome);
    data_set_string(header, "execution_status", execution);
    data_set_string(header, "persistence_status", persistence);
    data_set_string(header, "persistence_scope", scope);
    data_set_string(header, "reason", reason);
    data_set_string(header, "write_gate", "blocked");
    const char *json = tx_json(header);
    size_t length = strlen(json);
    FILE *stream = ok && length && json[length - 1] == '}' ? _fsopen(path, "ab", _SH_DENYNO) : NULL;
    if (stream) {
        ok = fwrite(json, 1, length - 1, stream) == length - 1 &&
            fprintf(stream, ",\"request_hash\":%s,\"result\":%s,\"observed\":%s}\n", encoded_hash,
                    result ? tx_json(result) : "null", observed ? tx_json(observed) : "null") > 0;
        if (fflush(stream)) ok = false;
        if (fclose(stream)) ok = false;
    } else ok = false;
    data_release(header); data_release(binding);
    if (result) data_release(result);
    if (observed) data_release(observed);
    if (ack) data_release(ack);
    if (receipts) data_release(receipts);
    if (live) data_release(live);
    if (!ok) { tx_ready = false; tx_faulted = true; record("result_stream_error", "keep_writes_blocked"); }
    return ok;
}
