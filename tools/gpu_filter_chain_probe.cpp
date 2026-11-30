#include <atomic>
// Embedded-libobs native source/filter chain. Private generated sources only.
#define GPU_IDENTITY_HELPERS_ONLY
#include "gpu_identity_probe.cpp"

#define SOURCE_FUNCTIONS(X) \
 X(obs_startup) X(obs_shutdown) X(obs_add_data_path) X(obs_reset_video) X(obs_reset_audio) X(obs_enter_graphics) X(obs_leave_graphics) \
 X(obs_register_source_s) X(obs_source_create_private) X(obs_source_release) X(obs_wait_for_destroy_queue) \
 X(obs_source_filter_add) X(obs_source_filter_remove) X(obs_source_set_enabled) X(obs_source_video_render) \
 X(obs_source_process_filter_begin_with_color_space) X(obs_source_process_filter_tech_end) \
 X(gs_texrender_begin_with_color_space) X(gs_set_linear_srgb) X(gs_get_linear_srgb) \
 X(gs_blend_state_push) X(gs_blend_state_pop) X(gs_blend_function_separate) X(gs_matrix_push) X(gs_matrix_pop) \
 X(gs_effect_update_params) X(gs_get_color_space)

struct SourceApi : Api {
#define MEMBER(name) decltype(&::name) name = nullptr;
    SOURCE_FUNCTIONS(MEMBER)
#undef MEMBER
    explicit SourceApi(HMODULE module) : Api(module) {
#define RESOLVE(name) name = reinterpret_cast<decltype(name)>(GetProcAddress(module, #name)); need(name != nullptr, #name);
        SOURCE_FUNCTIONS(RESOLVE)
#undef RESOLVE
    }
};

struct ChainState {
    unsigned width, height, filters, cycles;
    bool custom, source_srgb, filter_srgb, direct, composite;
    enum gs_color_format format;
    enum gs_color_space space;
    gs_effect_t *input_effect = nullptr, *filter_effect = nullptr;
    gs_texture_t *current = nullptr;
    unsigned input_draws = 0, filter_calls = 0, filter_ends = 0, direct_draws = 0, begin_failures = 0;
};
static SourceApi *S;
static ChainState C;
static std::atomic<unsigned> live_objects{0};
struct SourceData { obs_source_t *source; };
static const char *source_name(void *) { return "P4 synthetic GPU source"; }
static const char *filter_name(void *) { return "P4 identity shader filter"; }
static void *create_source(obs_data_t *, obs_source_t *source) { auto *data = new SourceData{source}; ++live_objects; return data; }
static void destroy_source(void *data) { delete static_cast<SourceData *>(data); --live_objects; }
static uint32_t source_width(void *) { return C.width; }
static uint32_t source_height(void *) { return C.height; }
static enum gs_color_space source_space(void *, size_t, const enum gs_color_space *) { return C.space; }

static void output_blending(void) {
    S->gs_enable_blending(C.composite);
    if (C.composite)
        S->gs_blend_function_separate(GS_BLEND_ONE, GS_BLEND_INVSRCALPHA, GS_BLEND_ONE, GS_BLEND_INVSRCALPHA);
}

static void render_input(void *, gs_effect_t *passed) {
    ++C.input_draws;
    if (passed == C.filter_effect) ++C.direct_draws;
    bool linear = S->gs_get_linear_srgb();
    bool previous = S->gs_framebuffer_srgb_enabled();
    S->gs_enable_framebuffer_srgb(linear);
    S->gs_blend_state_push(); output_blending();
    gs_effect_t *effect = passed ? passed : C.input_effect;
    gs_eparam_t *image = S->gs_effect_get_param_by_name(effect, "image");
    if (linear) S->gs_effect_set_texture_srgb(image, C.current);
    else S->gs_effect_set_texture(image, C.current);
    if (passed) {
        S->gs_effect_update_params(effect);
        S->gs_draw_sprite(C.current, 0, C.width, C.height);
    } else {
        while (S->gs_effect_loop(effect, "IdentityPixels")) S->gs_draw_sprite(C.current, 0, C.width, C.height);
    }
    S->gs_blend_state_pop();
    S->gs_enable_framebuffer_srgb(previous);
}

static void render_filter(void *data, gs_effect_t *) {
    auto *filter = static_cast<SourceData *>(data)->source;
    ++C.filter_calls;
    if (!S->obs_source_process_filter_begin_with_color_space(filter, C.format, C.space,
            C.direct ? OBS_ALLOW_DIRECT_RENDERING : OBS_NO_DIRECT_RENDERING)) {
        ++C.begin_failures; return;
    }
    S->gs_blend_state_push(); output_blending();
    S->obs_source_process_filter_tech_end(filter, C.filter_effect, C.width, C.height, "IdentityPixels");
    S->gs_blend_state_pop();
    ++C.filter_ends;
}

static unsigned capture(obs_source_t *source, const std::wstring &path) {
    bool linear_before = S->gs_set_linear_srgb(C.source_srgb);
    bool framebuffer_before = S->gs_framebuffer_srgb_enabled();
    auto *target = S->gs_texrender_create(C.format, GS_ZS_NONE);
    need(target && S->gs_texrender_begin_with_color_space(target, C.width, C.height, C.space), "chain_capture_begin");
    S->gs_matrix_push(); S->gs_matrix_identity();
    S->gs_ortho(0, float(C.width), 0, float(C.height), -100, 100);
    S->gs_set_viewport(0, 0, C.width, C.height);
    S->gs_enable_framebuffer_srgb(C.source_srgb);
    S->gs_enable_depth_test(false); S->gs_set_cull_mode(GS_NEITHER);
    S->gs_blend_state_push(); output_blending();
    struct vec4 clear = {};
    if (C.composite) { clear.x = 32.0f/255; clear.y = 64.0f/255; clear.z = 96.0f/255; clear.w = 1; }
    S->gs_clear(GS_CLEAR_COLOR, &clear, 1, 0);
    S->obs_source_video_render(source);
    S->gs_blend_state_pop(); S->gs_matrix_pop();
    S->gs_texrender_end(target);
    auto *stage = S->gs_stagesurface_create(C.width, C.height, C.format);
    need(stage != nullptr, "chain_staging_create");
    S->gs_stage_texture(stage, S->gs_texrender_get_texture(target));
    uint8_t *bytes = nullptr; uint32_t pitch = 0;
    need(S->gs_stagesurface_map(stage, &bytes, &pitch), "chain_staging_map");
    unsigned bpp = C.format == GS_RGBA16F ? 8 : 4;
    need(pitch >= C.width*bpp, "chain_row_pitch");
    FILE *file = _wfopen(path.c_str(), L"wb"); need(file != nullptr, "chain_output_open");
    bool ok = true;
    for (unsigned y = 0; y < C.height; ++y)
        ok = fwrite(bytes+size_t(y)*pitch, 1, size_t(C.width)*bpp, file) == size_t(C.width)*bpp && ok;
    if (fclose(file)) ok = false;
    S->gs_stagesurface_unmap(stage); S->gs_stagesurface_destroy(stage); S->gs_texrender_destroy(target);
    S->gs_set_linear_srgb(linear_before); S->gs_enable_framebuffer_srgb(framebuffer_before);
    need(ok, "chain_output_write"); return pitch;
}

#ifndef GPU_CHAIN_HELPERS_ONLY
int wmain(int argc, wchar_t **argv) {
    // bin libobs-data shader inputA inputB prefix w h format custom srcSRGB filterSRGB direct filters composite cycles
    if (argc != 17) { fprintf(stderr, "chain_arguments_required\n"); return 2; }
    bool started = false, entered = false;
    SourceApi *api = nullptr;
    try {
        C.width = _wtoi(argv[7]); C.height = _wtoi(argv[8]);
        C.format = !wcscmp(argv[9], L"rgba8") ? GS_RGBA : !wcscmp(argv[9], L"bgra8") ? GS_BGRA : GS_RGBA16F;
        need(!wcscmp(argv[9], L"rgba8") || !wcscmp(argv[9], L"bgra8") || !wcscmp(argv[9], L"rgba16f"), "chain_format");
        C.space = C.format == GS_RGBA16F ? GS_CS_SRGB_16F : GS_CS_SRGB;
        C.custom = _wtoi(argv[10]) != 0; C.source_srgb = _wtoi(argv[11]) != 0; C.filter_srgb = _wtoi(argv[12]) != 0;
        C.direct = _wtoi(argv[13]) != 0; C.filters = _wtoi(argv[14]); C.composite = _wtoi(argv[15]) != 0; C.cycles = _wtoi(argv[16]);
        need(C.width && C.width <= 3840 && C.height && C.height <= 2160 && C.filters >= 1 && C.filters <= 2 &&
             (C.cycles == 1 || C.cycles == 3), "chain_lab_profile");
        SetDllDirectoryW(argv[1]);
        HMODULE module = LoadLibraryW((std::wstring(argv[1])+L"/obs.dll").c_str()); need(module != nullptr, "chain_load_obs");
        api = new SourceApi(module); S = api;
        need(S->obs_startup("en-US", nullptr, nullptr), "chain_startup"); started = true;
        struct obs_audio_info audio = {};
        audio.samples_per_sec = 48000; audio.speakers = SPEAKERS_STEREO;
        need(S->obs_reset_audio(&audio), "chain_core_audio_thread_init"); // No device/capture modules are loaded.
        std::string data = utf8(argv[2]), backend = utf8((std::wstring(argv[1])+L"/libobs-d3d11.dll").c_str());
        S->obs_add_data_path(data.c_str());
        struct obs_video_info video = {};
        video.graphics_module = backend.c_str(); video.fps_num = 30; video.fps_den = 1;
        video.base_width = video.output_width = 16; video.base_height = video.output_height = 16;
        video.output_format = VIDEO_FORMAT_RGBA; video.adapter = 0; video.colorspace = VIDEO_CS_709;
        video.range = VIDEO_RANGE_FULL; video.gpu_conversion = false;
        need(S->obs_reset_video(&video) == OBS_VIDEO_SUCCESS, "chain_video_init");
        struct obs_source_info source_info = {};
        source_info.id = "p4-gpu-test-input"; source_info.type = OBS_SOURCE_TYPE_INPUT;
        source_info.output_flags = OBS_SOURCE_VIDEO | (C.custom ? OBS_SOURCE_CUSTOM_DRAW : 0) | (C.source_srgb ? OBS_SOURCE_SRGB : 0);
        source_info.get_name = source_name; source_info.create = create_source; source_info.destroy = destroy_source;
        source_info.get_width = source_width; source_info.get_height = source_height; source_info.video_render = render_input;
        source_info.video_get_color_space = source_space;
        S->obs_register_source_s(&source_info, sizeof(source_info));
        struct obs_source_info filter_info = {};
        filter_info.id = "p4-gpu-identity-filter"; filter_info.type = OBS_SOURCE_TYPE_FILTER;
        filter_info.output_flags = OBS_SOURCE_VIDEO | (C.filter_srgb ? OBS_SOURCE_SRGB : 0);
        filter_info.get_name = filter_name; filter_info.create = create_source; filter_info.destroy = destroy_source;
        filter_info.video_render = render_filter; filter_info.video_get_color_space = source_space;
        S->obs_register_source_s(&filter_info, sizeof(filter_info));
        S->obs_enter_graphics(); entered = true;
        char *error = nullptr;
        C.input_effect = S->gs_effect_create_from_file(utf8(argv[3]).c_str(), &error);
        if (error) { fprintf(stderr, "%s\n", error); S->bfree(error); error = nullptr; }
        C.filter_effect = S->gs_effect_create_from_file(utf8(argv[3]).c_str(), &error);
        if (error) { fprintf(stderr, "%s\n", error); S->bfree(error); }
        need(C.input_effect && C.filter_effect, "chain_shader_compile");
        unsigned bpp = C.format == GS_RGBA16F ? 8 : 4;
        auto a = load(argv[4], size_t(C.width)*C.height*bpp), b = load(argv[5], a.size());
        const uint8_t *input_a[] = {a.data()}, *input_b[] = {b.data()};
        gs_texture_t *textures[] = {S->gs_texture_create(C.width, C.height, C.format, 1, input_a, 0),
                                   S->gs_texture_create(C.width, C.height, C.format, 1, input_b, 0)};
        need(textures[0] && textures[1], "chain_upload");
        S->obs_leave_graphics(); entered = false;
        std::string cycle_json;
        for (unsigned cycle = 0; cycle < C.cycles; ++cycle) {
            C.current = textures[cycle%2];
            auto *source = S->obs_source_create_private(source_info.id, "P4 generated pixel input", nullptr); need(source != nullptr, "chain_input_create");
            S->obs_enter_graphics(); entered = true;
            C.input_draws = C.filter_calls = C.filter_ends = C.direct_draws = C.begin_failures = 0;
            std::wstring prefix = std::wstring(argv[6])+L"-"+std::to_wstring(cycle);
            unsigned base_pitch = capture(source, prefix+L"-base.bin");
            std::vector<obs_source_t *> filters;
            for (unsigned index = 0; index < C.filters; ++index) {
                auto *filter = S->obs_source_create_private(filter_info.id, "P4 identity pixel filter", nullptr); need(filter != nullptr, "chain_filter_create");
                S->obs_source_filter_add(source, filter); filters.push_back(filter);
            }
            unsigned before_draws = C.input_draws;
            unsigned filter_pitch = capture(source, prefix+L"-filtered.bin");
            unsigned filtered_draws = C.input_draws-before_draws, filter_calls = C.filter_calls,
                     ends = C.filter_ends, direct = C.direct_draws, failures = C.begin_failures;
            need(filtered_draws && filter_calls == C.filters && ends == C.filters && !failures, "chain_render_callbacks");
            for (auto *filter : filters) S->obs_source_set_enabled(filter, false);
            unsigned disabled_pitch = capture(source, prefix+L"-disabled.bin");
            need(C.filter_calls == filter_calls, "disabled_filter_executed");
            S->obs_leave_graphics(); entered = false;
            for (auto *filter : filters) { S->obs_source_filter_remove(source, filter); S->obs_source_release(filter); }
            S->obs_source_release(source); S->obs_wait_for_destroy_queue(); need(live_objects.load() == 0, "chain_objects_not_destroyed");
            char record[512];
            snprintf(record, sizeof(record), "%s{\"cycle\":%u,\"filter_calls\":%u,\"filter_ends\":%u,\"source_draws_filtered\":%u,\"direct_effect_source_draws\":%u,\"pitches\":[%u,%u,%u]}",
                   cycle?",":"", cycle, filter_calls, ends, filtered_draws, direct, base_pitch, filter_pitch, disabled_pitch);
            cycle_json += record;
        }
        printf("{\"runtime\":"); quoted(S->obs_get_version_string()); printf(",\"source_flags\":%u,\"filter_flags\":%u,\"space\":%u,\"direct_requested\":%s,\"cycles\":[%s]}\n",
               source_info.output_flags, filter_info.output_flags, unsigned(C.space), C.direct?"true":"false", cycle_json.c_str());
        S->obs_enter_graphics(); entered = true;
        for (auto *texture : textures) S->gs_texture_destroy(texture);
        S->gs_effect_destroy(C.input_effect); S->gs_effect_destroy(C.filter_effect);
        S->obs_leave_graphics(); entered = false;
        S->obs_shutdown(); started = false;
        delete api; S = nullptr;
        return 0;
    } catch (const std::exception &error) {
        fprintf(stderr, "gpu_chain_failed: %s\n", error.what());
        if (S && entered) S->obs_leave_graphics();
        if (S && started) S->obs_shutdown();
        delete api; S = nullptr;
        return 1;
    }
}

#endif
