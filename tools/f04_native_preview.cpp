// F04 native frame producer: renders the current OBS scene and writes one
// preview frame on demand, in the feed format the preview window already eats.
// Isolated prototype only: gated by YX_F04_ISOLATED=1, writes no OBS state.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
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
MODULE_EXPORT const char *obs_module_name(void) { return "F04 native frame producer"; }
MODULE_EXPORT const char *obs_module_description(void) { return "F04 isolated preview frame producer"; }

#define CORE_API(X)                                                                        \
    X(obs_enter_graphics) X(obs_leave_graphics) X(obs_queue_task)                          \
    X(obs_source_get_width) X(obs_source_get_height) X(obs_source_video_render)            \
    X(obs_source_release)                                                                  \
    X(gs_texrender_create) X(gs_texrender_destroy) X(gs_texrender_begin_with_color_space)  \
    X(gs_texrender_end) X(gs_texrender_get_texture) X(gs_matrix_push) X(gs_matrix_pop)     \
    X(gs_matrix_identity) X(gs_ortho) X(gs_set_viewport) X(gs_enable_depth_test)           \
    X(gs_set_cull_mode) X(gs_blend_state_push) X(gs_blend_state_pop)                       \
    X(gs_enable_blending) X(gs_clear) X(gs_stagesurface_create) X(gs_stagesurface_destroy) \
    X(gs_stage_texture) X(gs_stagesurface_map) X(gs_stagesurface_unmap)
#define FRONT_API(X) X(obs_frontend_get_current_scene)

struct Api {
#define FIELD(n) decltype(&::n) n = nullptr;
    CORE_API(FIELD)
    FRONT_API(FIELD)
#undef FIELD
};
static Api A;

static FILE *feed_file = nullptr;
static std::string control_path, feed_path, out_dir;
static unsigned seq_counter = 0;
static unsigned gen_value = 0;
static std::string cap_value;
static std::atomic<bool> running{true};
static std::thread worker;
static long control_consumed = 0;

static bool capture_scene(unsigned *width, unsigned *height, std::vector<uint8_t> *pixels) {
    obs_source_t *scene = A.obs_frontend_get_current_scene();
    if (!scene) return false;
    unsigned w = A.obs_source_get_width(scene);
    unsigned h = A.obs_source_get_height(scene);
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
                pixels->resize((size_t)w * h * 4);
                for (unsigned y = 0; y < h; ++y)
                    memcpy(pixels->data() + (size_t)y * w * 4, bytes + (size_t)y * pitch, (size_t)w * 4);
                *width = w;
                *height = h;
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

struct Capture {
    unsigned width = 0, height = 0;
    bool ok = false;
    std::vector<uint8_t> pixels;
};

static void capture_job(void *opaque) {
    auto *job = static_cast<Capture *>(opaque);
    A.obs_enter_graphics();
    job->ok = capture_scene(&job->width, &job->height, &job->pixels);
    A.obs_leave_graphics();
}

static bool do_capture(Capture *out) {
    A.obs_queue_task(OBS_TASK_GRAPHICS, capture_job, out, true);
    return out->ok;
}

static void emit_frame(unsigned gen, const std::string &cap, unsigned delay_ms) {
    Capture job;
    for (int attempt = 0; attempt < 25; ++attempt) {
        if (do_capture(&job)) break;
        std::this_thread::sleep_for(std::chrono::milliseconds(40));
    }
    if (!job.ok) {
        fprintf(feed_file, "note emit_failed\n");
        fflush(feed_file);
        return;
    }
    long long produced = (long long)GetTickCount64();
    if (delay_ms) std::this_thread::sleep_for(std::chrono::milliseconds(delay_ms));
    unsigned seq = ++seq_counter;
    char path[MAX_PATH];
    snprintf(path, sizeof(path), "%s/frame-%u.rgba", out_dir.c_str(), seq);
    FILE *f = fopen(path, "wb");
    if (!f) return;
    fwrite(job.pixels.data(), 1, job.pixels.size(), f);
    fclose(f);
    for (char *p = path; *p; ++p)
        if (*p == '\\') *p = '/';
    fprintf(feed_file,
            "frame seq=%u gen=%u cap=%s produced=%lld w=%u h=%u stage=graded fmt=RGBA8 path=%s\n",
            seq, gen, cap.c_str(), produced, job.width, job.height, path);
    fflush(feed_file);
}

static void handle_command(const std::string &line) {
    if (line.rfind("bind ", 0) == 0) {
        unsigned gen = 0;
        char cap[128] = {};
        const char *g = strstr(line.c_str(), "gen=");
        const char *c = strstr(line.c_str(), "cap=");
        if (g) gen = (unsigned)strtoul(g + 4, nullptr, 10);
        if (c) sscanf(c + 4, "%127s", cap);
        gen_value = gen;
        cap_value = cap;
        fprintf(feed_file, "bind gen=%u cap=%s\n", gen, cap);
        fflush(feed_file);
    } else if (line.rfind("emit", 0) == 0) {
        unsigned delay = 0, gen = gen_value;
        std::string cap = cap_value;
        const char *d = strstr(line.c_str(), "delay=");
        const char *g = strstr(line.c_str(), "gen=");
        const char *c = strstr(line.c_str(), "cap=");
        if (d) delay = (unsigned)strtoul(d + 6, nullptr, 10);
        if (g) gen = (unsigned)strtoul(g + 4, nullptr, 10);
        if (c) {
            char v[128] = {};
            sscanf(c + 4, "%127s", v);
            cap = v;
        }
        emit_frame(gen, cap, delay);
    } else if (line.rfind("close", 0) == 0) {
        fprintf(feed_file, "close\n");
        fflush(feed_file);
        running = false;
    }
}

static void worker_loop() {
    while (running) {
        FILE *f = fopen(control_path.c_str(), "rb");
        if (f) {
            fseek(f, control_consumed, SEEK_SET);
            char buf[512];
            while (fgets(buf, sizeof(buf), f)) {
                size_t len = strlen(buf);
                if (len && buf[len - 1] != '\n') break;
                control_consumed += (long)len;
                std::string line(buf, len);
                while (!line.empty() && (line.back() == '\n' || line.back() == '\r')) line.pop_back();
                if (!line.empty()) handle_command(line);
            }
            fclose(f);
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
}

bool obs_module_load(void) {
    const char *isolated = getenv("YX_F04_ISOLATED");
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

    const char *control = getenv("YX_F04_CONTROL");
    const char *feed = getenv("YX_F04_FEED");
    const char *out = getenv("YX_F04_OUT");
    if (!control || !feed || !out) return false;
    control_path = control;
    feed_path = feed;
    out_dir = out;
    for (auto *s : {&control_path, &feed_path, &out_dir}) {
        for (auto &ch : *s)
            if (ch == '\\') ch = '/';
    }
    feed_file = fopen(feed_path.c_str(), "a");
    if (!feed_file) return false;
    fprintf(feed_file, "note module_ready\n");
    fflush(feed_file);
    worker = std::thread(worker_loop);
    return true;
}

void obs_module_unload(void) {
    running = false;
    if (worker.joinable()) worker.join();
    if (feed_file) {
        fclose(feed_file);
        feed_file = nullptr;
    }
}






