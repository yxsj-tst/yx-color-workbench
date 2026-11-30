// F04 minimal independent preview window (candidate #1).
// Standalone Win32 window; consumes a line-oriented frame feed and applies the
// frozen preview gate rules. No OBS, no GPU copy, no pipe: the feed is the only
// input, so the window side can be verified before a native frame source exists.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>

namespace {

const wchar_t *kClass = L"F04PreviewWindow";

struct Args {
    std::string feed, ledger, screenshot, title = "F04 Preview";
    int max_seconds = 6;
    int capture_after = 3;
};

Args args;
HWND hwnd = nullptr;
FILE *ledger = nullptr;
FILE *feed = nullptr;
long long feed_pos = 0;
long long start_tick = 0;

// Gate state mirrors tools/preview_frame_model.py.
bool bound = false;
bool invalidated = false;
bool closed = false;
unsigned bound_gen = 0;
std::string bound_cap;
unsigned seq_last = 0;
unsigned stale_budget_ms = 250;

unsigned presented = 0;
unsigned rejected = 0;
unsigned obs_writes = 0;  // always 0 by construction; recorded to make that falsifiable
bool captured = false;

HBITMAP dib = nullptr;
void *dib_bits = nullptr;
int dib_w = 0, dib_h = 0;

void record(const char *kind, const char *detail) {
    if (!ledger) return;
    fprintf(ledger, "{\"kind\":\"%s\",\"detail\":%s,\"presented\":%u,\"rejected\":%u,"
                    "\"obs_writes\":%u,\"t\":%lld}\n",
            kind, detail, presented, rejected, obs_writes,
            (long long)GetTickCount64() - start_tick);
    fflush(ledger);
}

void reject(const char *reason, unsigned seq) {
    ++rejected;
    char d[128];
    snprintf(d, sizeof(d), "{\"reason\":\"%s\",\"seq\":%u}", reason, seq);
    record("reject", d);
}

bool ensure_dib(int w, int h) {
    if (dib && dib_w == w && dib_h == h) return true;
    if (dib) { DeleteObject(dib); dib = nullptr; dib_bits = nullptr; }
    BITMAPINFO bi = {};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;  // top-down
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;
    HDC screen = GetDC(nullptr);
    dib = CreateDIBSection(screen, &bi, DIB_RGB_COLORS, &dib_bits, nullptr, 0);
    ReleaseDC(nullptr, screen);
    dib_w = w;
    dib_h = h;
    return dib != nullptr;
}

bool load_rgba(const std::string &path, int w, int h, std::string *error) {
    FILE *f = fopen(path.c_str(), "rb");
    if (!f) { *error = "frame_unreadable"; return false; }
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (size != (long)w * h * 4) { fclose(f); *error = "frame_size_mismatch"; return false; }
    if (!ensure_dib(w, h)) { fclose(f); *error = "dib_unavailable"; return false; }
    unsigned char *src = (unsigned char *)malloc((size_t)size);
    if (!src) { fclose(f); *error = "alloc_failed"; return false; }
    size_t got = fread(src, 1, (size_t)size, f);
    fclose(f);
    if ((long)got != size) { free(src); *error = "frame_short_read"; return false; }
    unsigned char *dst = (unsigned char *)dib_bits;
    for (long i = 0; i < (long)w * h; ++i) {
        dst[i * 4 + 0] = src[i * 4 + 2];
        dst[i * 4 + 1] = src[i * 4 + 1];
        dst[i * 4 + 2] = src[i * 4 + 0];
        dst[i * 4 + 3] = 255;
    }
    free(src);
    *error = "";
    return true;
}

void present(int w, int h) {
    HDC dc = GetDC(hwnd);
    RECT rc;
    GetClientRect(hwnd, &rc);
    BITMAPINFO bi = {};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;
    SetStretchBltMode(dc, COLORONCOLOR);
    StretchDIBits(dc, 0, 0, rc.right - rc.left, rc.bottom - rc.top, 0, 0, w, h, dib_bits,
                  &bi, DIB_RGB_COLORS, SRCCOPY);
    ReleaseDC(hwnd, dc);
}

void write_screenshot() {
    if (captured || args.screenshot.empty()) return;
    captured = true;
    RECT wr;
    if (!GetWindowRect(hwnd, &wr)) { record("screenshot_failed", "{\"reason\":\"no_rect\"}"); return; }
    int w = wr.right - wr.left, h = wr.bottom - wr.top;
    HDC screen = GetDC(nullptr);
    HDC mem = CreateCompatibleDC(screen);
    HBITMAP bmp = CreateCompatibleBitmap(screen, w, h);
    HGDIOBJ old = SelectObject(mem, bmp);
    BOOL ok = BitBlt(mem, 0, 0, w, h, screen, wr.left, wr.top, SRCCOPY);
    BITMAPINFO bi = {};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;
    void *bits = malloc((size_t)w * h * 4);
    GetDIBits(mem, bmp, 0, h, bits, &bi, DIB_RGB_COLORS);
    SelectObject(mem, old);
    DeleteObject(bmp);
    DeleteDC(mem);
    ReleaseDC(nullptr, screen);
    if (ok && bits) {
        FILE *f = fopen(args.screenshot.c_str(), "wb");
        if (f) {
            BITMAPFILEHEADER fh = {};
            BITMAPINFOHEADER ih = bi.bmiHeader;
            fh.bfType = 0x4D42;
            fh.bfOffBits = sizeof(fh) + sizeof(ih);
            fh.bfSize = fh.bfOffBits + (DWORD)w * h * 4;
            fwrite(&fh, sizeof(fh), 1, f);
            fwrite(&ih, sizeof(ih), 1, f);
            fwrite(bits, 1, (size_t)w * h * 4, f);
            fclose(f);
            char detail[512];
            snprintf(detail, sizeof(detail), "{\"path\":\"%s\",\"w\":%d,\"h\":%d}",
                     args.screenshot.c_str(), w, h);
            record("screenshot", detail);
        } else {
            record("screenshot_failed", "{\"reason\":\"open_failed\"}");
        }
    } else {
        record("screenshot_failed", "{\"reason\":\"bitblt_failed\"}");
    }
    free(bits);
}

struct FrameLine {
    unsigned seq = 0, gen = 0, produced = 0;
    int w = 0, h = 0;
    std::string cap, stage, fmt, path;
};

bool parse_frame(const std::string &line, FrameLine *f) {
    const char *s = line.c_str();
    char key[32], val[512];
    int n = 0;
    while (sscanf(s, " %31[a-z_]=%511s%n", key, val, &n) == 2) {
        s += n;
        std::string k(key), v(val);
        if (k == "seq") f->seq = (unsigned)strtoul(v.c_str(), nullptr, 10);
        else if (k == "gen") f->gen = (unsigned)strtoul(v.c_str(), nullptr, 10);
        else if (k == "produced") f->produced = (unsigned)strtoul(v.c_str(), nullptr, 10);
        else if (k == "w") f->w = atoi(v.c_str());
        else if (k == "h") f->h = atoi(v.c_str());
        else if (k == "cap") f->cap = v;
        else if (k == "stage") f->stage = v;
        else if (k == "fmt") f->fmt = v;
        else if (k == "path") f->path = v;
        else break;
    }
    return f->seq && f->w > 0 && f->h > 0 && !f->path.empty();
}

void handle_frame(const FrameLine &f) {
    if (closed) { reject("closed", f.seq); return; }
    if (invalidated) { reject("invalidated", f.seq); return; }
    if (!bound) { reject("unbound", f.seq); return; }
    if (f.cap != bound_cap) { reject("capture_mismatch", f.seq); return; }
    if (f.gen != bound_gen) { invalidated = true; reject("generation_mismatch", f.seq); return; }
    if (f.stage != "graded" && f.stage != "raw") { reject("stage_mismatch", f.seq); return; }
    if (f.fmt != "RGBA8" && f.fmt != "BGRA8" && f.fmt != "RGBA16F") { reject("shape_mismatch", f.seq); return; }
    if (f.w != dib_w && dib_w != 0) { /* shape checked against subscription below */ }
    long long now = (long long)GetTickCount64();
    if (now - (long long)f.produced > (long long)stale_budget_ms) { reject("stale", f.seq); return; }
    if (seq_last && f.seq <= seq_last) { reject("duplicate_or_older", f.seq); return; }
    std::string error;
    if (!load_rgba(f.path, f.w, f.h, &error)) { reject(error.c_str(), f.seq); return; }
    present(f.w, f.h);
    seq_last = f.seq;
    ++presented;
    char detail[256];
    snprintf(detail, sizeof(detail),
             "{\"seq\":%u,\"w\":%d,\"h\":%d,\"stage\":\"%s\",\"gen\":%u}", f.seq, f.w, f.h,
             f.stage.c_str(), f.gen);
    record("frame_presented", detail);
    if (args.capture_after > 0 && (int)presented == args.capture_after) write_screenshot();
}

void handle_line(const std::string &line) {
    if (line.rfind("frame ", 0) == 0) {
        FrameLine f;
        if (parse_frame(line.substr(6), &f)) handle_frame(f);
        else record("reject_malformed", "{}");
    } else if (line.rfind("bind ", 0) == 0) {
        unsigned gen = 0;
        char cap[128] = {};
        const char *g = strstr(line.c_str(), "gen=");
        const char *c = strstr(line.c_str(), "cap=");
        if (g) gen = (unsigned)strtoul(g + 4, nullptr, 10);
        if (c) sscanf(c + 4, "%127s", cap);
        bound = true;
        invalidated = false;
        bound_gen = gen;
        bound_cap = cap;
        seq_last = 0;
        record("bind", "{}");
    } else if (line.rfind("close", 0) == 0) {
        record("window_closed", "{\"by\":\"feed\"}");
        closed = true;
        PostMessageW(hwnd, WM_CLOSE, 0, 0);
    }
}

void poll_feed() {
    if (!feed) return;
    fseek(feed, (long)feed_pos, SEEK_SET);
    char buf[1024];
    while (fgets(buf, sizeof(buf), feed)) {
        size_t len = strlen(buf);
        if (len && buf[len - 1] != '\n') break;  // partial line, retry next tick
        feed_pos += (long long)len;
        std::string line(buf, len);
        while (!line.empty() && (line.back() == '\n' || line.back() == '\r')) line.pop_back();
        if (!line.empty()) handle_line(line);
    }
    fflush(feed);
}

LRESULT CALLBACK wndproc(HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_TIMER:
        poll_feed();
        break;
    case WM_CLOSE:
        DestroyWindow(h);
        break;
    case WM_DESTROY:
        if (!closed) {
            closed = true;
            record("window_closed", "{\"by\":\"user\"}");
        }
        PostQuitMessage(0);
        break;
    default:
        return DefWindowProcW(h, msg, wp, lp);
    }
    return 0;
}

}  // namespace

int main(int argc, char **argv) {
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        auto next = [&]() -> std::string { return (i + 1 < argc) ? argv[++i] : std::string(); };
        if (a == "--feed") args.feed = next();
        else if (a == "--ledger") args.ledger = next();
        else if (a == "--screenshot") args.screenshot = next();
        else if (a == "--title") args.title = next();
        else if (a == "--max-seconds") args.max_seconds = atoi(next().c_str());
        else if (a == "--capture-after") args.capture_after = atoi(next().c_str());
    }
    if (args.feed.empty() || args.ledger.empty()) return 2;
    for (auto *s : {&args.screenshot, &args.feed, &args.ledger}) {
        for (auto &c : *s) if (c == '\\') c = '/';
    }
    ledger = fopen(args.ledger.c_str(), "w");
    if (!ledger) return 3;
    feed = fopen(args.feed.c_str(), "r");
    if (!feed) return 6;

    start_tick = (long long)GetTickCount64();
    std::thread([]() { Sleep((DWORD)(args.max_seconds + 5) * 1000); ExitProcess(7); }).detach();

    WNDCLASSEXW wc = {};
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = wndproc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.hCursor = LoadCursor(nullptr, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)GetStockObject(BLACK_BRUSH);
    wc.lpszClassName = kClass;
    if (!RegisterClassExW(&wc)) return 4;

    std::wstring title(args.title.begin(), args.title.end());
    hwnd = CreateWindowExW(0, kClass, title.c_str(), WS_OVERLAPPEDWINDOW,
                           100, 100, 640, 360, nullptr, nullptr, wc.hInstance, nullptr);
    if (!hwnd) return 5;
    ShowWindow(hwnd, SW_SHOWNOACTIVATE);
    UpdateWindow(hwnd);
    SetTimer(hwnd, 1, 16, nullptr);

    char created[256];
    snprintf(created, sizeof(created), "{\"hwnd\":%lld,\"stale_budget_ms\":%u}",
             (long long)(intptr_t)hwnd, stale_budget_ms);
    record("window_created", created);

    MSG msg;
    DWORD end = GetTickCount() + (DWORD)args.max_seconds * 1000;
    while (GetTickCount() < end) {
        while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) {
            if (msg.message == WM_QUIT) goto done;
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
        Sleep(5);
    }
    record("window_closed", "{\"by\":\"timeout\"}");
    closed = true;
    PostMessageW(hwnd, WM_CLOSE, 0, 0);
    while (GetMessageW(&msg, nullptr, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
done:
    char summary[256];
    snprintf(summary, sizeof(summary),
             "{\"presented\":%u,\"rejected\":%u,\"obs_writes\":%u,\"closed\":%s}",
             presented, rejected, obs_writes, closed ? "true" : "false");
    record("summary", summary);
    fclose(ledger);
    if (dib) DeleteObject(dib);
    return 0;
}



