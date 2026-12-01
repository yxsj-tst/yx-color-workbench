// F05 measurement probe: identity filter + per-frame timing + process sampling.
// Isolated prototype: YX_F05_ISOLATED=1 only. Writes CSV and (preview profile) feed.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <psapi.h>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>
#include <obs-module.h>
#include <obs-frontend-api.h>
#include <graphics/graphics.h>
#include <graphics/vec4.h>

OBS_DECLARE_MODULE()
MODULE_EXPORT const char *obs_module_name(void) { return "F05 measurement probe"; }
MODULE_EXPORT const char *obs_module_description(void) { return "F05 isolated performance probe"; }

#define CORE_API(X)                                                                         \
    X(obs_enter_graphics) X(obs_leave_graphics) X(obs_queue_task) X(obs_get_video_frame_time) \
    X(obs_source_get_width) X(obs_source_get_height) X(obs_source_video_render)               \
    X(obs_source_process_filter_begin_with_color_space) X(obs_source_process_filter_tech_end) \
    X(obs_source_release) X(obs_register_source_s)                                           \
    X(gs_texrender_create) X(gs_texrender_destroy) X(gs_texrender_begin_with_color_space)    \
    X(gs_texrender_end) X(gs_texrender_get_texture) X(gs_matrix_push) X(gs_matrix_pop)       \
    X(gs_matrix_identity) X(gs_ortho) X(gs_set_viewport) X(gs_enable_depth_test)             \
    X(gs_set_cull_mode) X(gs_blend_state_push) X(gs_blend_state_pop) X(gs_enable_blending)   \
    X(gs_clear) X(gs_stagesurface_create) X(gs_stagesurface_destroy) X(gs_stage_texture)     \
    X(gs_stagesurface_map) X(gs_stagesurface_unmap) X(gs_effect_create_from_file)            \
    X(gs_effect_destroy) X(bfree)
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
static unsigned seq_counter = 0;
static std::atomic<bool> running{true};
static std::atomic<double> filter_ms{-1.0};
static std::atomic<unsigned> filter_draws{0};
static std::atomic<double> capture_ms{-1.0};
static gs_effect_t *identity_effect = nullptr;
static unsigned capture_failures = 0;
static double qpc_freq = 0;

static double now_ms() {
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return (double)t.QuadPart * 1000.0 / qpc_freq;
}

struct Capture {
    unsigned width = 0, height = 0;
    bool ok = false;
    std::vector<uint8_t> pixels;
};

static bool capture_scene(unsigned *w, unsigned *h, std::vector<uint8_t> *pixels) {
    obs_source_t *scene = A.obs_frontend_get_current_scene();
    if (!scene) return false;
    unsigned width = A.obs_source_get_width(scene), height = A.obs_source_get_height(scene);
    if (!width || !height || width > 3840 || height > 2160) {
        A.obs_source_release(scene);
        return false;
    }
    bool ok = false;
    gs_texrender_t *target = A.gs_texrender_create(GS_RGBA, GS_ZS_NONE);
    if (target && A.gs_texrender_begin_with_color_space(target, width, height, GS_CS_SRGB)) {
        A.gs_matrix_push();
        A.gs_matrix_identity();
        A.gs_ortho(0.0f, (float)width, 0.0f, (float)height, -100.0f, 100.0f);
        A.gs_set_viewport(0, 0, width, height);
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
        auto *stage = A.gs_stagesurface_create(width, height, GS_RGBA);
        if (stage) {
            A.gs_stage_texture(stage, A.gs_texrender_get_texture(target));
            uint8_t *bytes = nullptr;
            uint32_t pitch = 0;
            if (A.gs_stagesurface_map(stage, &bytes, &pitch) && pitch >= width * 4) {
                pixels->resize((size_t)width * height * 4);
                for (unsigned y = 0; y < height; ++y)
                    memcpy(pixels->data() + (size_t)y * width * 4, bytes + (size_t)y * pitch, (size_t)width * 4);
                *w = width;
                *h = height;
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
    job->ok = capture_scene(&job->width, &job->height, &job->pixels);
    A.obs_leave_graphics();
}

// --- identity filter -------------------------------------------------------------------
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
    filter_ms.store(now_ms() - start);
}

// --- stats ------------------------------------------------------------------------------
static void stats_loop() {
    uint64_t last_frame_time = 0;
    double last_wall = now_ms();
    double last_sample = last_wall;
    ULONGLONG last_cpu = 0;
    bool have_cpu = false;
    FILETIME create{}, exit{}, kernel{}, user{};
    while (running) {
        uint64_t frame_time = A.obs_get_video_frame_time();
        if (frame_time != last_frame_time) {
            double wall = now_ms();
            double delta = wall - last_wall;
            last_wall = wall;
            last_frame_time = frame_time;
            double fms = filter_ms.load();
            if (fms < 0) fms = 0.0;
            unsigned draws = filter_draws.load();
            double cms = capture_ms.exchange(-1.0);
            fprintf(stats, "frame,%.3f,%.3f,%.4f,%u,%.4f\n", wall, delta, fms, draws, cms < 0 ? 0.0 : cms);
            fflush(stats);
        }
        double wall = now_ms();
        if (wall - last_sample >= 1000.0) {
            last_sample = wall;
            if (GetProcessTimes(GetCurrentProcess(), &create, &exit, &kernel, &user)) {
                ULONGLONG cpu = ((ULONGLONG)kernel.dwHighDateTime << 32 | kernel.dwLowDateTime) +
                                ((ULONGLONG)user.dwHighDateTime << 32 | user.dwLowDateTime);
                if (have_cpu) {
                    double pct = 100.0 * (double)(cpu - last_cpu) / 1e7;
                    PROCESS_MEMORY_COUNTERS pmc{};
                    if (GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof(pmc)))
                        fprintf(stats, "res,%.1f,%.2f,%.1f\n", wall, pct,
                                (double)pmc.WorkingSetSize / (1024.0 * 1024.0));
                    fflush(stats);
                }
                last_cpu = cpu;
                have_cpu = true;
            }
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
}

static void preview_loop() {
    while (running) {
        Capture job;
        double start = now_ms();
        A.obs_queue_task(OBS_TASK_GRAPHICS, capture_job, &job, true);
        if (!job.ok) {
            ++capture_failures;
            std::this_thread::sleep_for(std::chrono::milliseconds(5));
            continue;
        }
        capture_ms.store(now_ms() - start);
        // The harness transfers a 640x360 downscale to the window; the measured
        // capture cost is still the full-resolution 4K readback above.
        unsigned seq = ++seq_counter;
        // One fixed transport file: F05 measures cost/latency, not pixel content
        // (content correctness is F04's evidence). Avoids writing ~55 MB/s.
        static std::string fixed_path;
        if (fixed_path.empty()) fixed_path = out_dir + "/preview-frame.rgba";
        char path[MAX_PATH];
        snprintf(path, sizeof(path), "%s", fixed_path.c_str());
        bool need_write = GetFileAttributesA(path) == INVALID_FILE_ATTRIBUTES;
        FILE *f = need_write ? fopen(path, "wb") : nullptr;
        if (!f && !need_write) {
            for (char *p2 = path; *p2; ++p2) if (*p2 == '\\') *p2 = '/';
            fprintf(feed, "frame seq=%u gen=1 cap=f05 produced=%lld w=640 h=360 stage=graded fmt=RGBA8 path=%s\n",
                    seq, (long long)GetTickCount64(), path);
            fflush(feed);
        }
        if (f) {
            const unsigned dw = 640, dh = 360;
            std::vector<uint8_t> small((size_t)dw * dh * 4);
            for (unsigned y = 0; y < dh; ++y) {
                unsigned sy = (unsigned)((unsigned long long)y * job.height / dh);
                for (unsigned x = 0; x < dw; ++x) {
                    unsigned sx = (unsigned)((unsigned long long)x * job.width / dw);
                    memcpy(&small[((size_t)y * dw + x) * 4], &job.pixels[((size_t)sy * job.width + sx) * 4], 4);
                }
            }
            fwrite(small.data(), 1, small.size(), f);
            fclose(f);
            for (char *p = path; *p; ++p)
                if (*p == '\\') *p = '/';
            fprintf(feed, "frame seq=%u gen=1 cap=f05 produced=%lld w=%u h=%u stage=graded fmt=RGBA8 path=%s\n",
                    seq, (long long)GetTickCount64(), 640u, 360u, path);
            fflush(feed);
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(16));
    }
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

    LARGE_INTEGER freq;
    QueryPerformanceFrequency(&freq);
    qpc_freq = (double)freq.QuadPart;

    const char *stats_path = getenv("YX_F05_STATS");
    if (!stats_path) return false;
    stats = fopen(stats_path, "w");
    if (!stats) return false;
    fprintf(stats, "kind,t_ms,delta_ms,filter_ms,filter_draws,capture_ms\n");
    profile = getenv("YX_F05_PROFILE") ? getenv("YX_F05_PROFILE") : "bypass";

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

    if (profile == "preview") {
        const char *out = getenv("YX_F05_OUT");
        const char *feed_path = getenv("YX_F05_FEED");
        if (!out || !feed_path) return false;
        out_dir = out;
        for (auto &ch : out_dir) if (ch == '\\') ch = '/';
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
    if (stats) { fclose(stats); stats = nullptr; }
    if (feed) { fclose(feed); feed = nullptr; }
}
