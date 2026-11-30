/* Scratch command gate experiment. Included only by the throwaway frontend probe.
 * The caller supplies isolated scene/evidence paths; no customer files are used.
 */
#include <bcrypt.h>
static obs_source_t *(*gate_scene)(void);
static obs_data_t *(*gate_settings)(const obs_source_t *);
static void (*gate_update)(obs_source_t *, obs_data_t *);
static void (*gate_release_source)(obs_source_t *);
static const char *(*gate_source_uuid)(const obs_source_t *);
static obs_data_t *(*gate_read_json)(const char *);
static bool (*gate_save_json)(obs_data_t *, const char *, const char *, const char *);
static long long (*gate_get_int)(obs_data_t *, const char *);
static void (*gate_set_int)(obs_data_t *, const char *, long long);
static const char *(*tx_json)(obs_data_t *);
static obs_data_t *(*tx_from_json)(const char *);
static bool (*tx_has_value)(obs_data_t *, const char *);
static obs_data_array_t *(*persist_get_array)(obs_data_t *, const char *);
static size_t (*persist_array_count)(obs_data_array_t *);
static obs_data_t *(*persist_array_item)(obs_data_array_t *, size_t);
static void (*persist_array_release)(obs_data_array_t *);
static unsigned gate_passed, gate_failed, gate_applied;
static bool gate_bound, gate_input_confirmed;
static bool gate_recovery_pending;
static char gate_bound_context[64], gate_bound_source[64];

static bool gate_file_hash(const char *path, char output[65])
{
    BCRYPT_ALG_HANDLE algorithm = NULL;
    BCRYPT_HASH_HANDLE hash = NULL;
    unsigned char bytes[4096], digest[32];
    bool valid = false;
    FILE *input = NULL;
    if (BCryptOpenAlgorithmProvider(&algorithm, BCRYPT_SHA256_ALGORITHM, NULL, 0) < 0) goto done;
    if (BCryptCreateHash(algorithm, &hash, NULL, 0, NULL, 0, 0) < 0) goto done;
    input = _fsopen(path, "rb", _SH_DENYNO);
    if (!input) goto done;
    size_t count;
    while ((count = fread(bytes, 1, sizeof(bytes), input)) != 0) {
        if (BCryptHashData(hash, bytes, (ULONG)count, 0) < 0) goto done;
    }
    if (ferror(input) || BCryptFinishHash(hash, digest, sizeof(digest), 0) < 0) goto done;
    for (unsigned i = 0; i < sizeof(digest); ++i) snprintf(output + i * 2, 3, "%02x", digest[i]);
    valid = true;
done:
    if (input) fclose(input);
    if (hash) BCryptDestroyHash(hash);
    if (algorithm) BCryptCloseAlgorithmProvider(algorithm, 0);
    return valid;
}

static void gate_fault_point(const char *point)
{
    const char *selected = getenv("YX_P4_INTERRUPT_AT");
    if (selected && !strcmp(selected, point)) {
        record("fault_injection", point);
        const char *mode = getenv("YX_P4_INTERRUPT_MODE");
        if (mode && !strcmp(mode, "terminate")) {
            TerminateProcess(GetCurrentProcess(), 77);
            /* Never resume registration if the termination request failed. */
            ExitProcess(79);
        }
        /* Intentional process-only interruption; no normal OBS frontend save. */
        ExitProcess(77);
    }
}

static bool gate_probe_init(HMODULE core, HMODULE frontend)
{
    RESOLVE(frontend, gate_scene, "obs_frontend_get_current_scene");
    RESOLVE(core, gate_settings, "obs_source_get_settings");
    RESOLVE(core, gate_update, "obs_source_update");
    RESOLVE(core, gate_release_source, "obs_source_release");
    RESOLVE(core, gate_source_uuid, "obs_source_get_uuid");
    RESOLVE(core, gate_read_json, "obs_data_create_from_json_file");
    RESOLVE(core, gate_save_json, "obs_data_save_json_safe");
    RESOLVE(core, gate_get_int, "obs_data_get_int");
    RESOLVE(core, gate_set_int, "obs_data_set_int");
    RESOLVE(core, tx_json, "obs_data_get_json");
    RESOLVE(core, tx_from_json, "obs_data_create_from_json");
    RESOLVE(core, tx_has_value, "obs_data_has_user_value");
    RESOLVE(core, persist_get_array, "obs_data_get_array");
    RESOLVE(core, persist_array_count, "obs_data_array_count");
    RESOLVE(core, persist_array_item, "obs_data_array_item");
    RESOLVE(core, persist_array_release, "obs_data_array_release");
    return true;
}

static void gate_check(const char *name, bool passed)
{
    if (passed) ++gate_passed; else ++gate_failed;
    record(passed ? "gate_check_pass" : "gate_check_FAIL", name);
}

static unsigned gate_context_count_for(const char *id)
{
    const char *directory = getenv("YX_P4_SCENES");
    if (!directory || !id[0]) return 0;
    char pattern[MAX_PATH], path[MAX_PATH];
    snprintf(pattern, sizeof(pattern), "%s/*.json", directory);
    WIN32_FIND_DATAA found;
    HANDLE handle = FindFirstFileA(pattern, &found);
    if (handle == INVALID_HANDLE_VALUE) return 0;
    unsigned count = 0;
    bool readable = true;
    do {
        if (found.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        snprintf(path, sizeof(path), "%s/%s", directory, found.cFileName);
        obs_data_t *payload = gate_read_json(path);
        if (!payload) { readable = false; break; }
        obs_data_t *modules = data_get_obj(payload, "modules");
        obs_data_t *own = modules ? data_get_obj(modules, "yx_p4_context") : NULL;
        if (own && !strcmp(data_get_string(own, "obs_context_id"), id)) ++count;
        if (own) data_release(own);
        if (modules) data_release(modules);
        data_release(payload);
    } while (FindNextFileA(handle, &found));
    DWORD final_error = GetLastError();
    FindClose(handle);
    if (!readable || final_error != ERROR_NO_MORE_FILES) return 0;
    return count;
}

static unsigned gate_context_count(void) { return gate_context_count_for(context_id); }

static long long gate_value(void)
{
    obs_source_t *scene = gate_scene();
    if (!scene) return -1;
    obs_data_t *settings = gate_settings(scene);
    long long value = gate_get_int(settings, "yx_p4_gate_probe_value");
    data_release(settings);
    gate_release_source(scene);
    return value;
}

static bool gate_write(const char *actor, const char *expected_context,
                       const char *expected_source, long long value)
{
    if (gate_recovery_pending) { record("write_denied", "recovery_requires_technician"); return false; }
    if (strcmp(actor, "technician")) { record("write_denied", "actor"); return false; }
    if (gate_context_count() != 1) { record("write_denied", "unknown_or_ambiguous_context"); return false; }
    if (!gate_bound || !gate_input_confirmed) { record("write_denied", "unconfirmed_binding_or_input"); return false; }
    if (strcmp(expected_context, context_id) || strcmp(gate_bound_context, context_id)) {
        record("write_denied", "context_mismatch"); return false;
    }
    obs_source_t *scene = gate_scene();
    if (!scene) return false;
    bool match = !strcmp(gate_source_uuid(scene), expected_source) &&
                 !strcmp(gate_source_uuid(scene), gate_bound_source);
    if (!match) { gate_release_source(scene); record("write_denied", "source_mismatch"); return false; }
    obs_data_t *settings = gate_settings(scene);
    gate_set_int(settings, "yx_p4_gate_probe_value", value);
    gate_update(scene, settings);
    data_release(settings);
    gate_release_source(scene);
    ++gate_applied;
    record("write_applied", "scratch_scene_settings_only");
    return true;
}

static bool gate_register_copy(const char *actor, bool confirmed, bool force_snapshot_failure)
{
    if (strcmp(actor, "technician") || !confirmed) return false;
    const char *active = getenv("YX_P4_ACTIVE_FILE");
    const char *checkpoint = getenv("YX_P4_CHECKPOINT");
    const char *registry = getenv("YX_P4_REGISTRY");
    if (!active || !checkpoint || !registry) return false;
    obs_data_t *payload = gate_read_json(active);
    if (!payload) return false;
    obs_data_t *modules = data_get_obj(payload, "modules");
    obs_data_t *own = modules ? data_get_obj(modules, "yx_p4_context") : NULL;
    char *current_name = collection_name();
    bool match = own && current_name && !strcmp(data_get_string(payload, "name"), current_name) &&
                 !strcmp(data_get_string(own, "obs_context_id"), context_id);
    if (current_name) free_mem(current_name);
    if (own) data_release(own);
    if (modules) data_release(modules);
    data_release(payload);
    if (!match) return false;
    char failure_path[MAX_PATH];
    snprintf(failure_path, sizeof(failure_path), "%s/missing-parent/checkpoint.json", checkpoint);
    if (!CopyFileA(active, force_snapshot_failure ? failure_path : checkpoint, TRUE)) return false;
    record("registration", "pre_change_checkpoint_created");
    gate_fault_point("checkpoint");
    char checkpoint_hash[65];
    if (!gate_file_hash(checkpoint, checkpoint_hash)) return false;
    char previous[64];
    snprintf(previous, sizeof(previous), "%s", context_id);
    new_context();
    obs_data_t *entry = data_create();
    data_set_string(entry, "previous_context", previous);
    data_set_string(entry, "new_context", context_id);
    data_set_string(entry, "checkpoint", checkpoint);
    data_set_string(entry, "checkpoint_sha256", checkpoint_hash);
    data_set_string(entry, "binding_state", "bound_unconfirmed");
    bool stored = gate_save_json(entry, registry, "tmp", "bak");
    data_release(entry);
    if (!stored) { snprintf(context_id, sizeof(context_id), "%s", previous); return false; }
    gate_fault_point("registry");
    gate_bound = false;
    gate_input_confirmed = false;
    save_collection();
    record("registration", "new_context_pending_save_unconfirmed");
    gate_fault_point("save_requested");
    return true;
}

static void CALLBACK gate_probe_finish(HWND hwnd, UINT msg, UINT_PTR timer, DWORD now)
{
    (void)hwnd; (void)msg; (void)now;
    KillTimer(NULL, timer);
    const char *interruption = getenv("YX_P4_INTERRUPT_AT");
    if (interruption && !strcmp(interruption, "collection_saved")) {
        if (gate_context_count() != 1) { record("fault_not_ready", "collection_not_saved"); ExitProcess(78); }
        gate_fault_point("collection_saved");
    }
    gate_check("registered_context_saved_unique", gate_context_count() == 1);
    gate_check("registration_does_not_confirm_input", !gate_bound && !gate_input_confirmed);
    long long before = gate_value();
    char previous_context[64];
    snprintf(previous_context, sizeof(previous_context), "%s", gate_bound_context);
    gate_check("unconfirmed_write_rejected", !gate_write("technician", context_id, gate_bound_source, 11) && gate_value() == before);
    gate_bound = true;
    gate_input_confirmed = true;
    snprintf(gate_bound_context, sizeof(gate_bound_context), "%s", context_id);
    record("confirmation", "explicit_test_binding_and_input");
    gate_check("customer_write_rejected", !gate_write("customer", context_id, gate_bound_source, 11) && gate_value() == before);
    gate_check("old_context_rejected", !gate_write("technician", previous_context, gate_bound_source, 11) && gate_value() == before);
    gate_check("wrong_source_rejected", !gate_write("technician", context_id, "wrong-source", 11) && gate_value() == before);
    gate_check("confirmed_write_readback", gate_write("technician", context_id, gate_bound_source, 11) && gate_value() == 11);
    const char *active = getenv("YX_P4_ACTIVE_FILE");
    const char *clone = getenv("YX_P4_INJECTED_CLONE");
    bool cloned = active && clone && CopyFileA(active, clone, TRUE);
    gate_check("late_duplicate_created", cloned && gate_context_count() == 2);
    gate_check("late_duplicate_blocks_next_write", !gate_write("technician", context_id, gate_bound_source, 22) && gate_value() == 11);
    char summary[128];
    snprintf(summary, sizeof(summary), "passed=%u failed=%u applied=%u", gate_passed, gate_failed, gate_applied);
    record("gate_summary", summary);
    close_scratch_host(NULL);
}

static const char *gate_classify_recovery(void)
{
    const char *checkpoint = getenv("YX_P4_CHECKPOINT");
    const char *registry = getenv("YX_P4_REGISTRY");
    obs_data_t *snapshot = checkpoint ? gate_read_json(checkpoint) : NULL;
    if (!snapshot) return "checkpoint_missing_or_invalid";
    obs_data_t *modules = data_get_obj(snapshot, "modules");
    obs_data_t *own = modules ? data_get_obj(modules, "yx_p4_context") : NULL;
    char old_context[64];
    snprintf(old_context, sizeof(old_context), "%s", own ? data_get_string(own, "obs_context_id") : "");
    if (own) data_release(own);
    if (modules) data_release(modules);
    data_release(snapshot);
    if (!registry || GetFileAttributesA(registry) == INVALID_FILE_ATTRIBUTES) return "checkpoint_only_no_registration";
    obs_data_t *entry = gate_read_json(registry);
    if (!entry) return "registration_corrupt";
    char computed[65];
    const char *result;
    if (!gate_file_hash(checkpoint, computed) || strcmp(computed, data_get_string(entry, "checkpoint_sha256"))) {
        result = "checkpoint_integrity_mismatch";
    } else if (!old_context[0] || strcmp(old_context, data_get_string(entry, "previous_context")) ||
               strcmp(checkpoint, data_get_string(entry, "checkpoint")) ||
               !data_get_string(entry, "new_context")[0]) {
        result = "registration_incomplete_or_mismatched";
    } else if (!strcmp(context_id, data_get_string(entry, "previous_context"))) {
        result = "registration_pending_collection";
    } else if (!strcmp(context_id, data_get_string(entry, "new_context"))) {
        result = "registration_saved_unconfirmed";
    } else {
        result = "identity_divergence";
    }
    data_release(entry);
    return result;
}

#include "prototype_filter_binding.inc"
#include "prototype_adopt_current.inc"
#include "prototype_continue_registration.inc"
#include "prototype_revision_transaction.inc"
#include "prototype_explicit_restore.inc"
#include "prototype_command_result.inc"
#include "prototype_request_dispatch.inc"
#include "prototype_live_observer.inc"
#include "prototype_persistence_confirm.inc"
#include "prototype_binding_scenario.inc"

static void gate_recovery_begin(void *unused)
{
    (void)unused;
    gate_recovery_pending = true;
    gate_bound = false;
    gate_input_confirmed = false;
    record("recovery_status", gate_classify_recovery());
    obs_source_t *scene = gate_scene();
    if (!scene) { record("gate_check_FAIL", "missing_recovery_scene"); close_scratch_host(NULL); return; }
    snprintf(gate_bound_source, sizeof(gate_bound_source), "%s", gate_source_uuid(scene));
    snprintf(gate_bound_context, sizeof(gate_bound_context), "%s", context_id);
    gate_release_source(scene);
    long long before = gate_value();
    gate_check("recovery_starts_unconfirmed", !gate_bound && !gate_input_confirmed);
    gate_check("recovery_command_rejected", !gate_write("technician", context_id, gate_bound_source, 99));
    gate_check("recovery_value_preserved", gate_value() == before);
    /* Even accidentally replayed cached ready flags must not defeat the latch. */
    gate_bound = true;
    gate_input_confirmed = true;
    gate_check("stale_ready_flags_cannot_bypass_recovery", !gate_write("technician", context_id, gate_bound_source, 199));
    gate_check("cached_state_attempt_preserves_value", gate_value() == before);
    gate_bound = false;
    gate_input_confirmed = false;
    if (getenv("YX_P4_LIVE_OBSERVER")) { gate_live_observer_begin(); return; }
    if (getenv("YX_P4_DISPATCH_BATCH")) { gate_dispatch_scenario(); return; }
    if (getenv("YX_P4_IDENTITY_SCENARIO")) { gate_identity_scenario(); return; }
    if (getenv("YX_P4_PERSIST_SCENARIO")) { gate_persist_scenario(); return; }
    if (getenv("YX_P4_RESTORE_SCENARIO")) { gate_restore_scenario(); return; }
    if (getenv("YX_P4_TX_SCENARIO")) { gate_tx_scenario(); return; }
    if (getenv("YX_P4_CONTINUE_SCENARIO")) { gate_continue_scenario(); return; }
    char summary[128];
    if (getenv("YX_P4_ADOPT_SCENARIO")) gate_adopt_scenario();
    snprintf(summary, sizeof(summary), "passed=%u failed=%u applied=%u", gate_passed, gate_failed, gate_applied);
    record("recovery_summary", summary);
    close_scratch_host(NULL);
}

static void gate_probe_begin(void *unused)
{
    (void)unused;
    obs_source_t *scene = gate_scene();
    if (!scene) { record("gate_check_FAIL", "missing_scratch_scene"); close_scratch_host(NULL); return; }
    snprintf(gate_bound_context, sizeof(gate_bound_context), "%s", context_id);
    snprintf(gate_bound_source, sizeof(gate_bound_source), "%s", gate_source_uuid(scene));
    gate_release_source(scene);
    gate_bound = true;
    gate_input_confirmed = true;
    long long before = gate_value();
    char original[64];
    snprintf(original, sizeof(original), "%s", context_id);
    gate_check("initial_duplicate_detected", gate_context_count() > 1);
    gate_check("initial_write_rejected", !gate_write("technician", context_id, gate_bound_source, 11) && gate_value() == before);
    snprintf(context_id, sizeof(context_id), "%s", "unknown-test-context");
    gate_check("unknown_context_rejected", !gate_write("technician", context_id, gate_bound_source, 11) && gate_value() == before);
    snprintf(context_id, sizeof(context_id), "%s", original);
    gate_check("customer_registration_rejected", !gate_register_copy("customer", true, false) && !strcmp(original, context_id));
    gate_check("unconfirmed_registration_rejected", !gate_register_copy("technician", false, false) && !strcmp(original, context_id));
    gate_check("checkpoint_failure_rejected", !gate_register_copy("technician", true, true) && !strcmp(original, context_id));
    bool enrolled = gate_register_copy("technician", true, false);
    gate_check("explicit_registration_new_context", enrolled && strcmp(original, context_id) != 0);
    if (!enrolled || !SetTimer(NULL, 0, 750, gate_probe_finish)) {
        record("gate_check_FAIL", "registration_or_timer_failed");
        close_scratch_host(NULL);
    }
}
