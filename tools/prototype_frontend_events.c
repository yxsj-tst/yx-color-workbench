/* Throwaway OBS 30 public-SDK event probe. Scratch portable hosts only.
 * Dynamically resolves public C APIs; does not link Qt or OBS private APIs.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <rpc.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <share.h>
#include <obs-module.h>
#include <obs-frontend-api.h>

OBS_DECLARE_MODULE()
MODULE_EXPORT const char *obs_module_description(void) { return "P4 isolated collection event probe"; }
MODULE_EXPORT const char *obs_module_name(void) { return "P4 Context Probe"; }

static FILE *trace;
static unsigned sequence;
static char context_id[64];
static bool queued;
static void (*add_event)(obs_frontend_event_cb, void *);
static void (*remove_event)(obs_frontend_event_cb, void *);
static void (*add_save)(obs_frontend_save_cb, void *);
static void (*remove_save)(obs_frontend_save_cb, void *);
static void (*add_preload)(obs_frontend_save_cb, void *);
static void (*remove_preload)(obs_frontend_save_cb, void *);
static char *(*collection_name)(void);
static bool (*add_collection)(const char *);
static void (*set_collection)(const char *);
static void (*save_collection)(void);
static void (*queue_task)(enum obs_task_type, obs_task_t, void *, bool);
static void (*free_mem)(void *);
static obs_data_t *(*data_create)(void);
static obs_data_t *(*data_get_obj)(obs_data_t *, const char *);
static void (*data_set_obj)(obs_data_t *, const char *, obs_data_t *);
static const char *(*data_get_string)(obs_data_t *, const char *);
static void (*data_set_string)(obs_data_t *, const char *, const char *);
static void (*data_release)(obs_data_t *);
static const char *(*runtime_version)(void);
static void *(*main_window_handle)(void);
static void record(const char *kind, const char *detail);
static bool gate_probe_init(HMODULE core, HMODULE frontend);
static void gate_probe_begin(void *unused);
static void gate_recovery_begin(void *unused);
static bool identity_probe_init(HMODULE core);

static void close_scratch_host(void *unused)
{
    (void)unused;
    record("action", "close_scratch_host");
    PostMessageW((HWND)main_window_handle(), WM_CLOSE, 0, 0);
}

static void record(const char *kind, const char *detail)
{
    char *name = collection_name ? collection_name() : NULL;
    fprintf(trace, "%u\t%s\t%s\tcontext=%s\tcollection=%s\n", ++sequence,
            kind, detail, context_id, name ? name : "");
    fflush(trace);
    if (name) free_mem(name);
}

static void new_context(void)
{
    UUID value;
    RPC_CSTR text = NULL;
    UuidCreate(&value);
    UuidToStringA(&value, &text);
    snprintf(context_id, sizeof(context_id), "%s", text ? (const char *)text : "UUID_FAILURE");
    if (text) RpcStringFreeA(&text);
}

static void preload(obs_data_t *data, bool saving, void *unused)
{
    (void)saving; (void)unused;
    obs_data_t *own = data_get_obj(data, "yx_p4_context");
    const char *id = own ? data_get_string(own, "obs_context_id") : "";
    snprintf(context_id, sizeof(context_id), "%s", id);
    if (!context_id[0]) new_context();
    record("preload", id[0] ? "existing_metadata" : "new_test_metadata");
    if (own) data_release(own);
}

static void saved(obs_data_t *data, bool saving, void *unused)
{
    (void)unused;
    if (saving) {
        if (!context_id[0]) new_context();
        obs_data_t *own = data_create();
        data_set_string(own, "obs_context_id", context_id);
        data_set_obj(data, "yx_p4_context", own);
        data_release(own);
        record("save_callback", "saving=true");
    } else {
        record("save_callback", "saving=false(load)");
    }
}

static void scripted_operations(void *unused)
{
    (void)unused;
    char *base = collection_name();
    record("action", "save_initial");
    save_collection();
    record("action", "create_P4-B");
    bool added = add_collection("P4-B");
    record("action_result", added ? "add_collection=true" : "add_collection=false");
    record("action", "save_P4-B");
    save_collection();
    record("action", "switch_back_to_initial");
    if (base) set_collection(base);
    record("action", "save_initial_again");
    save_collection();
    if (base) free_mem(base);
    record("script", "done");
    if (getenv("YX_P4_AUTO_EXIT")) queue_task(OBS_TASK_UI, close_scratch_host, NULL, false);
}

static const char *event_name(enum obs_frontend_event event)
{
    switch (event) {
    case OBS_FRONTEND_EVENT_SCENE_COLLECTION_CHANGING: return "COLLECTION_CHANGING";
    case OBS_FRONTEND_EVENT_SCENE_COLLECTION_CLEANUP: return "COLLECTION_CLEANUP";
    case OBS_FRONTEND_EVENT_SCENE_COLLECTION_CHANGED: return "COLLECTION_CHANGED";
    case OBS_FRONTEND_EVENT_SCENE_COLLECTION_LIST_CHANGED: return "COLLECTION_LIST_CHANGED";
    case OBS_FRONTEND_EVENT_SCENE_COLLECTION_RENAMED: return "COLLECTION_RENAMED";
    case OBS_FRONTEND_EVENT_FINISHED_LOADING: return "FINISHED_LOADING";
    case OBS_FRONTEND_EVENT_EXIT: return "EXIT";
    default: return NULL;
    }
}

static void event_received(enum obs_frontend_event event, void *unused)
{
    (void)unused;
    const char *name = event_name(event);
    if (name) record("event", name);
    if (event == OBS_FRONTEND_EVENT_SCENE_COLLECTION_CLEANUP) context_id[0] = '\0';
    if (event == OBS_FRONTEND_EVENT_FINISHED_LOADING && getenv("YX_P4_RECOVERY_SCENARIO")) {
        queue_task(OBS_TASK_UI, gate_recovery_begin, NULL, false);
        return;
    }
    if (event == OBS_FRONTEND_EVENT_FINISHED_LOADING && getenv("YX_P4_GATE_SCENARIO")) {
        queue_task(OBS_TASK_UI, gate_probe_begin, NULL, false);
        return;
    }
    if (event == OBS_FRONTEND_EVENT_FINISHED_LOADING && getenv("YX_P4_SHOW_UI")) {
        ShowWindow((HWND)main_window_handle(), SW_SHOWNORMAL);
        record("action", "show_scratch_ui");
    }
    if (event == OBS_FRONTEND_EVENT_FINISHED_LOADING && !queued && getenv("YX_P4_AUTO_TASKS")) {
        queued = true;
        queue_task(OBS_TASK_UI, scripted_operations, NULL, false);
    } else if (event == OBS_FRONTEND_EVENT_FINISHED_LOADING && getenv("YX_P4_AUTO_EXIT")) {
        queue_task(OBS_TASK_UI, close_scratch_host, NULL, false);
    }
}

#define RESOLVE(module, target, symbol) do { \
    *(FARPROC *)&target = GetProcAddress(module, symbol); \
    if (!target) return false; \
} while (0)

bool obs_module_load(void)
{
    const char *guard = getenv("YX_P4_ISOLATED");
    const char *path = getenv("YX_P4_EVENT_LOG");
    if (!guard || strcmp(guard, "1") || !path) return false;
    HMODULE core = GetModuleHandleW(L"obs.dll");
    HMODULE frontend = GetModuleHandleW(L"obs-frontend-api.dll");
    if (!core || !frontend) return false;
    RESOLVE(frontend, add_event, "obs_frontend_add_event_callback");
    RESOLVE(frontend, remove_event, "obs_frontend_remove_event_callback");
    RESOLVE(frontend, add_save, "obs_frontend_add_save_callback");
    RESOLVE(frontend, remove_save, "obs_frontend_remove_save_callback");
    RESOLVE(frontend, add_preload, "obs_frontend_add_preload_callback");
    RESOLVE(frontend, remove_preload, "obs_frontend_remove_preload_callback");
    RESOLVE(frontend, collection_name, "obs_frontend_get_current_scene_collection");
    RESOLVE(frontend, add_collection, "obs_frontend_add_scene_collection");
    RESOLVE(frontend, set_collection, "obs_frontend_set_current_scene_collection");
    RESOLVE(frontend, save_collection, "obs_frontend_save");
    RESOLVE(frontend, main_window_handle, "obs_frontend_get_main_window_handle");
    RESOLVE(core, free_mem, "bfree");
    RESOLVE(core, queue_task, "obs_queue_task");
    RESOLVE(core, data_create, "obs_data_create");
    RESOLVE(core, data_get_obj, "obs_data_get_obj");
    RESOLVE(core, data_set_obj, "obs_data_set_obj");
    RESOLVE(core, data_get_string, "obs_data_get_string");
    RESOLVE(core, data_set_string, "obs_data_set_string");
    RESOLVE(core, data_release, "obs_data_release");
    RESOLVE(core, runtime_version, "obs_get_version_string");
    if ((getenv("YX_P4_GATE_SCENARIO") || getenv("YX_P4_RECOVERY_SCENARIO")) &&
        !gate_probe_init(core, frontend)) return false;
    if (getenv("YX_P4_FULL_IDENTITY") && !identity_probe_init(core)) return false;
    trace = _fsopen(path, "a", _SH_DENYNO);
    if (!trace) return false;
    record("module_load", runtime_version());
    add_preload(preload, NULL);
    add_save(saved, NULL);
    add_event(event_received, NULL);
    return true;
}

void obs_module_unload(void)
{
    if (!trace) return;
    remove_event(event_received, NULL);
    remove_save(saved, NULL);
    remove_preload(preload, NULL);
    record("module_unload", "done");
    fclose(trace);
    trace = NULL;
}

#include "prototype_context_gate.inc"
