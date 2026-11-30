/* No-render product-state seam, contained in scratch scene settings.
 * Single UI-thread command entry. This is NOT a production filter/IPC endpoint.
 */
#include <limits.h>
static bool tx_ready;
static bool tx_faulted;
static long long tx_ack_revision;

static bool tx_hash(const char *text, char out[65])
{
    BCRYPT_ALG_HANDLE algorithm = NULL;
    BCRYPT_HASH_HANDLE hash = NULL;
    unsigned char bytes[32];
    bool ok = BCryptOpenAlgorithmProvider(&algorithm, BCRYPT_SHA256_ALGORITHM, NULL, 0) >= 0;
    if (ok) ok = BCryptCreateHash(algorithm, &hash, NULL, 0, NULL, 0, 0) >= 0;
    if (ok) ok = BCryptHashData(hash, (PUCHAR)text, (ULONG)strlen(text), 0) >= 0;
    if (ok) ok = BCryptFinishHash(hash, bytes, sizeof(bytes), 0) >= 0;
    if (ok) for (unsigned i = 0; i < 32; ++i) snprintf(out + i * 2, 3, "%02x", bytes[i]);
    if (hash) BCryptDestroyHash(hash);
    if (algorithm) BCryptCloseAlgorithmProvider(algorithm, 0);
    return ok;
}

static bool tx_state_hash(long long a, long long b, char out[65])
{
    char text[256];
    snprintf(text, sizeof(text), "schema=scratch-product-v0;algorithm=no-render-v0;input=scratch-input-v0;a=%lld;b=%lld", a, b);
    return tx_hash(text, out);
}

static obs_data_t *tx_read(void)
{
    obs_source_t *scene = identity_target();
    if (!scene) return NULL;
    obs_data_t *settings = gate_settings(scene);
    obs_data_t *state = data_get_obj(settings, "yx_p4_product");
    data_release(settings);
    gate_release_source(scene);
    return state;
}

static bool tx_valid(obs_data_t *state)
{
    if (!state || !tx_has_value(state, "a") || !tx_has_value(state, "b") ||
        !tx_has_value(state, "revision") || !tx_has_value(state, "state_hash")) return false;
    if (!state || strcmp(data_get_string(state, "schema"), "scratch-product-v0") ||
        strcmp(data_get_string(state, "algorithm"), "no-render-v0") ||
        strcmp(data_get_string(state, "input"), "scratch-input-v0")) return false;
    long long a = gate_get_int(state, "a"), b = gate_get_int(state, "b");
    char hash[65];
    return a >= 0 && a <= 100 && b >= 0 && b <= 100 && gate_get_int(state, "revision") >= 0 &&
        tx_state_hash(a, b, hash) && !strcmp(data_get_string(state, "state_hash"), hash);
}

static bool tx_matches(long long a, long long b, long long revision)
{
    obs_data_t *state = tx_read();
    bool ok = tx_valid(state) && gate_get_int(state, "a") == a && gate_get_int(state, "b") == b &&
        gate_get_int(state, "revision") == revision;
    if (state) data_release(state);
    return ok;
}

/* Returns 1=applied, 2=prior acknowledgement, 0=rejected/unknown.
 * All mutation occurs only after validating the entire request and building a
 * fresh state+receipt object. Previous OBS data objects are never edited here.
 */
static int tx_command_core(const char *actor, const char *ctx, const char *source,
                      const char *input, const char *command_id,
                      long long base, long long a, long long b, const char *semantic_digest)
{
    tx_ack_revision = -1;
    if (!tx_ready || tx_faulted || !identity_request_valid() || strcmp(actor, "technician") ||
        strcmp(ctx, context_id) || strcmp(source, gate_bound_source) ||
        strcmp(input, "scratch-input-v0") || gate_context_count() != 1 ||
        !command_id[0] || strlen(command_id) > 63 || a < 0 || a > 100 || b < 0 || b > 100 || base < 0) return 0;
    for (const char *p = command_id; *p; ++p)
        if (!((*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z') ||
              (*p >= '0' && *p <= '9') || *p == '-' || *p == '_')) return 0;
    obs_source_t *scene = identity_target();
    if (!scene) return 0;
    obs_data_t *settings = gate_settings(scene);
    obs_data_t *state = data_get_obj(settings, "yx_p4_product");
    int result = 0;
    if ((!getenv("YX_P4_FULL_IDENTITY") && strcmp(gate_source_uuid(scene), source)) || !identity_request_valid() || !tx_valid(state)) goto done;
    char request[512], fingerprint[65];
    if (semantic_digest) {
        snprintf(fingerprint, sizeof(fingerprint), "%s", semantic_digest);
    } else {
        if (!identity_request_text(request, sizeof(request), ctx, source, input, base, a, b)) goto done;
        if (!tx_hash(request, fingerprint)) goto done;
    }
    obs_data_t *receipts = data_get_obj(state, "receipts");
    if (!receipts) goto done;
    obs_data_t *prior = data_get_obj(receipts, command_id);
    data_release(receipts);
    if (prior) {
        if (!strcmp(data_get_string(prior, "request_hash"), fingerprint)) {
            tx_ack_revision = gate_get_int(prior, "result_revision");
            result = 2;
            record("tx_replay", command_id);
        }
        data_release(prior);
        goto done;
    }
    long long revision = gate_get_int(state, "revision");
    if (base != revision || revision == LLONG_MAX) goto done;
    obs_data_t *next = tx_from_json(tx_json(state));
    if (!next) goto done;
    char state_hash[65];
    if (!tx_state_hash(a, b, state_hash)) { data_release(next); goto done; }
    gate_set_int(next, "a", a);
    gate_set_int(next, "b", b);
    gate_set_int(next, "revision", revision + 1);
    data_set_string(next, "state_hash", state_hash);
    receipts = data_get_obj(next, "receipts");
    obs_data_t *ack = data_create();
    data_set_string(ack, "request_hash", fingerprint);
    gate_set_int(ack, "result_revision", revision + 1);
    data_set_string(ack, "result_hash", state_hash);
    data_set_obj(receipts, command_id, ack);
    data_release(ack);
    data_release(receipts);
    obs_data_t *updated = tx_from_json(tx_json(settings));
    if (!updated) { data_release(next); goto done; }
    data_set_obj(updated, "yx_p4_product", next);
    gate_update(scene, updated);
    data_release(updated);
    ++gate_applied;
    data_release(next);
    if (tx_matches(a, b, revision + 1)) {
        tx_ack_revision = revision + 1;
        result = 1;
        record("tx_applied", command_id);
    } else {
        tx_faulted = true;
        record("tx_outcome", "readback_unknown_block_further_commands");
    }
done:
    if (state) data_release(state);
    data_release(settings);
    gate_release_source(scene);
    return result;
}

static int tx_command(const char *actor, const char *ctx, const char *source,
                      const char *input, const char *command_id,
                      long long base, long long a, long long b)
{
    return tx_command_core(actor, ctx, source, input, command_id, base, a, b, NULL);
}

static bool tx_snapshot(const char *path)
{
    obs_data_t *state = tx_read();
    if (!identity_request_valid() || !tx_valid(state) || GetFileAttributesA(path) != INVALID_FILE_ATTRIBUTES) {
        if (state) data_release(state);
        return false;
    }
    obs_data_t *snapshot = data_create(), *params = data_create();
    data_set_string(snapshot, "schema", "scratch-product-checkpoint-v0");
    data_set_string(snapshot, "approval", "not_approved");
    data_set_string(snapshot, "context", context_id);
    data_set_string(snapshot, "source_uuid", gate_bound_source);
    identity_stamp(snapshot);
    data_set_string(snapshot, "algorithm", data_get_string(state, "algorithm"));
    data_set_string(snapshot, "input", data_get_string(state, "input"));
    data_set_string(snapshot, "parameter_schema", data_get_string(state, "schema"));
    data_set_string(snapshot, "state_hash", data_get_string(state, "state_hash"));
    gate_set_int(snapshot, "observed_revision", gate_get_int(state, "revision"));
    gate_set_int(params, "a", gate_get_int(state, "a"));
    gate_set_int(params, "b", gate_get_int(state, "b"));
    data_set_obj(snapshot, "params", params);
    bool saved = gate_save_json(snapshot, path, "tmp", "bak");
    data_release(params); data_release(snapshot); data_release(state);
    return saved;
}

static void gate_tx_scenario(void)
{
    const char *mode = getenv("YX_P4_TX_SCENARIO");
    const char *source = gate_bound_source;
    const char *input = "scratch-input-v0";
    bool restart = !strcmp(mode, "restart");
    if (!strcmp(mode, "corrupt")) {
        tx_ready = true;
        gate_check("tx_corrupt_state_denied", tx_command("technician", context_id, source, input, "bad", 0, 1, 2) == 0);
        gate_check("tx_corrupt_snapshot_denied", !tx_snapshot(getenv("YX_P4_TX_SNAPSHOT")));
    } else if (restart) {
        gate_check("tx_restart_state", tx_matches(33, 44, 2));
        gate_check("tx_restart_unconfirmed", !tx_ready && gate_recovery_pending);
        gate_check("tx_restart_command_denied", tx_command("technician", context_id, source, input, "c3", 2, 55, 66) == 0);
        tx_ready = true; /* Explicit test confirmation, not automatic reconnect. */
        record("tx_confirmation", "test_only_explicit_ready");
        gate_check("tx_restart_old_command_replay", tx_command("technician", context_id, source, input, "c1", 0, 11, 22) == 2 && tx_ack_revision == 1);
        gate_check("tx_restart_replay_preserves_newer_state", tx_matches(33, 44, 2));
    } else {
        gate_check("tx_initial_state", tx_matches(3, 7, 0));
        gate_check("tx_snapshot_saved", tx_snapshot(getenv("YX_P4_TX_SNAPSHOT")));
        gate_check("tx_snapshot_is_read_only", tx_matches(3, 7, 0) && gate_applied == 0);
        gate_check("tx_unconfirmed_denied", tx_command("technician", context_id, source, input, "c1", 0, 11, 22) == 0);
        tx_ready = true;
        record("tx_confirmation", "test_only_explicit_ready");
        gate_check("tx_customer_denied", tx_command("customer", context_id, source, input, "c1", 0, 11, 22) == 0);
        gate_check("tx_wrong_context_denied", tx_command("technician", "wrong", source, input, "c1", 0, 11, 22) == 0);
        gate_check("tx_wrong_source_denied", tx_command("technician", context_id, "wrong", input, "c1", 0, 11, 22) == 0);
        gate_check("tx_wrong_input_denied", tx_command("technician", context_id, source, "wrong", "c1", 0, 11, 22) == 0);
        gate_check("tx_wrong_revision_denied", tx_command("technician", context_id, source, input, "c1", 1, 11, 22) == 0);
        gate_check("tx_invalid_second_field_denied", tx_command("technician", context_id, source, input, "c1", 0, 11, 101) == 0);
        gate_check("tx_rejections_preserve_both_fields", tx_matches(3, 7, 0) && gate_applied == 0);
        gate_check("tx_first_commit", tx_command("technician", context_id, source, input, "c1", 0, 11, 22) == 1 && tx_ack_revision == 1 && tx_matches(11, 22, 1));
        gate_check("tx_immediate_retry", tx_command("technician", context_id, source, input, "c1", 0, 11, 22) == 2 && tx_ack_revision == 1 && gate_applied == 1);
        gate_check("tx_id_reuse_different_payload_denied", tx_command("technician", context_id, source, input, "c1", 0, 12, 22) == 0 && tx_matches(11, 22, 1));
        gate_check("tx_stale_new_command_denied", tx_command("technician", context_id, source, input, "stale", 0, 33, 44) == 0);
        gate_check("tx_second_commit", tx_command("technician", context_id, source, input, "c2", 1, 33, 44) == 1 && tx_ack_revision == 2 && tx_matches(33, 44, 2));
        gate_check("tx_historical_retry_ack", tx_command("technician", context_id, source, input, "c1", 0, 11, 22) == 2 && tx_ack_revision == 1);
        gate_check("tx_historical_retry_preserves_newer_state", tx_matches(33, 44, 2) && gate_applied == 2);
        save_collection();
    }
    tx_ready = false;
    char summary[128];
    snprintf(summary, sizeof(summary), "passed=%u failed=%u applied=%u", gate_passed, gate_failed, gate_applied);
    record("tx_summary", summary);
    close_scratch_host(NULL);
}
