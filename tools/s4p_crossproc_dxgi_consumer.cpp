// S4P cross-process DXGI consumer: open CWBP mapping + OpenSharedResource(+1) + stage BGRA8.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11_1.h>
#include <dxgi1_2.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#pragma comment(lib, "d3d11.lib")
#pragma comment(lib, "dxgi.lib")

namespace {

const char *kMapping = "Local\\YXColorWorkbenchPreview-v1";
constexpr DWORD kHeaderSize = 128;
constexpr uint32_t kMagic = 0x43574250u;

void fail(const char *msg, HRESULT hr = S_OK) {
    if (FAILED(hr))
        fprintf(stderr, "error=%s hr=0x%08lx\n", msg, (unsigned long)hr);
    else
        fprintf(stderr, "error=%s\n", msg);
    exit(2);
}

uint32_t read_u32(const uint8_t *p) {
    uint32_t v;
    memcpy(&v, p, 4);
    return v;
}
uint64_t read_u64(const uint8_t *p) {
    uint64_t v;
    memcpy(&v, p, 8);
    return v;
}

std::string json_escape(const std::string &s) {
    std::string out;
    for (char c : s) {
        if (c == '\\' || c == '"') out.push_back('\\');
        out.push_back(c);
    }
    return out;
}

}  // namespace

int main(int argc, char **argv) {
    std::string out_dir = ".";
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--out" && i + 1 < argc) out_dir = argv[++i];
        else fail("usage: s4p_crossproc_dxgi_consumer --out DIR");
    }
    CreateDirectoryA(out_dir.c_str(), nullptr);

    HANDLE map = OpenFileMappingA(FILE_MAP_READ, FALSE, kMapping);
    if (!map) fail("OpenFileMapping (is producer running?)");
    void *view = MapViewOfFile(map, FILE_MAP_READ, 0, 0, kHeaderSize);
    if (!view) fail("MapViewOfFile");
    uint8_t header[kHeaderSize];
    memcpy(header, view, kHeaderSize);
    UnmapViewOfFile(view);
    CloseHandle(map);

    if (read_u32(header + 0) != kMagic) fail("bad magic");
    if (read_u32(header + 4) != 1) fail("bad version");
    if (read_u32(header + 8) != kHeaderSize) fail("bad header_size");
    uint32_t flags = read_u32(header + 12);
    uint32_t producer_pid = read_u32(header + 16);
    uint32_t short_edge = read_u32(header + 20);
    uint32_t width = read_u32(header + 24);
    uint32_t height = read_u32(header + 28);
    uint32_t format = read_u32(header + 32);
    uint64_t token = read_u64(header + 40);
    uint64_t handle_key = read_u64(header + 96);
    uint64_t sync_state = read_u64(header + 104);
    if (!width || !height || !handle_key) fail("missing geometry/handle");
    if (format != 2) fail("unsupported format_code");
    if ((flags & ~1u) != 0) fail("unknown flags set");
    if (short_edge != 0) fail("short_edge must be 0 for probe publishes");
    // Prefer NT path when sync_state bit8 set; else try legacy then NT fallback.
    bool prefer_nt = (sync_state & (1ull << 8)) != 0;

    ID3D11Device *device = nullptr;
    ID3D11DeviceContext *ctx = nullptr;
    D3D_FEATURE_LEVEL level = D3D_FEATURE_LEVEL_11_0;
    HRESULT hr = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0, nullptr, 0,
                                   D3D11_SDK_VERSION, &device, &level, &ctx);
    if (FAILED(hr)) fail("D3D11CreateDevice", hr);

    HANDLE remote = (HANDLE)(uintptr_t)handle_key;
    HANDLE dup = nullptr;
    ID3D11Texture2D *opened = nullptr;
    bool nt_handle = false;

    auto try_nt = [&]() -> bool {
        if (!producer_pid) return false;
        HANDLE proc = OpenProcess(PROCESS_DUP_HANDLE, FALSE, producer_pid);
        if (!proc) return false;
        HANDLE local = nullptr;
        BOOL ok = DuplicateHandle(proc, remote, GetCurrentProcess(), &local, 0, FALSE,
                                  DUPLICATE_SAME_ACCESS);
        CloseHandle(proc);
        if (!ok || !local) return false;
        ID3D11Device1 *dev1 = nullptr;
        if (FAILED(device->QueryInterface(__uuidof(ID3D11Device1), (void **)&dev1))) {
            CloseHandle(local);
            return false;
        }
        HRESULT open_hr =
            dev1->OpenSharedResource1(local, __uuidof(ID3D11Texture2D), (void **)&opened);
        dev1->Release();
        if (FAILED(open_hr) || !opened) {
            CloseHandle(local);
            return false;
        }
        dup = local;
        nt_handle = true;
        return true;
    };

    auto try_legacy = [&]() -> bool {
        HRESULT open_hr =
            device->OpenSharedResource(remote, __uuidof(ID3D11Texture2D), (void **)&opened);
        return SUCCEEDED(open_hr) && opened != nullptr;
    };

    bool opened_ok = prefer_nt ? (try_nt() || try_legacy()) : (try_legacy() || try_nt());
    if (!opened_ok) fail("OpenSharedResource/OpenSharedResource1");

    D3D11_TEXTURE2D_DESC desc = {};
    opened->GetDesc(&desc);
    D3D11_TEXTURE2D_DESC staging_desc = desc;
    staging_desc.Usage = D3D11_USAGE_STAGING;
    staging_desc.BindFlags = 0;
    staging_desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    staging_desc.MiscFlags = 0;
    ID3D11Texture2D *staging = nullptr;
    hr = device->CreateTexture2D(&staging_desc, nullptr, &staging);
    if (FAILED(hr)) fail("CreateTexture2D staging", hr);
    ctx->CopyResource(staging, opened);
    ctx->Flush();

    D3D11_MAPPED_SUBRESOURCE maptex = {};
    hr = ctx->Map(staging, 0, D3D11_MAP_READ, 0, &maptex);
    if (FAILED(hr)) fail("Map", hr);
    std::vector<uint8_t> dst((size_t)width * height * 4);
    for (uint32_t y = 0; y < height; ++y)
        memcpy(dst.data() + (size_t)y * width * 4,
               (uint8_t *)maptex.pData + (size_t)y * maptex.RowPitch, (size_t)width * 4);
    ctx->Unmap(staging, 0);

    // Stand-in producer paints 9/8/7/255 at (0,0). OBS scene pixels usually do not.
    // status=pass once OpenSharedResource staged pixels; marker_ok is stand-in only.
    bool marker = dst.size() >= 4 && dst[0] == 9 && dst[1] == 8 && dst[2] == 7 && dst[3] == 255;
    bool pixels_ok = !dst.empty();
    std::string raw_path = out_dir + "/s4p-crossproc.bgra8";
    std::string json_path = out_dir + "/s4p-crossproc.json";
    FILE *raw = fopen(raw_path.c_str(), "wb");
    if (!raw) fail("open raw");
    fwrite(dst.data(), 1, dst.size(), raw);
    fclose(raw);

    char adapter[256] = "unknown";
    IDXGIDevice *dxgi_dev = nullptr;
    if (SUCCEEDED(device->QueryInterface(__uuidof(IDXGIDevice), (void **)&dxgi_dev))) {
        IDXGIAdapter *ad = nullptr;
        if (SUCCEEDED(dxgi_dev->GetAdapter(&ad))) {
            DXGI_ADAPTER_DESC adesc = {};
            if (SUCCEEDED(ad->GetDesc(&adesc)))
                WideCharToMultiByte(CP_UTF8, 0, adesc.Description, -1, adapter, sizeof(adapter),
                                    nullptr, nullptr);
            ad->Release();
        }
        dxgi_dev->Release();
    }

    FILE *js = fopen(json_path.c_str(), "wb");
    if (!js) fail("open json");
    fprintf(js,
            "{\"schema\":\"yx-cwb.s4p.crossproc.v1\",\"status\":\"%s\","
            "\"width\":%u,\"height\":%u,\"format\":\"BGRA8_UNORM\","
            "\"session_token\":%llu,\"gpu_handle_key\":%llu,\"bytes\":%zu,"
            "\"marker_ok\":%s,\"nt_handle\":%s,\"adapter\":\"%s\",\"obs_producer\":false,"
            "\"claim\":\"crossproc_dxgi_shared_handle\"}\n",
            pixels_ok ? "pass" : "fail", width, height, (unsigned long long)token,
            (unsigned long long)handle_key, dst.size(), marker ? "true" : "false",
            nt_handle ? "true" : "false", json_escape(adapter).c_str());
    fclose(js);

    staging->Release();
    opened->Release();
    if (dup) CloseHandle(dup);
    ctx->Release();
    device->Release();
    printf("status=%s marker=%d nt=%d adapter=%s raw=%s json=%s\n", pixels_ok ? "pass" : "fail",
           marker ? 1 : 0, nt_handle ? 1 : 0, adapter, raw_path.c_str(), json_path.c_str());
    return pixels_ok ? 0 : 1;
}
