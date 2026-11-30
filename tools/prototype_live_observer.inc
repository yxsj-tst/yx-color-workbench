/* Read-only lab mailbox, UI-thread observations in one running disposable OBS.
 * Only prevalidated pinned query slots, no incoming arbitrary commands/paths.
 */
static obs_data_t *live_observer_batch;
static obs_data_array_t *live_observer_entries;
static unsigned live_observer_processed, live_observer_ticks;

static void live_observer_finish(UINT_PTR timer)
{
    KillTimer(NULL, timer);
    if (live_observer_entries) persist_array_release(live_observer_entries);
    if (live_observer_batch) data_release(live_observer_batch);
    live_observer_entries = NULL; live_observer_batch = NULL;
    tx_ready = false;
    char summary[128];
    snprintf(summary, sizeof(summary), "queries=%u applied=%u", live_observer_processed, gate_applied);
    record("live_observer_summary", summary);
    close_scratch_host(NULL);
}

static void CALLBACK live_observer_poll(HWND hwnd, UINT message, UINT_PTR timer, DWORD now)
{
    (void)hwnd; (void)message; (void)now;
    ++live_observer_ticks;
    const char *stop = getenv("YX_P4_LIVE_STOP");
    if (live_observer_ticks > 600 || (stop && GetFileAttributesA(stop) != INVALID_FILE_ATTRIBUTES)) {
        live_observer_finish(timer); return;
    }
    FILE *trigger = _fsopen(getenv("YX_P4_LIVE_TRIGGER"), "rb", _SH_DENYNO);
    unsigned requested = 0;
    if (trigger) { fscanf(trigger, "%u", &requested); fclose(trigger); }
    if (!requested || requested != live_observer_processed + 1 || requested > persist_array_count(live_observer_entries)) return;
    const char *change_after = getenv("YX_P4_LIVE_CHANGE_AFTER");
    if (change_after && requested == (unsigned)atoi(change_after)) {
        obs_source_t *filter = identity_target();
        obs_data_t *settings = filter ? gate_settings(filter) : NULL;
        if (settings) {
            const char *mode = getenv("YX_P4_LIVE_CHANGE_MODE");
            if (mode && !strcmp(mode, "filter")) {
                UUID id; RPC_CSTR text = NULL;
                if (UuidCreate(&id) == RPC_S_OK && UuidToStringA(&id, &text) == RPC_S_OK) {
                    data_set_string(settings, "p4_filter_instance_id", (const char *)text);
                    RpcStringFreeA(&text);
                }
            } else {
                obs_data_t *state = data_get_obj(settings, "yx_p4_product");
                if (state) { data_set_string(state, "input", "lab-external-input-change"); data_release(state); }
            }
            gate_update(filter, settings); /* Explicit external-change fault, not a protocol command. */
            data_release(settings);
            record("live_observer_external_change", mode ? mode : "input");
        }
        if (filter) gate_release_source(filter);
    }
    obs_data_t *entry = persist_array_item(live_observer_entries, requested - 1);
    obs_data_t *request = data_get_obj(entry, "request");
    bool query_only = request && !strcmp(data_get_string(request, "operation"), "query");
    if (request) data_release(request);
    bool ok = query_only && dispatch_one(entry);
    data_release(entry);
    if (!ok) { record("gate_check_FAIL", "live_readonly_slot_failed"); live_observer_finish(timer); return; }
    live_observer_processed = requested;
    live_observer_ticks = 0;
    record("live_observer_query", "fresh_ui_thread_read");
}

static void gate_live_observer_begin(void)
{
    tx_ready = false;
    /* The dispatch writer cannot be enabled even by the lab environment. */
    _putenv_s("YX_P4_DISPATCH_WRITE", "0");
    live_observer_batch = dispatch_load();
    live_observer_entries = live_observer_batch ? persist_get_array(live_observer_batch, "entries") : NULL;
    if (!live_observer_entries || !persist_array_count(live_observer_entries) ||
        persist_array_count(live_observer_entries) > 64 || !identity_request_valid()) {
        record("gate_check_FAIL", "live_observer_invalid_setup"); close_scratch_host(NULL); return;
    }
    for (size_t i = 0; i < persist_array_count(live_observer_entries); ++i) {
        obs_data_t *entry = persist_array_item(live_observer_entries, i);
        obs_data_t *request = data_get_obj(entry, "request");
        bool query = request && !strcmp(data_get_string(request, "operation"), "query");
        if (request) data_release(request);
        data_release(entry);
        if (!query) { record("gate_check_FAIL", "live_observer_non_query"); close_scratch_host(NULL); return; }
    }
    UUID id; RPC_CSTR text = NULL;
    FILE *ready = NULL;
    if (UuidCreate(&id) == RPC_S_OK && UuidToStringA(&id, &text) == RPC_S_OK)
        ready = _fsopen(getenv("YX_P4_LIVE_READY"), "wb", _SH_DENYNO);
    if (ready) {
        fprintf(ready, "{\"pid\":%lu,\"instance_id\":\"%s\"}", GetCurrentProcessId(), (const char *)text);
        fclose(ready);
    }
    if (text) RpcStringFreeA(&text);
    if (!ready || !SetTimer(NULL, 0, 50, live_observer_poll)) {
        record("gate_check_FAIL", "live_observer_timer_failed"); close_scratch_host(NULL);
    } else record("live_observer", "ready_readonly");
}
