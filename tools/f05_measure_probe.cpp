// F05 measurement probe: identity filter + per-frame timing + process sampling.
// Isolated prototype: YX_F05_ISOLATED=1 only. Writes CSV and (preview profile) feed.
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
#include <obs-module.h>
#include <graphics/graphics.h>

OBS_DECLARE_MODULE()
MODULE_EXPORT const char *obs_module_name(void) { return "F05 measurement probe"; }
MODULE_EXPORT const char *obs_module_description(void) { return "F05 isolated performance probe"; }

#define CORE_API(X)                                                                         \
    X(obs_enter_graphics) X(obs_leave_graphics) X(obs_get_total_frames) X(obs_get_lagged_frames) \
    X(obs_add_raw_video_callback2) X(obs_remove_raw_video_callback)                           \
    X(obs_source_process_filter_begin_with_color_space) X(obs_source_process_filter_tech_end) \
    X(obs_register_source_s) X(gs_effect_create_from_file) X(bfree)

struct Api {
#define FIELD(n) decltype(&::n) n = nullptr;
    CORE_API(FIELD)
#undef FIELD
};
static Api A;

static FILE *stats = nullptr;
static FILE *feed = nullptr;
static std::string profile, out_dir;
static unsigned seq_counter = 0;
static std::atomic<bool> running{true};
static gs_effect_t *identity_effect = nullptr;
static double qpc_freq = 0;

static double now_ms() {
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return (double)t.QuadPart * 1000.0 / qpc_freq;
}

struct Capture {
    unsigned width = 0, height = 0;
    bool ok = false;
    ULONGLONG produced = 0;
    double elapsed_ms = 0.0;
    std::vector<uint8_t> pixels;
};

static std::mutex capture_mutex;
static Capture latest_capture;
static uint64_t latest_capture_version = 0;
static std::atomic<bool> raw_callback_registered{false};
static std::atomic<bool> samples_dumped{false};
struct TimedSample { double t_ms; double value; };
static TimedSample filter_samples[50000];
static TimedSample capture_samples[12000];
static std::atomic<unsigned> filter_sample_count{0};
static std::atomic<unsigned> capture_sample_count{0};

static void dump_samples() {
    if (samples_dumped.exchange(true)) return;
    unsigned filter_count = min(filter_sample_count.load(std::memory_order_acquire),
                                (unsigned)(sizeof(filter_samples) / sizeof(filter_samples[0])));
    for (unsigned i = 0; i < filter_count; ++i)
        fprintf(stats, "filter,%.3f,%.4f\n", filter_samples[i].t_ms, filter_samples[i].value);
    unsigned capture_count = min(capture_sample_count.load(std::memory_order_acquire),
                                 (unsigned)(sizeof(capture_samples) / sizeof(capture_samples[0])));
    for (unsigned i = 0; i < capture_count; ++i)
        fprintf(stats, "capture,%.3f,%.4f\n", capture_samples[i].t_ms, capture_samples[i].value);
    fflush(stats);
}

static void raw_video_frame(void *, struct video_data *frame) {
    if (!running || !frame || !frame->data[0] || frame->linesize[0] < 640 * 4) return;
    Capture job;
    double start = now_ms();
    job.produced = GetTickCount64();
    job.width = 640;
    job.height = 360;
    job.pixels.resize((size_t)job.width * job.height * 4);
    for (unsigned y = 0; y < job.height; ++y)
        memcpy(job.pixels.data() + (size_t)y * job.width * 4,
               frame->data[0] + (size_t)y * frame->linesize[0], (size_t)job.width * 4);
    job.ok = true;
    job.elapsed_ms = now_ms() - start;
    unsigned sample_index = capture_sample_count.fetch_add(1, std::memory_order_relaxed);
    if (sample_index < sizeof(capture_samples) / sizeof(capture_samples[0]))
        capture_samples[sample_index] = {now_ms(), job.elapsed_ms};
    std::lock_guard<std::mutex> lock(capture_mutex);
    latest_capture = std::move(job);
    ++latest_capture_version;
}

static bool write_frame(const char *name, const Capture &job) {
    std::string path = out_dir + "/" + name;
    FILE *f = fopen(path.c_str(), "wb");
    if (!f) return false;
    size_t wrote = fwrite(job.pixels.data(), 1, job.pixels.size(), f);
    fclose(f);
    return wrote == job.pixels.size();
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
    }
    double elapsed = now_ms() - start;
    unsigned sample_index = filter_sample_count.fetch_add(1, std::memory_order_relaxed);
    if (sample_index < sizeof(filter_samples) / sizeof(filter_samples[0]))
        filter_samples[sample_index] = {now_ms(), elapsed};
}

// --- stats ------------------------------------------------------------------------------
static void stats_loop() {
    while (running && A.obs_get_total_frames() < 20)
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    double last_sample = now_ms();
    double last_mem_sample = last_sample;  // first memory sample at +60 s
    fprintf(stats, "video,%.3f,%u,%u\n", last_sample,
            A.obs_get_total_frames(), A.obs_get_lagged_frames());
    fprintf(stats, "ready\n");
    fflush(stats);
    ULONGLONG last_cpu = 0;
    bool have_cpu = false;
    FILETIME create{}, exit{}, kernel{}, user{};
    while (running) {
        std::string stop_path = out_dir + "/stop";
        if (GetFileAttributesA(stop_path.c_str()) != INVALID_FILE_ATTRIBUTES) {
            double stop_wall = now_ms();
            fprintf(stats, "video,%.3f,%u,%u\n", stop_wall,
                    A.obs_get_total_frames(), A.obs_get_lagged_frames());
            // Only write the final sample if the 60 s cadence would otherwise end
            // short; a duplicate sample would break the cadence check.
            if (stop_wall - last_mem_sample >= 50000.0) {
                PROCESS_MEMORY_COUNTERS_EX2 final_memory{};
                if (GetProcessMemoryInfo(GetCurrentProcess(),
                                         (PROCESS_MEMORY_COUNTERS *)&final_memory,
                                         sizeof(final_memory)))
                    fprintf(stats, "mem,%.1f,%.1f\n", stop_wall,
                            (double)final_memory.PrivateWorkingSetSize / (1024.0 * 1024.0));
            }
            if (raw_callback_registered.exchange(false))
                A.obs_remove_raw_video_callback(raw_video_frame, nullptr);
            dump_samples();
            std::string stopped_path = out_dir + "/probe-stopped";
            FILE *stopped = fopen(stopped_path.c_str(), "wb");
            if (stopped) { fputs("ok\n", stopped); fclose(stopped); }
            running = false;
            break;
        }
        double wall = now_ms();
        if (wall - last_sample >= 1000.0) {
            double interval_ms = wall - last_sample;
            last_sample = wall;
            fprintf(stats, "video,%.3f,%u,%u\n", wall,
                    A.obs_get_total_frames(), A.obs_get_lagged_frames());
            if (GetProcessTimes(GetCurrentProcess(), &create, &exit, &kernel, &user)) {
                ULONGLONG cpu = ((ULONGLONG)kernel.dwHighDateTime << 32 | kernel.dwLowDateTime) +
                                ((ULONGLONG)user.dwHighDateTime << 32 | user.dwLowDateTime);
                if (have_cpu) {
                    double pct = 100.0 * ((double)(cpu - last_cpu) / 1e7) / (interval_ms / 1000.0);
                    fprintf(stats, "res,%.1f,%.3f,%.2f\n", wall, interval_ms, pct);
                    fflush(stats);
                }
                last_cpu = cpu;
                have_cpu = true;
            }
        }
        if (wall - last_mem_sample >= 60000.0) {
            PROCESS_MEMORY_COUNTERS_EX2 pmc{};
            if (GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS *)&pmc, sizeof(pmc))) {
                fprintf(stats, "mem,%.1f,%.1f\n", wall,
                        (double)pmc.PrivateWorkingSetSize / (1024.0 * 1024.0));
                fflush(stats);
            }
            last_mem_sample = wall;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
}

static void preview_loop() {
    uint64_t consumed = 0;
    while (running) {
        Capture job;
        {
            std::lock_guard<std::mutex> lock(capture_mutex);
            if (latest_capture_version != consumed) {
                job = latest_capture;
                consumed = latest_capture_version;
            }
        }
        if (!job.ok) {
            std::this_thread::sleep_for(std::chrono::milliseconds(2));
            continue;
        }
        ULONGLONG produced = job.produced;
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
            fprintf(feed, "frame seq=%u gen=1 cap=f05 produced=%llu w=640 h=360 stage=graded fmt=RGBA8 path=%s\n",
                    seq, produced, path);
            fflush(feed);
        }
        if (f) {
            fwrite(job.pixels.data(), 1, job.pixels.size(), f);
            fclose(f);
            for (char *p = path; *p; ++p)
                if (*p == '\\') *p = '/';
            fprintf(feed, "frame seq=%u gen=1 cap=f05 produced=%llu w=%u h=%u stage=graded fmt=RGBA8 path=%s\n",
                    seq, produced, job.width, job.height, path);
            fflush(feed);
        }
    }
}

static void snapshot_loop() {
    Capture job;
    for (unsigned i = 0; running && i < 100; ++i) {
        {
            std::lock_guard<std::mutex> lock(capture_mutex);
            if (latest_capture.ok) job = latest_capture;
        }
        if (job.ok) break;
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
    }
    if (job.ok) write_frame("black-check.rgba", job);
    if (profile != "preview" && raw_callback_registered.exchange(false))
        A.obs_remove_raw_video_callback(raw_video_frame, nullptr);
}

static std::thread stats_thread, preview_thread, snapshot_thread;

bool obs_module_load(void) {
    const char *isolated = getenv("YX_F05_ISOLATED");
    if (!isolated || strcmp(isolated, "1")) return false;
    HMODULE core = GetModuleHandleW(L"obs.dll");
    if (!core) return false;
#define RESOLVE(module, n) A.n = reinterpret_cast<decltype(A.n)>(GetProcAddress(module, #n)); if (!A.n) return false;
#define RC(n) RESOLVE(core, n)
    CORE_API(RC)
#undef RC
#undef RESOLVE

    timeBeginPeriod(1);
    LARGE_INTEGER freq;
    QueryPerformanceFrequency(&freq);
    qpc_freq = (double)freq.QuadPart;

    const char *stats_path = getenv("YX_F05_STATS");
    if (!stats_path) return false;
    stats = fopen(stats_path, "w");
    if (!stats) return false;
    fprintf(stats, "kind,t_ms,value_or_total,lagged_frames\n");
    fflush(stats);
    profile = getenv("YX_F05_PROFILE") ? getenv("YX_F05_PROFILE") : "bypass";
    const char *out = getenv("YX_F05_OUT");
    if (!out) return false;
    out_dir = out;
    for (auto &ch : out_dir) if (ch == '\\') ch = '/';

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
        const char *feed_path = getenv("YX_F05_FEED");
        if (!feed_path) return false;
        feed = fopen(feed_path, "a");
        if (!feed) return false;
        fprintf(feed, "bind gen=1 cap=f05\n");
        fflush(feed);
        preview_thread = std::thread(preview_loop);
    }
    struct video_scale_info conversion = {};
    conversion.format = VIDEO_FORMAT_RGBA;
    conversion.width = 640;
    conversion.height = 360;
    conversion.colorspace = VIDEO_CS_709;
    conversion.range = VIDEO_RANGE_FULL;
    A.obs_add_raw_video_callback2(&conversion, 4, raw_video_frame, nullptr);
    raw_callback_registered = true;
    snapshot_thread = std::thread(snapshot_loop);
    stats_thread = std::thread(stats_loop);
    return true;
}

void obs_module_unload(void) {
    running = false;
    if (raw_callback_registered.exchange(false))
        A.obs_remove_raw_video_callback(raw_video_frame, nullptr);
    if (stats_thread.joinable()) stats_thread.join();
    if (preview_thread.joinable()) preview_thread.join();
    if (snapshot_thread.joinable()) snapshot_thread.join();
    dump_samples();
    if (stats) { fclose(stats); stats = nullptr; }
    if (feed) { fclose(feed); feed = nullptr; }
    timeEndPeriod(1);
}
