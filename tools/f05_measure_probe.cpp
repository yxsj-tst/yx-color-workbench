// F05 callback sampler: schema 2. Tick timestamps and render events are queued
// on the graphics thread; only the consumer writes per-frame evidence to disk.
// Isolated prototype: YX_F05_ISOLATED=1 only.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <psapi.h>
#include <timeapi.h>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#include "f05_sample_queue.hpp"
#include <obs-module.h>
#include <obs-frontend-api.h>
#include <graphics/graphics.h>
#include <graphics/vec4.h>
#include <util/profiler.h>

OBS_DECLARE_MODULE()
MODULE_EXPORT const char *obs_module_name(void) { return "F05 measurement probe v2"; }
MODULE_EXPORT const char *obs_module_description(void) { return "F05 approved-card measurement probe"; }

#define CORE_API(X)                                                                          \
    X(obs_enter_graphics) X(obs_leave_graphics) X(obs_queue_task) X(obs_get_video_frame_time) \
    X(obs_add_tick_callback) X(obs_remove_tick_callback) \
    X(profile_snapshot_create) X(profile_snapshot_free) X(profiler_snapshot_dump_csv) \
    X(obs_get_base_effect) X(gs_effect_get_param_by_name) X(gs_effect_set_texture) \
    X(gs_effect_loop) X(gs_draw_sprite) X(gs_texrender_reset) \
    X(obs_source_get_width) X(obs_source_get_height) X(obs_source_video_render)               \
    X(obs_source_process_filter_begin_with_color_space) X(obs_source_process_filter_tech_end) \
    X(obs_register_source_s) X(obs_source_release)                                            \
    X(gs_effect_create_from_file) X(gs_texrender_create) X(gs_texrender_destroy)              \
    X(gs_texrender_begin_with_color_space) X(gs_texrender_end) X(gs_texrender_get_texture)    \
    X(gs_matrix_push) X(gs_matrix_pop) X(gs_matrix_identity) X(gs_ortho) X(gs_set_viewport)   \
    X(gs_enable_depth_test) X(gs_set_cull_mode) X(gs_blend_state_push) X(gs_blend_state_pop)  \
    X(gs_enable_blending) X(gs_clear) X(gs_stagesurface_create) X(gs_stagesurface_destroy)    \
    X(gs_stage_texture) X(gs_stagesurface_map) X(gs_stagesurface_unmap) \
    X(obs_display_create) X(obs_display_destroy) X(obs_display_add_draw_callback) \
    X(gs_viewport_push) X(gs_viewport_pop) X(gs_projection_push) X(gs_projection_pop) X(bfree)
#define FRONT_API(X) X(obs_frontend_get_current_scene)

struct Api {
#define FIELD(n) decltype(&::n) n = nullptr;
    CORE_API(FIELD)
    FRONT_API(FIELD)
#undef FIELD
};
static Api A;

static FILE *stats = nullptr;
static FILE *feed = nullptr;
static std::string profile, out_dir;
static std::atomic<bool> running{true};
static std::atomic<double> filter_ms{-1.0};
static std::atomic<double> capture_ms{-1.0};
static std::atomic<unsigned> filter_draws{0};
static std::atomic<unsigned> capture_count{0};
static gs_effect_t *identity_effect = nullptr;
static double qpc_freq = 0;
static unsigned seq_counter = 0;

static double now_ms() {
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return (double)t.QuadPart * 1000.0 / qpc_freq;
}

static F05Queue<8192> samples;
static std::atomic<uint64_t> produced{0}, overflow{0};
static std::atomic<HWND> diagnostic_hwnd{nullptr};
static std::atomic<bool> diagnostic_display_created{false};
static bool diagnostic_display_state = false;
static void enqueue_sample(unsigned kind, uint64_t ns, double wall,
                           double value = 0, double latency = 0) {
    if (!running.load()) return;
    F05Sample sample{kind, ++produced, ns, wall, value, latency};
    if (!samples.push(sample)) ++overflow;
}
static void sample_tick(void *, float) {
    double flags = 0;
    if (diagnostic_display_state) {
        if (diagnostic_display_created.load()) flags += 1;
        HWND hwnd = diagnostic_hwnd.load();
        if (hwnd && IsWindow(hwnd)) {
            flags += 2;
            if (IsWindowVisible(hwnd)) flags += 4;
            if (IsIconic(hwnd)) flags += 8;
        }
    }
    enqueue_sample(1, A.obs_get_video_frame_time(), now_ms(), flags);
}
static uint64_t written = 0;
static void drain_samples() {
    F05Sample s;
    while (samples.pop(s)) {
        fprintf(stats, "sample,%u,%llu,%llu,%.6f,%.6f,%.6f\n", s.kind,
                (unsigned long long)s.sequence, (unsigned long long)s.frame_ns,
                s.wall_ms, s.value, s.latency_ms);
        ++written;
    }
}

// --- identity filter --------------------------------------------------------------------
static gs_color_space filter_space(void *, size_t, const gs_color_space *) { return GS_CS_SRGB; }
static const char *filter_name(void *) { return "F05 identity filter"; }
static void *filter_create(obs_data_t *, obs_source_t *source) { return source; }
static void filter_destroy(void *) {}
static void filter_render(void *opaque, gs_effect_t *) {
    auto *source = static_cast<obs_source_t *>(opaque);
    if (!identity_effect) return;
    double start = now_ms();
    if (A.obs_source_process_filter_begin_with_color_space(source, GS_RGBA, GS_CS_SRGB,
                                                           OBS_NO_DIRECT_RENDERING)) {
        A.obs_source_process_filter_tech_end(source, identity_effect, 0, 0, "IdentityPixels");
        ++filter_draws;
    }
    double elapsed = now_ms() - start;
    filter_ms.store(elapsed);
    enqueue_sample(2, A.obs_get_video_frame_time(), start, elapsed);
}

// --- approved preview path: 4K staging readback ------------------------------------------
struct Capture {
    unsigned width = 0, height = 0;
    bool ok = false;
    std::vector<uint8_t> pixels;  // 640x360 downscale for transport
};

static bool capture_scene(Capture *out) {
    obs_source_t *scene = A.obs_frontend_get_current_scene();
    if (!scene) return false;
    unsigned w = A.obs_source_get_width(scene), h = A.obs_source_get_height(scene);
    if (!w || !h || w > 3840 || h > 2160) {
        A.obs_source_release(scene);
        return false;
    }
    bool ok = false;
    gs_texrender_t *target = A.gs_texrender_create(GS_RGBA, GS_ZS_NONE);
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
        auto *stage = A.gs_stagesurface_create(w, h, GS_RGBA);
        if (stage) {
            A.gs_stage_texture(stage, A.gs_texrender_get_texture(target));
            uint8_t *bytes = nullptr;
            uint32_t pitch = 0;
            if (A.gs_stagesurface_map(stage, &bytes, &pitch) && pitch >= w * 4) {
                const unsigned dw = 640, dh = 360;
                out->pixels.resize((size_t)dw * dh * 4);
                for (unsigned y = 0; y < dh; ++y) {
                    unsigned sy = (unsigned)((unsigned long long)y * h / dh);
                    for (unsigned x = 0; x < dw; ++x) {
                        unsigned sx = (unsigned)((unsigned long long)x * w / dw);
                        memcpy(&out->pixels[((size_t)y * dw + x) * 4],
                               bytes + (size_t)sy * pitch + (size_t)sx * 4, 4);
                    }
                }
                out->width = dw;
                out->height = dh;
                ok = true;
                A.gs_stagesurface_unmap(stage);
            }
            A.gs_stagesurface_destroy(stage);
        }
    }
    if (target) A.gs_texrender_destroy(target);
    A.obs_source_release(scene);
    return ok;
}

static void capture_job(void *opaque) {
    auto *job = static_cast<Capture *>(opaque);
    A.obs_enter_graphics();
    job->ok = capture_scene(job);
    A.obs_leave_graphics();
}

static void preview_loop() {
    static std::string fixed_path;
    static bool wrote_any = false;
    while (running) {
        Capture job;
        double start = now_ms();
        A.obs_queue_task(OBS_TASK_GRAPHICS, capture_job, &job, true);
        double elapsed = now_ms() - start;
        if (!job.ok) {
            std::this_thread::sleep_for(std::chrono::milliseconds(16));
            continue;
        }
        capture_ms.store(elapsed);
        ++capture_count;
        if (fixed_path.empty()) fixed_path = out_dir + "/preview-frame.rgba";
        if (!wrote_any) {
            FILE *f = fopen(fixed_path.c_str(), "wb");
            if (f) {
                fwrite(job.pixels.data(), 1, job.pixels.size(), f);
                fclose(f);
            }
            wrote_any = true;
        }
        unsigned seq = ++seq_counter;
        char path[MAX_PATH];
        snprintf(path, sizeof(path), "%s", fixed_path.c_str());
        for (char *p = path; *p; ++p)
            if (*p == '\\') *p = '/';
        fprintf(feed,
                "frame seq=%u gen=1 cap=f05 produced=%lld w=%u h=%u stage=graded fmt=RGBA8 path=%s\n",
                seq, (long long)GetTickCount64(), job.width, job.height, path);
        fflush(feed);
        std::this_thread::sleep_for(std::chrono::milliseconds(16));
    }
}

// --- display preview: in-process HWND + obs_display, no CPU readback -------------------
static HWND preview_hwnd = nullptr;
static obs_display_t *preview_display = nullptr;
static std::thread ui_thread;
static std::thread black_thread;
static std::atomic<bool> ui_running{true};
static std::atomic<double> present_ms{-1.0};
static std::atomic<double> present_latency{-1.0};

static std::atomic<unsigned> draw_count{0};
static gs_texrender_t *checked_preview = nullptr;
struct BlackSlot { gs_stagesurf_t *surface = nullptr; uint64_t ns = 0; double wall = 0; };
static BlackSlot black_slots[3];
static unsigned black_index = 0;

static void check_preview_texture(gs_texture_t *texture, uint64_t ns, double wall) {
    auto &slot = black_slots[black_index++ % 3];
    if (!slot.surface) slot.surface = A.gs_stagesurface_create(640, 360, GS_RGBA);
    if (!slot.surface) return; // missing evidence fails coverage verification
    if (slot.ns) {
        uint8_t *bytes = nullptr;
        uint32_t pitch = 0;
        if (A.gs_stagesurface_map(slot.surface, &bytes, &pitch)) {
            if (pitch >= 640 * 4) {
                unsigned pixel=0;
                uint32_t rgb=f05_rgb_witness(bytes, pitch, 640, 360, pixel);
                enqueue_sample(4, slot.ns, slot.wall, (double)rgb, (double)pixel);
            }
            A.gs_stagesurface_unmap(slot.surface);
        }
    }
    A.gs_stage_texture(slot.surface, texture);
    slot.ns = ns;
    slot.wall = wall;
}
static void display_draw(void *, uint32_t cx, uint32_t cy) {
    double start = now_ms();
    long long frame_ns = (long long)A.obs_get_video_frame_time();
    unsigned dc = draw_count.fetch_add(1);
    (void)dc;
    obs_source_t *scene = A.obs_frontend_get_current_scene();
    if (!scene) return;
    unsigned w = A.obs_source_get_width(scene), h = A.obs_source_get_height(scene);
    if (!w || !h) { A.obs_source_release(scene); return; }
    A.gs_viewport_push();
    A.gs_projection_push();
    A.gs_ortho(0.0f, (float)cx, (float)cy, 0.0f, -100.0f, 100.0f);
    A.gs_enable_depth_test(false);
    A.gs_set_cull_mode(GS_NEITHER);
    A.gs_blend_state_push();
    A.gs_enable_blending(false);
    vec4 clear = {0.0f, 0.0f, 0.0f, 1.0f};
    A.gs_clear(GS_CLEAR_COLOR, &clear, 1, 0);
    if (!checked_preview) checked_preview = A.gs_texrender_create(GS_RGBA, GS_ZS_NONE);
    if (checked_preview) A.gs_texrender_reset(checked_preview);
    if (checked_preview && A.gs_texrender_begin_with_color_space(checked_preview, 640, 360, GS_CS_SRGB)) {
        A.gs_matrix_push();
        A.gs_matrix_identity();
        A.gs_ortho(0, (float)w, 0, (float)h, -100, 100);
        A.gs_clear(GS_CLEAR_COLOR, &clear, 1, 0);
        const char *inject = getenv("YX_F05_TEST_BLACK_AT");
        if (!inject || dc != (unsigned)strtoul(inject, nullptr, 10)) A.obs_source_video_render(scene);
        A.gs_matrix_pop();
        A.gs_texrender_end(checked_preview);
        auto *texture = A.gs_texrender_get_texture(checked_preview);
        auto *effect = A.obs_get_base_effect(OBS_EFFECT_DEFAULT);
        A.gs_ortho(0, (float)cx, 0, (float)cy, -100, 100);
        A.gs_effect_set_texture(A.gs_effect_get_param_by_name(effect, "image"), texture);
        while (A.gs_effect_loop(effect, "Draw")) A.gs_draw_sprite(texture, 0, cx, cy);
        check_preview_texture(texture, (uint64_t)frame_ns, start);
    }
    A.gs_blend_state_pop();
    A.gs_projection_pop();
    A.gs_viewport_pop();
    present_ms.store(now_ms() - start);
    if (frame_ns > 0) {
        double latency = start - (double)frame_ns / 1000000.0;
        if (latency >= 0 && latency < 5000) present_latency.store(latency);
        enqueue_sample(3, (uint64_t)frame_ns, start, now_ms() - start, latency);
    }
    A.obs_source_release(scene);
}

static LRESULT CALLBACK preview_proc(HWND h, UINT msg, WPARAM w, LPARAM l) {
    if (msg == WM_CLOSE) { DestroyWindow(h); return 0; }
    if (msg == WM_DESTROY) { PostQuitMessage(0); return 0; }
    return DefWindowProcW(h, msg, w, l);
}

static void black_check_thread() {
    std::this_thread::sleep_for(std::chrono::milliseconds(2000));
    Capture job;
    A.obs_queue_task(OBS_TASK_GRAPHICS, capture_job, &job, true);
    if (job.ok) {
        std::string path = out_dir + "/black-check.rgba";
        FILE *f = fopen(path.c_str(), "wb");
        if (f) { fwrite(job.pixels.data(), 1, job.pixels.size(), f); fclose(f); }
    }
}

static void display_thread() {
    WNDCLASSEXW wc = {};
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = preview_proc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.hCursor = LoadCursor(nullptr, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)GetStockObject(BLACK_BRUSH);
    wc.lpszClassName = L"F05DisplayPreview";
    RegisterClassExW(&wc);
    preview_hwnd = CreateWindowExW(0, L"F05DisplayPreview", L"F05 Display Preview",
                                   WS_OVERLAPPEDWINDOW, 80, 80, 640, 360, nullptr, nullptr,
                                   wc.hInstance, nullptr);
    if (!preview_hwnd) return;
    diagnostic_hwnd.store(preview_hwnd);
    ShowWindow(preview_hwnd, SW_SHOWNOACTIVATE);
    struct gs_init_data info = {};
    info.cx = 640;
    info.cy = 360;
    info.num_backbuffers = 1;
    info.format = GS_RGBA;
    info.zsformat = GS_ZS_NONE;
    info.window.hwnd = preview_hwnd;
    preview_display = A.obs_display_create(&info, 0xFF000000);
    if (preview_display) {
        A.obs_display_add_draw_callback(preview_display, display_draw, nullptr);
        diagnostic_display_created.store(true);
        fprintf(stats, "note,display_created\n");
    } else {
        fprintf(stats, "note,display_create_failed\n");
    }
    fflush(stats);
    MSG msg;
    while (ui_running && GetMessageW(&msg, nullptr, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    diagnostic_display_created.store(false);
    if (preview_display) { A.obs_display_destroy(preview_display); preview_display = nullptr; }
    diagnostic_hwnd.store(nullptr);
}

// --- sampling -----------------------------------------------------------------------------
static void dump_profile(const char *label) {
    double before = now_ms();
    auto *snapshot = A.profile_snapshot_create();
    double after = now_ms();
    std::string path = out_dir + "/profiler-" + label + ".csv";
    bool ok = snapshot && A.profiler_snapshot_dump_csv(snapshot, path.c_str());
    if (snapshot) A.profile_snapshot_free(snapshot);
    fprintf(stats, "profile_%s,%.6f,%.6f,%u\n", label, before, after, ok ? 1 : 0);
}
static void stats_loop() {
    while (running && A.obs_get_video_frame_time() < 1000)  // wait for video
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    double last_sample = now_ms();
    double last_mem = last_sample;
    const char *warm = getenv("YX_F05_WARMUP_S"), *measure = getenv("YX_F05_MEASURE_S");
    double begin_profile = last_sample + (warm ? atof(warm) : 60.0) * 1000.0;
    double end_profile = begin_profile + (measure ? atof(measure) : 600.0) * 1000.0;
    bool dumped_start = false, dumped_end = false;
    fprintf(stats, "ready,%.1f\n", last_sample);
    fflush(stats);
    A.obs_add_tick_callback(sample_tick, nullptr);
    ULONGLONG last_cpu = 0;
    FILETIME create{}, exit{}, kernel{}, user{};
    bool have_cpu = false;
    while (running) {
        std::string stop_path = out_dir + "/stop";
        if (GetFileAttributesA(stop_path.c_str()) != INVALID_FILE_ATTRIBUTES) {
            running = false;
            break;
        }
        drain_samples();
        double wall = now_ms();
        if (!dumped_start && wall >= begin_profile) { dump_profile("start"); dumped_start = true; }
        if (!dumped_end && wall >= end_profile) { dump_profile("end"); dumped_end = true; }
        if (wall - last_sample >= 1000.0) {
            double interval_ms = wall - last_sample;
            last_sample = wall;
            if (GetProcessTimes(GetCurrentProcess(), &create, &exit, &kernel, &user)) {
                ULONGLONG cpu = ((ULONGLONG)kernel.dwHighDateTime << 32 | kernel.dwLowDateTime) +
                                ((ULONGLONG)user.dwHighDateTime << 32 | user.dwLowDateTime);
                if (have_cpu) {
                    double pct = 100.0 * ((double)(cpu - last_cpu) / 1e7) / (interval_ms / 1000.0);
                    fprintf(stats, "res,%.6f,%.6f,%.6f\n", wall, interval_ms, pct);
                    fflush(stats);
                }
                last_cpu = cpu;
                have_cpu = true;
            }
        }
        if (wall - last_mem >= 60000.0) {
            PROCESS_MEMORY_COUNTERS_EX2 pmc{};
            if (GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS *)&pmc, sizeof(pmc))) {
                fprintf(stats, "mem,%.1f,%.1f\n", wall,
                        (double)pmc.PrivateWorkingSetSize / (1024.0 * 1024.0));
                fflush(stats);
            }
            last_mem = wall;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
    A.obs_remove_tick_callback(sample_tick, nullptr);
    // running=false prevents new events. Synchronize any renderer already in flight.
    A.obs_enter_graphics();
    A.obs_leave_graphics();
    drain_samples();
    fprintf(stats, "integrity,%llu,%llu,%llu\n", (unsigned long long)produced.load(),
            (unsigned long long)written, (unsigned long long)overflow.load());
    // final memory sample only if cadence would end short
    double stop_wall = now_ms();
    if (stop_wall - last_mem >= 50000.0) {
        PROCESS_MEMORY_COUNTERS_EX2 pmc{};
        if (GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS *)&pmc, sizeof(pmc)))
            fprintf(stats, "mem,%.1f,%.1f\n", stop_wall,
                    (double)pmc.PrivateWorkingSetSize / (1024.0 * 1024.0));
    }
    std::string stopped_path = out_dir + "/probe-stopped";
    FILE *stopped = fopen(stopped_path.c_str(), "wb");
    if (stopped) { fputs("ok\n", stopped); fclose(stopped); }
    fflush(stats);
}

static std::thread stats_thread, preview_thread;

bool obs_module_load(void) {
    const char *isolated = getenv("YX_F05_ISOLATED");
    if (!isolated || strcmp(isolated, "1")) return false;
    HMODULE core = GetModuleHandleW(L"obs.dll");
    HMODULE frontend = GetModuleHandleW(L"obs-frontend-api.dll");
    if (!core || !frontend) return false;
#define RESOLVE(module, n) A.n = reinterpret_cast<decltype(A.n)>(GetProcAddress(module, #n)); if (!A.n) return false;
#define RC(n) RESOLVE(core, n)
    CORE_API(RC)
#undef RC
#define RF(n) RESOLVE(frontend, n)
    FRONT_API(RF)
#undef RF
#undef RESOLVE

    timeBeginPeriod(1);
    LARGE_INTEGER freq;
    QueryPerformanceFrequency(&freq);
    qpc_freq = (double)freq.QuadPart;

    const char *stats_path = getenv("YX_F05_STATS");
    const char *out = getenv("YX_F05_OUT");
    if (!stats_path || !out) return false;
    out_dir = out;
    for (auto &ch : out_dir) if (ch == '\\') ch = '/';
    stats = fopen(stats_path, "w");
    if (!stats) return false;
    fprintf(stats, "schema,3\nkind,a,b,c,d\n");
    fflush(stats);
    profile = getenv("YX_F05_PROFILE") ? getenv("YX_F05_PROFILE") : "bypass";
    diagnostic_display_state = getenv("YX_F05_DIAG_DISPLAY_STATE") != nullptr;

    if (profile != "bypass") {
        const char *effect = getenv("YX_F05_EFFECT");
        if (!effect) return false;
        A.obs_enter_graphics();
        char *error = nullptr;
        identity_effect = A.gs_effect_create_from_file(effect, &error);
        A.obs_leave_graphics();
        if (error) { A.bfree(error); error = nullptr; }
        if (!identity_effect) return false;
        struct obs_source_info info = {};
        info.id = "f05-identity";
        info.type = OBS_SOURCE_TYPE_FILTER;
        info.output_flags = OBS_SOURCE_VIDEO | OBS_SOURCE_SRGB;
        info.video_get_color_space = filter_space;
        info.get_name = filter_name;
        info.create = filter_create;
        info.destroy = filter_destroy;
        info.video_render = filter_render;
        A.obs_register_source_s(&info, sizeof(info));
    }

    const char *mode = getenv("YX_F05_PREVIEW");
    if (profile == "preview" && mode && !strcmp(mode, "display")) {
        ui_thread = std::thread(display_thread);
        black_thread = std::thread(black_check_thread);
        stats_thread = std::thread(stats_loop);
        return true;
    }
    if (profile == "preview") {
        const char *feed_path = getenv("YX_F05_FEED");
        if (!feed_path) return false;
        feed = fopen(feed_path, "a");
        if (!feed) return false;
        fprintf(feed, "bind gen=1 cap=f05\n");
        fflush(feed);
        preview_thread = std::thread(preview_loop);
    }
    stats_thread = std::thread(stats_loop);
    return true;
}

void obs_module_unload(void) {
    running = false;
    if (stats_thread.joinable()) stats_thread.join();
    if (preview_thread.joinable()) preview_thread.join();
    if (black_thread.joinable()) black_thread.join();
    if (ui_thread.joinable()) {
        ui_running = false;
        if (preview_hwnd) PostMessageW(preview_hwnd, WM_CLOSE, 0, 0);
        ui_thread.join();
    }
    A.obs_enter_graphics();
    for (auto &slot : black_slots) if (slot.surface) A.gs_stagesurface_destroy(slot.surface);
    if (checked_preview) A.gs_texrender_destroy(checked_preview);
    A.obs_leave_graphics();
    if (stats) { fclose(stats); stats = nullptr; }
    if (feed) { fclose(feed); feed = nullptr; }
    timeEndPeriod(1);
}
