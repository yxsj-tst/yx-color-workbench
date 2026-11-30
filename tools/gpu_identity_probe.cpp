// Standalone libobs graphics experiment. Never opens OBS profiles or scenes.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <obs.h>
#include <graphics/vec4.h>
#include <util/bmem.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>

#define GRAPHICS_FUNCTIONS(X) \
 X(gs_create) X(gs_destroy) X(gs_enter_context) X(gs_leave_context) \
 X(gs_get_device_name) X(gs_enum_adapters) X(gs_texture_create) X(gs_texture_destroy) \
 X(gs_effect_create_from_file) X(gs_effect_destroy) X(gs_effect_get_param_by_name) \
 X(gs_effect_set_texture) X(gs_effect_set_texture_srgb) X(gs_effect_loop) X(gs_matrix_identity) X(gs_ortho) \
 X(gs_texrender_create) X(gs_texrender_destroy) X(gs_texrender_begin) X(gs_texrender_end) X(gs_texrender_get_texture) \
 X(gs_enable_framebuffer_srgb) X(gs_framebuffer_srgb_enabled) X(gs_enable_blending) X(gs_enable_depth_test) \
 X(gs_set_cull_mode) X(gs_set_viewport) X(gs_clear) X(gs_draw_sprite) X(gs_begin_scene) X(gs_end_scene) \
 X(gs_stagesurface_create) X(gs_stagesurface_destroy) X(gs_stage_texture) X(gs_stagesurface_map) X(gs_stagesurface_unmap) \
 X(obs_get_version_string) X(bfree)

struct Api {
#define MEMBER(name) decltype(&::name) name = nullptr;
    GRAPHICS_FUNCTIONS(MEMBER)
#undef MEMBER
    explicit Api(HMODULE module) {
#define RESOLVE(name) name = reinterpret_cast<decltype(name)>(GetProcAddress(module, #name)); if (!name) throw std::runtime_error(#name);
        GRAPHICS_FUNCTIONS(RESOLVE)
#undef RESOLVE
    }
};

static void need(bool ok, const char *message) { if (!ok) throw std::runtime_error(message); }
static std::string utf8(const wchar_t *value) {
    int count = WideCharToMultiByte(CP_UTF8, 0, value, -1, nullptr, 0, nullptr, nullptr);
    std::vector<char> text(count);
    WideCharToMultiByte(CP_UTF8, 0, value, -1, text.data(), count, nullptr, nullptr);
    return text.data();
}
static void quoted(const char *text) {
    putchar('"');
    for (const unsigned char *p = reinterpret_cast<const unsigned char *>(text); *p; ++p) {
        if (*p == '"' || *p == '\\') putchar('\\');
        if (*p < 32) printf("\\u%04x", *p); else putchar(*p);
    }
    putchar('"');
}
static std::vector<uint8_t> load(const wchar_t *path, size_t size) {
    FILE *file = _wfopen(path, L"rb"); need(file != nullptr, "input_open");
    std::vector<uint8_t> bytes(size);
    bool ok = fread(bytes.data(), 1, size, file) == size && fgetc(file) == EOF;
    fclose(file); need(ok, "input_size"); return bytes;
}
static bool adapter_name(void *param, const char *name, uint32_t index) {
    if (!index) *static_cast<std::string *>(param) = name;
    return true;
}

#ifndef GPU_IDENTITY_HELPERS_ONLY
int wmain(int argc, wchar_t **argv) {
    // bin shader inputA inputB outputPrefix width height format sampleSRGB framebufferSRGB passes cycles
    if (argc != 13) { fprintf(stderr, "arguments_required\n"); return 2; }
    graphics_t *graphics = nullptr;
    Api *api = nullptr;
    bool entered = false;
    try {
        unsigned width = static_cast<unsigned>(_wtoi(argv[6])), height = static_cast<unsigned>(_wtoi(argv[7]));
        unsigned passes = static_cast<unsigned>(_wtoi(argv[11])), cycles = static_cast<unsigned>(_wtoi(argv[12]));
        bool sample_srgb = _wtoi(argv[9]) != 0, output_srgb = _wtoi(argv[10]) != 0;
        need(width > 0 && width <= 3840 && height > 0 && height <= 2160 && passes > 0 && passes <= 2 &&
             (cycles == 1 || cycles == 3), "invalid_lab_dimensions");
        enum gs_color_format format = !wcscmp(argv[8], L"rgba8") ? GS_RGBA :
            !wcscmp(argv[8], L"bgra8") ? GS_BGRA : GS_RGBA16F;
        need(!wcscmp(argv[8], L"rgba8") || !wcscmp(argv[8], L"bgra8") || !wcscmp(argv[8], L"rgba16f"), "invalid_format");
        need(format != GS_RGBA16F || (!sample_srgb && !output_srgb), "unsupported_float_srgb_profile");
        unsigned bpp = format == GS_RGBA16F ? 8 : 4;
        SetDllDirectoryW(argv[1]);
        std::wstring core_path = std::wstring(argv[1])+L"/obs.dll";
        HMODULE module = LoadLibraryW(core_path.c_str()); need(module != nullptr, "load_obs");
        api = new Api(module);
        std::string backend = utf8((std::wstring(argv[1])+L"/libobs-d3d11.dll").c_str());
        need(api->gs_create(&graphics, backend.c_str(), 0) == 0, "create_d3d11_context");
        api->gs_enter_context(graphics); entered = true;
        std::string adapter;
        api->gs_enum_adapters(adapter_name, &adapter);
        char *errors = nullptr;
        gs_effect_t *effect = api->gs_effect_create_from_file(utf8(argv[2]).c_str(), &errors);
        if (errors) { fprintf(stderr, "effect_diagnostic: %s\n", errors); api->bfree(errors); }
        need(effect != nullptr, "compile_original_identity_shader");
        auto *pixels = api->gs_effect_get_param_by_name(effect, "source_pixels");
        auto *transform = api->gs_effect_get_param_by_name(effect, "ViewProj");
        need(pixels && transform, "required_shader_parameters");
        auto input_a = load(argv[3], size_t(width)*height*bpp);
        auto input_b = cycles == 3 ? load(argv[4], input_a.size()) : input_a;
        const uint8_t *a_data[] = {input_a.data()}, *b_data[] = {input_b.data()};
        gs_texture_t *textures[] = {
            api->gs_texture_create(width, height, format, 1, a_data, 0),
            api->gs_texture_create(width, height, format, 1, b_data, 0)};
        need(textures[0] && textures[1], "upload_textures");
        printf("{\"runtime\":"); quoted(api->obs_get_version_string());
        printf(",\"device\":"); quoted(api->gs_get_device_name());
        printf(",\"adapter_zero\":"); quoted(adapter.c_str());
        printf(",\"width\":%u,\"height\":%u,\"passes\":%u,\"cycles\":%u,\"sample_srgb\":%s,\"framebuffer_srgb\":%s,\"readbacks\":[",
               width, height, passes, cycles, sample_srgb?"true":"false", output_srgb?"true":"false");
        for (unsigned cycle = 0; cycle < cycles; ++cycle) {
            gs_texture_t *source = textures[cycle % 2];
            std::vector<gs_texrender_t *> renders;
            for (unsigned pass = 0; pass < passes; ++pass) {
                auto *target = api->gs_texrender_create(format, GS_ZS_NONE); need(target != nullptr, "create_target");
                renders.push_back(target);
                api->gs_begin_scene();
                need(api->gs_texrender_begin(target, width, height), "begin_target");
                api->gs_enable_framebuffer_srgb(output_srgb);
                need(api->gs_framebuffer_srgb_enabled() == output_srgb, "framebuffer_state_mismatch");
                api->gs_enable_blending(false); api->gs_enable_depth_test(false); api->gs_set_cull_mode(GS_NEITHER);
                api->gs_set_viewport(0, 0, width, height);
                api->gs_matrix_identity();
                api->gs_ortho(0.0f, float(width), 0.0f, float(height), -1.0f, 1.0f);
                struct vec4 transparent = {};
                api->gs_clear(GS_CLEAR_COLOR, &transparent, 1.0f, 0);
                // Upload every draw, even when unchanged. No dirty-value shortcut.
                if (sample_srgb) api->gs_effect_set_texture_srgb(pixels, source);
                else api->gs_effect_set_texture(pixels, source);
                unsigned draws = 0;
                while (api->gs_effect_loop(effect, "IdentityPixels")) {
                    api->gs_draw_sprite(source, 0, width, height); ++draws;
                }
                need(draws == 1, "unexpected_shader_pass_count");
                api->gs_texrender_end(target); api->gs_end_scene();
                source = api->gs_texrender_get_texture(target);
            }
            auto *staging = api->gs_stagesurface_create(width, height, format); need(staging != nullptr, "create_staging");
            api->gs_stage_texture(staging, source);
            uint8_t *mapped = nullptr; uint32_t pitch = 0;
            need(api->gs_stagesurface_map(staging, &mapped, &pitch), "map_gpu_readback");
            need(pitch >= width*bpp, "invalid_gpu_row_pitch");
            std::wstring output = std::wstring(argv[5])+L"-"+std::to_wstring(cycle)+L".bin";
            FILE *file = _wfopen(output.c_str(), L"wb"); need(file != nullptr, "output_open");
            bool ok = true;
            for (unsigned row = 0; row < height; ++row)
                ok = fwrite(mapped+size_t(row)*pitch, 1, size_t(width)*bpp, file) == size_t(width)*bpp && ok;
            if (fclose(file)) ok = false;
            api->gs_stagesurface_unmap(staging); need(ok, "output_write");
            api->gs_stagesurface_destroy(staging);
            for (auto *target : renders) api->gs_texrender_destroy(target);
            printf("%s{\"cycle\":%u,\"mapped_pitch\":%u,\"packed_bytes\":%llu}", cycle?",":"", cycle, pitch,
                   static_cast<unsigned long long>(input_a.size()));
        }
        printf("]}\n");
        for (auto *texture : textures) api->gs_texture_destroy(texture);
        api->gs_effect_destroy(effect);
        api->gs_leave_context(); entered = false;
        api->gs_destroy(graphics); graphics = nullptr;
        delete api;
        return 0;
    } catch (const std::exception &error) {
        fprintf(stderr, "gpu_probe_failed: %s\n", error.what());
        if (api && entered) api->gs_leave_context();
        if (api && graphics) api->gs_destroy(graphics);
        delete api;
        return 1;
    }
}
#endif
