// S4P OBS module: publish DXGI shared texture + CWBP header to named mapping.
// Isolated prototype only: requires YX_S4P_ISOLATED=1. Does not write OBS settings.
// Resolves OBS symbols via GetProcAddress (no obs.lib), matching F04/F05 probes.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11_1.h>
#include <dxgi1_2.h>
#include <atomic>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include <obs-module.h>
#include <obs-frontend-api.h>
#include <graphics/graphics.h>
#include <graphics/vec4.h>

OBS_DECLARE_MODULE()
MODULE_EXPORT const char *obs_module_name(void) { return "S4P shared texture producer"; }
MODULE_EXPORT const char *obs_module_description(void) {
    return "YX Color Workbench S4P CWBP+DXGI publisher (isolated)";
}

#define CORE_API(X)                                                                        \
    X(obs_enter_graphics) X(obs_leave_graphics) X(obs_queue_task)                          \
    X(obs_source_get_width) X(obs_source_get_height) X(obs_source_video_render)            \
    X(obs_source_release) X(gs_get_device_obj) X(gs_get_device_type)                         \
    X(gs_texrender_create) X(gs_texrender_destroy) X(gs_texrender_begin_with_color_space)  \
    X(gs_texrender_end) X(gs_texrender_get_texture) X(gs_texture_get_obj)                   \
    X(gs_matrix_push) X(gs_matrix_pop) X(gs_matrix_identity) X(gs_ortho)                    \
    X(gs_set_viewport) X(gs_enable_depth_test) X(gs_set_cull_mode)                         \
    X(gs_blend_state_push) X(gs_blend_state_pop) X(gs_enable_blending) X(gs_clear)
#define FRONT_API(X) X(obs_frontend_get_current_scene)

struct Api {
#define FIELD(n) decltype(&::n) n = nullptr;
    CORE_API(FIELD)
    FRONT_API(FIELD)
#undef FIELD
};
static Api A;

static const char *kMapping = "Local\\YXColorWorkbenchPreview-v1";
static constexpr DWORD kHeaderSize = 128;
static constexpr uint32_t kMagic = 0x43574250u;
static constexpr uint32_t kFormatBgra8 = 2;

static FILE *feed = nullptr;
static std::string out_dir;
static std::atomic<bool> running{true};
static std::thread worker;
static HANDLE map_handle = nullptr;
static void *map_view = nullptr;
static ID3D11Texture2D *shared_tex = nullptr;
static HANDLE shared_handle = nullptr;
static bool shared_nt = false;
static uint32_t shared_w = 0, shared_h = 0;
static uint64_t session_token = 0;
static unsigned frame_seq = 0;

static void feed_line(const char *line) {
    if (!feed) return;
    fprintf(feed, "%s\n", line);
    fflush(feed);
}

static void write_u32(uint8_t *p, uint32_t v) { memcpy(p, &v, 4); }
static void write_u64(uint8_t *p, uint64_t v) { memcpy(p, &v, 8); }

static uint64_t make_token() {
    LARGE_INTEGER qpc = {};
    QueryPerformanceCounter(&qpc);
    uint64_t t = ((uint64_t)GetCurrentProcessId() << 32) ^ (uint64_t)GetTickCount64() ^
                 (uint64_t)qpc.QuadPart ^ 0x9e3779b97f4a7c15ULL;
    return t ? t : 1;
}

static bool ensure_mapping() {
    if (map_view) return true;
    map_handle = CreateFileMappingA(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0,
                                    kHeaderSize, kMapping);
    if (!map_handle) return false;
    map_view = MapViewOfFile(map_handle, FILE_MAP_ALL_ACCESS, 0, 0, kHeaderSize);
    return map_view != nullptr;
}

static void release_shared() {
    if (shared_nt && shared_handle) {
        CloseHandle(shared_handle);
    }
    shared_handle = nullptr;
    shared_nt = false;
    if (shared_tex) {
        shared_tex->Release();
        shared_tex = nullptr;
    }
    shared_w = shared_h = 0;
}

static bool publish_header(unsigned width, unsigned height) {
    if (!ensure_mapping() || !shared_handle) return false;
    uint8_t header[kHeaderSize] = {};
    write_u32(header + 0, kMagic);
    write_u32(header + 4, 1);
    write_u32(header + 8, kHeaderSize);
    // docs/113: flags only bit0; short_edge 0 = no downsample intent.
    write_u32(header + 12, 1);
    write_u32(header + 16, GetCurrentProcessId());
    write_u32(header + 20, 0);
    write_u32(header + 24, width);
    write_u32(header + 28, height);
    write_u32(header + 32, kFormatBgra8);
    write_u32(header + 36, ++frame_seq);
    if (!session_token) session_token = make_token();
    write_u64(header + 40, session_token);
    write_u64(header + 48, GetTickCount64());
    write_u32(header + 88, 0);
    write_u64(header + 96, (uint64_t)(uintptr_t)shared_handle);
    write_u64(header + 104, shared_nt ? (2ull | (1ull << 8)) : 2ull);
    memcpy(map_view, header, kHeaderSize);
    FlushViewOfFile(map_view, kHeaderSize);
    return true;
}

struct CaptureJob {
    unsigned width = 0, height = 0;
    bool ok = false;
};

static bool capture_and_publish() {
    if (A.gs_get_device_type() != GS_DEVICE_DIRECT3D_11) {
        feed_line("error=not_d3d11");
        return false;
    }
    obs_source_t *scene = A.obs_frontend_get_current_scene();
    if (!scene) return false;
    unsigned w = A.obs_source_get_width(scene);
    unsigned h = A.obs_source_get_height(scene);
    if (!w || !h || w > 3840 || h > 2160) {
        A.obs_source_release(scene);
        return false;
    }
    bool ok = false;
    gs_texrender_t *target = A.gs_texrender_create(GS_BGRA, GS_ZS_NONE);
    if (target && A.gs_texrender_begin_with_color_space(target, w, h, GS_CS_SRGB)) {
        A.gs_matrix_push();
        A.gs_matrix_identity();
        A.gs_ortho(0.0f, (float)w, 0.0f, (float)h, -100.0f, 100.0f);
        A.gs_set_viewport(0, 0, w, h);
        A.gs_enable_depth_test(false);
        A.gs_set_cull_mode(GS_NEITHER);
        A.gs_blend_state_push();
        A.gs_enable_blending(false);
        vec4 clear = {0.0f, 0.0f, 0.0f, 1.0f};
        A.gs_clear(GS_CLEAR_COLOR, &clear, 1, 0);
        A.obs_source_video_render(scene);
        A.gs_blend_state_pop();
        A.gs_matrix_pop();
        A.gs_texrender_end(target);

        gs_texture_t *gstex = A.gs_texrender_get_texture(target);
        ID3D11Device *device = (ID3D11Device *)A.gs_get_device_obj();
        ID3D11Texture2D *src_tex = gstex ? (ID3D11Texture2D *)A.gs_texture_get_obj(gstex) : nullptr;
        if (device && src_tex) {
            if (!shared_tex || shared_w != w || shared_h != h || !shared_handle) {
                release_shared();
                D3D11_TEXTURE2D_DESC desc = {};
                src_tex->GetDesc(&desc);
                desc.Width = w;
                desc.Height = h;
                desc.BindFlags = D3D11_BIND_SHADER_RESOURCE | D3D11_BIND_RENDER_TARGET;
                desc.Usage = D3D11_USAGE_DEFAULT;
                desc.CPUAccessFlags = 0;
                desc.MipLevels = 1;
                desc.ArraySize = 1;
                desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED | D3D11_RESOURCE_MISC_SHARED_NTHANDLE;
                shared_nt = true;
                if (FAILED(device->CreateTexture2D(&desc, nullptr, &shared_tex))) {
                    desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED;
                    shared_nt = false;
                    device->CreateTexture2D(&desc, nullptr, &shared_tex);
                }
                if (shared_tex) {
                    if (shared_nt) {
                        IDXGIResource1 *dxgi1 = nullptr;
                        if (SUCCEEDED(shared_tex->QueryInterface(__uuidof(IDXGIResource1),
                                                                 (void **)&dxgi1))) {
                            dxgi1->CreateSharedHandle(
                                nullptr, DXGI_SHARED_RESOURCE_READ | DXGI_SHARED_RESOURCE_WRITE,
                                nullptr, &shared_handle);
                            dxgi1->Release();
                        }
                    } else {
                        IDXGIResource *dxgi = nullptr;
                        if (SUCCEEDED(
                                shared_tex->QueryInterface(__uuidof(IDXGIResource), (void **)&dxgi))) {
                            dxgi->GetSharedHandle(&shared_handle);
                            dxgi->Release();
                        }
                    }
                    if (shared_handle) {
                        shared_w = w;
                        shared_h = h;
                    } else {
                        release_shared();
                    }
                }
            }
            if (shared_tex && shared_handle) {
                ID3D11DeviceContext *ctx = nullptr;
                device->GetImmediateContext(&ctx);
                if (ctx) {
                    ctx->CopyResource(shared_tex, src_tex);
                    ctx->Flush();
                    ok = publish_header(w, h);
                    ctx->Release();
                }
            }
        }
    }
    if (target) A.gs_texrender_destroy(target);
    A.obs_source_release(scene);
    return ok;
}

static void capture_job(void *opaque) {
    auto *job = static_cast<CaptureJob *>(opaque);
    A.obs_enter_graphics();
    job->ok = capture_and_publish();
    A.obs_leave_graphics();
}

static void worker_main() {
    feed_line("module_ready");
    while (running.load()) {
        CaptureJob job;
        A.obs_queue_task(OBS_TASK_GRAPHICS, capture_job, &job, true);
        if (job.ok) {
            char line[160];
            snprintf(line, sizeof(line), "frame seq=%u handle=%llu w=%u h=%u", frame_seq,
                     (unsigned long long)(uintptr_t)shared_handle, shared_w, shared_h);
            feed_line(line);
        }
        Sleep(200);
    }
}

bool obs_module_load(void) {
    const char *iso = getenv("YX_S4P_ISOLATED");
    if (!iso || strcmp(iso, "1") != 0) return true;  // inert when not isolated

    HMODULE core = GetModuleHandleW(L"obs.dll");
    HMODULE frontend = GetModuleHandleW(L"obs-frontend-api.dll");
    if (!core || !frontend) return false;
#define RESOLVE(module, n)                                                                 \
    A.n = reinterpret_cast<decltype(A.n)>(GetProcAddress(module, #n));                     \
    if (!A.n) return false;
#define RC(n) RESOLVE(core, n)
    CORE_API(RC)
#undef RC
#define RF(n) RESOLVE(frontend, n)
    FRONT_API(RF)
#undef RF
#undef RESOLVE

    const char *feed_path = getenv("YX_S4P_FEED");
    const char *out = getenv("YX_S4P_OUT");
    if (!feed_path || !out) return false;
    out_dir = out;
    for (char &ch : out_dir)
        if (ch == '\\') ch = '/';
    feed = fopen(feed_path, "w");
    if (!feed) return false;
    worker = std::thread(worker_main);
    return true;
}

void obs_module_unload(void) {
    running = false;
    if (worker.joinable()) worker.join();
    if (map_view) {
        UnmapViewOfFile(map_view);
        map_view = nullptr;
    }
    if (map_handle) {
        CloseHandle(map_handle);
        map_handle = nullptr;
    }
    release_shared();
    if (feed) {
        fclose(feed);
        feed = nullptr;
    }
}
