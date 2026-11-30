/* Real SDK filter objects, no color algorithm. Installation anchor stays outside
 * scene collections; paths and display names do not authorize a command.
 */
static void (*identity_register)(struct obs_source_info *, size_t);
static void (*identity_enum)(obs_source_t *, obs_source_enum_proc_t, void *);
static const char *(*identity_type)(const obs_source_t *);
static obs_source_t *(*identity_ref)(obs_source_t *);
static void (*identity_skip)(obs_source_t *);
static void (*identity_rename)(obs_source_t *, const char *);
static obs_source_t *(*identity_create)(const char *, const char *, obs_data_t *);
static void (*identity_add)(obs_source_t *, obs_source_t *);
static void (*identity_remove)(obs_source_t *, obs_source_t *);
static const char *identity_filter_name(void *unused) { (void)unused; return "P4 identity passthrough filter"; }
static void *identity_filter_create(obs_data_t *settings, obs_source_t *source)
{
    if (!data_get_string(settings, "p4_filter_instance_id")[0]) {
        UUID id; RPC_CSTR text = NULL;
        if (UuidCreate(&id) == RPC_S_OK && UuidToStringA(&id, &text) == RPC_S_OK) {
            data_set_string(settings, "p4_filter_instance_id", (const char *)text);
            RpcStringFreeA(&text);
        }
    }
    return source;
}
static void identity_filter_destroy(void *unused) { (void)unused; }
static void identity_filter_render(void *source, gs_effect_t *effect) { (void)effect; identity_skip(source); }

static bool identity_probe_init(HMODULE core)
{
    RESOLVE(core, identity_register, "obs_register_source_s");
    RESOLVE(core, identity_enum, "obs_source_enum_filters");
    RESOLVE(core, identity_type, "obs_source_get_id");
    RESOLVE(core, identity_ref, "obs_source_get_ref");
    RESOLVE(core, identity_skip, "obs_source_skip_video_filter");
    RESOLVE(core, identity_rename, "obs_source_set_name");
    RESOLVE(core, identity_create, "obs_source_create_private");
    RESOLVE(core, identity_add, "obs_source_filter_add");
    RESOLVE(core, identity_remove, "obs_source_filter_remove");
    static struct obs_source_info info = {0};
    info.id = "p4-identity-filter";
    info.type = OBS_SOURCE_TYPE_FILTER;
    info.output_flags = OBS_SOURCE_VIDEO;
    info.get_name = identity_filter_name;
    info.create = identity_filter_create;
    info.destroy = identity_filter_destroy;
    info.video_render = identity_filter_render;
    identity_register(&info, sizeof(info));
    return true;
}

typedef struct identity_scan { unsigned count; obs_source_t *filter; } identity_scan;
static bool identity_visit(obs_source_t *parent, obs_source_t *filter, void *opaque)
{
    (void)parent;
    identity_scan *scan = opaque;
    if (!strcmp(identity_type(filter), "p4-identity-filter")) {
        ++scan->count;
        if (!scan->filter) scan->filter = identity_ref(filter);
    }
    return true;
}

static obs_source_t *identity_target(void)
{
    obs_source_t *parent = gate_scene();
    if (!getenv("YX_P4_FULL_IDENTITY") || !parent) return parent;
    identity_scan scan = {0};
    identity_enum(parent, identity_visit, &scan);
    gate_release_source(parent);
    if (scan.count != 1 && scan.filter) { gate_release_source(scan.filter); return NULL; }
    return scan.filter;
}

static bool identity_uuid(const char *value)
{
    UUID parsed;
    return value && value[0] && UuidFromStringA((RPC_CSTR)value, &parsed) == RPC_S_OK;
}

static bool identity_request_valid(void)
{
    if (!getenv("YX_P4_FULL_IDENTITY")) return true;
    obs_data_t *anchor = gate_read_json(getenv("YX_P4_INSTALLATION_ANCHOR"));
    obs_data_t *request = gate_read_json(getenv("YX_P4_IDENTITY_REQUEST"));
    obs_source_t *parent = gate_scene();
    obs_source_t *filter = identity_target();
    obs_data_t *settings = filter ? gate_settings(filter) : NULL;
    bool valid = anchor && request && parent && settings &&
        identity_uuid(data_get_string(anchor, "installation_id")) &&
        !strcmp(data_get_string(anchor, "installation_id"), data_get_string(request, "installation_id")) &&
        !strcmp(data_get_string(request, "obs_context_id"), context_id) &&
        !strcmp(data_get_string(request, "obs_source_uuid"), gate_bound_source) &&
        !strcmp(gate_source_uuid(parent), gate_bound_source) &&
        identity_uuid(data_get_string(settings, "p4_filter_instance_id")) &&
        !strcmp(data_get_string(settings, "p4_filter_instance_id"), data_get_string(request, "filter_instance_id"));
    if (settings) data_release(settings);
    if (filter) gate_release_source(filter);
    if (parent) gate_release_source(parent);
    if (request) data_release(request);
    if (anchor) data_release(anchor);
    return valid;
}

static void identity_stamp(obs_data_t *entry)
{
    if (!getenv("YX_P4_FULL_IDENTITY")) return;
    obs_data_t *request = gate_read_json(getenv("YX_P4_IDENTITY_REQUEST"));
    if (!request) return;
    data_set_string(entry, "installation_id", data_get_string(request, "installation_id"));
    data_set_string(entry, "filter_instance_id", data_get_string(request, "filter_instance_id"));
    data_release(request);
}

static bool identity_envelope_valid(obs_data_t *entry)
{
    if (!getenv("YX_P4_FULL_IDENTITY")) return true;
    if (!entry || !identity_request_valid()) return false;
    obs_data_t *request = gate_read_json(getenv("YX_P4_IDENTITY_REQUEST"));
    bool valid = request && !strcmp(data_get_string(entry, "installation_id"), data_get_string(request, "installation_id")) &&
        !strcmp(data_get_string(entry, "filter_instance_id"), data_get_string(request, "filter_instance_id")) &&
        !strcmp(data_get_string(entry, "context"), context_id) &&
        !strcmp(data_get_string(entry, "source_uuid"), gate_bound_source);
    if (request) data_release(request);
    return valid;
}

static bool identity_request_text(char *text, size_t size, const char *ctx, const char *source,
                                  const char *input, long long base, long long a, long long b)
{
    if (!getenv("YX_P4_FULL_IDENTITY")) {
        snprintf(text, size, "context=%s;source=%s;input=%s;base=%lld;a=%lld;b=%lld", ctx, source, input, base, a, b);
        return true;
    }
    if (!identity_request_valid()) return false;
    obs_data_t *request = gate_read_json(getenv("YX_P4_IDENTITY_REQUEST"));
    if (!request) return false;
    int written = snprintf(text, size, "installation=%s;context=%s;source=%s;filter=%s;input=%s;base=%lld;a=%lld;b=%lld",
        data_get_string(request, "installation_id"), ctx, source, data_get_string(request, "filter_instance_id"), input, base, a, b);
    data_release(request);
    return written >= 0 && (size_t)written < size;
}
