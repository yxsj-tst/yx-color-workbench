// S4P cross-process DXGI shared-texture producer (OBS stand-in). No OBS link.
// Creates shared D3D11 texture (NT handle preferred), publishes CWBP header
// into Local\YXColorWorkbenchPreview-v1, holds alive until --seconds elapse.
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
constexpr uint32_t kMagic = 0x43574250u;  // CWBP
constexpr uint32_t kFormatBgra8 = 2;

void fail(const char *msg, HRESULT hr = S_OK) {
    if (FAILED(hr))
        fprintf(stderr, "error=%s hr=0x%08lx\n", msg, (unsigned long)hr);
    else
        fprintf(stderr, "error=%s\n", msg);
    exit(2);
}

uint64_t make_token() {
    LARGE_INTEGER qpc = {};
    QueryPerformanceCounter(&qpc);
    uint64_t t = ((uint64_t)GetCurrentProcessId() << 32) ^ (uint64_t)GetTickCount64() ^
                 (uint64_t)qpc.QuadPart ^ 0x9e3779b97f4a7c15ULL;
    return t ? t : 1;
}

void write_u32(uint8_t *p, uint32_t v) { memcpy(p, &v, 4); }
void write_u64(uint8_t *p, uint64_t v) { memcpy(p, &v, 8); }

}  // namespace

int main(int argc, char **argv) {
    unsigned width = 64, height = 36, seconds = 8;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--width" && i + 1 < argc) width = (unsigned)atoi(argv[++i]);
        else if (a == "--height" && i + 1 < argc) height = (unsigned)atoi(argv[++i]);
        else if (a == "--seconds" && i + 1 < argc) seconds = (unsigned)atoi(argv[++i]);
        else fail("usage: s4p_crossproc_dxgi_producer [--width N] [--height N] [--seconds N]");
    }
    if (width < 2 || height < 2) fail("bad geometry");

    ID3D11Device *device = nullptr;
    ID3D11DeviceContext *ctx = nullptr;
    D3D_FEATURE_LEVEL level = D3D_FEATURE_LEVEL_11_0;
    HRESULT hr = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0, nullptr, 0,
                                   D3D11_SDK_VERSION, &device, &level, &ctx);
    if (FAILED(hr)) fail("D3D11CreateDevice", hr);

    std::vector<uint8_t> src((size_t)width * height * 4);
    for (unsigned y = 0; y < height; ++y) {
        for (unsigned x = 0; x < width; ++x) {
            size_t i = ((size_t)y * width + x) * 4;
            src[i + 0] = (uint8_t)(x * 255 / (width - 1));
            src[i + 1] = (uint8_t)(y * 255 / (height - 1));
            src[i + 2] = 32;
            src[i + 3] = 255;
        }
    }
    src[0] = 9;
    src[1] = 8;
    src[2] = 7;
    src[3] = 255;

    D3D11_TEXTURE2D_DESC shared_desc = {};
    shared_desc.Width = width;
    shared_desc.Height = height;
    shared_desc.MipLevels = 1;
    shared_desc.ArraySize = 1;
    shared_desc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
    shared_desc.SampleDesc.Count = 1;
    shared_desc.Usage = D3D11_USAGE_DEFAULT;
    shared_desc.BindFlags = D3D11_BIND_SHADER_RESOURCE | D3D11_BIND_RENDER_TARGET;
    // Prefer NT shared handle for cross-process on modern Windows/NVIDIA.
    shared_desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED | D3D11_RESOURCE_MISC_SHARED_NTHANDLE;
    ID3D11Texture2D *shared_tex = nullptr;
    hr = device->CreateTexture2D(&shared_desc, nullptr, &shared_tex);
    bool nt_handle = true;
    if (FAILED(hr)) {
        shared_desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED;
        nt_handle = false;
        hr = device->CreateTexture2D(&shared_desc, nullptr, &shared_tex);
        if (FAILED(hr)) fail("CreateTexture2D shared", hr);
    }

    D3D11_TEXTURE2D_DESC upload_desc = shared_desc;
    upload_desc.Usage = D3D11_USAGE_STAGING;
    upload_desc.BindFlags = 0;
    upload_desc.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE;
    upload_desc.MiscFlags = 0;
    ID3D11Texture2D *upload = nullptr;
    hr = device->CreateTexture2D(&upload_desc, nullptr, &upload);
    if (FAILED(hr)) fail("CreateTexture2D upload", hr);
    D3D11_MAPPED_SUBRESOURCE map_up = {};
    hr = ctx->Map(upload, 0, D3D11_MAP_WRITE, 0, &map_up);
    if (FAILED(hr)) fail("Map upload", hr);
    for (unsigned y = 0; y < height; ++y)
        memcpy((uint8_t *)map_up.pData + (size_t)y * map_up.RowPitch,
               src.data() + (size_t)y * width * 4, (size_t)width * 4);
    ctx->Unmap(upload, 0);
    ctx->CopyResource(shared_tex, upload);
    ctx->Flush();

    HANDLE shared = nullptr;
    if (nt_handle) {
        IDXGIResource1 *dxgi1 = nullptr;
        hr = shared_tex->QueryInterface(__uuidof(IDXGIResource1), (void **)&dxgi1);
        if (FAILED(hr)) fail("QueryInterface IDXGIResource1", hr);
        hr = dxgi1->CreateSharedHandle(nullptr, DXGI_SHARED_RESOURCE_READ | DXGI_SHARED_RESOURCE_WRITE,
                                       nullptr, &shared);
        dxgi1->Release();
        if (FAILED(hr) || !shared) fail("CreateSharedHandle", hr);
    } else {
        IDXGIResource *dxgi = nullptr;
        hr = shared_tex->QueryInterface(__uuidof(IDXGIResource), (void **)&dxgi);
        if (FAILED(hr)) fail("QueryInterface IDXGIResource", hr);
        hr = dxgi->GetSharedHandle(&shared);
        dxgi->Release();
        if (FAILED(hr) || !shared) fail("GetSharedHandle", hr);
    }

    // Sanity: open+stage in-process before publishing.
    ID3D11Texture2D *self_open = nullptr;
    if (nt_handle) {
        ID3D11Device1 *dev1 = nullptr;
        hr = device->QueryInterface(__uuidof(ID3D11Device1), (void **)&dev1);
        if (FAILED(hr)) fail("QueryInterface ID3D11Device1", hr);
        hr = dev1->OpenSharedResource1(shared, __uuidof(ID3D11Texture2D), (void **)&self_open);
        dev1->Release();
    } else {
        hr = device->OpenSharedResource(shared, __uuidof(ID3D11Texture2D), (void **)&self_open);
    }
    if (FAILED(hr)) fail("self OpenSharedResource", hr);
    D3D11_TEXTURE2D_DESC staging_desc = shared_desc;
    staging_desc.Usage = D3D11_USAGE_STAGING;
    staging_desc.BindFlags = 0;
    staging_desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    staging_desc.MiscFlags = 0;
    ID3D11Texture2D *staging = nullptr;
    hr = device->CreateTexture2D(&staging_desc, nullptr, &staging);
    if (FAILED(hr)) fail("CreateTexture2D self staging", hr);
    ctx->CopyResource(staging, self_open);
    ctx->Flush();
    D3D11_MAPPED_SUBRESOURCE map_self = {};
    hr = ctx->Map(staging, 0, D3D11_MAP_READ, 0, &map_self);
    if (FAILED(hr)) fail("Map self staging", hr);
    uint8_t *pix = (uint8_t *)map_self.pData;
    bool self_ok = pix[0] == 9 && pix[1] == 8 && pix[2] == 7 && pix[3] == 255;
    ctx->Unmap(staging, 0);
    staging->Release();
    self_open->Release();
    if (!self_ok) fail("self roundtrip marker mismatch");

    uint8_t header[kHeaderSize] = {};
    write_u32(header + 0, kMagic);
    write_u32(header + 4, 1);            // version
    write_u32(header + 8, kHeaderSize);  // header_size
    // docs/113: flags only bit0=producer_alive; short_edge 0 = no downsample intent.
    write_u32(header + 12, 1);  // FLAG_PRODUCER_ALIVE
    write_u32(header + 16, GetCurrentProcessId());
    write_u32(header + 20, 0);  // short_edge
    write_u32(header + 24, width);
    write_u32(header + 28, height);
    write_u32(header + 32, kFormatBgra8);
    write_u32(header + 36, 1);  // frame_seq
    write_u64(header + 40, make_token());
    write_u64(header + 48, GetTickCount64());
    write_u32(header + 88, 0);  // stage raw
    write_u64(header + 96, (uint64_t)(uintptr_t)shared);  // gpu_handle_key
    // sync_state: 2=ready; bit8 marks NT CreateSharedHandle (not a flags bit).
    write_u64(header + 104, nt_handle ? (2ull | (1ull << 8)) : 2ull);

    HANDLE map = CreateFileMappingA(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0,
                                    kHeaderSize, kMapping);
    if (!map) fail("CreateFileMapping");
    void *view = MapViewOfFile(map, FILE_MAP_ALL_ACCESS, 0, 0, kHeaderSize);
    if (!view) fail("MapViewOfFile");
    memcpy(view, header, kHeaderSize);
    FlushViewOfFile(view, kHeaderSize);

    printf("status=publishing mapping=%s handle=%llu nt=%d width=%u height=%u seconds=%u\n",
           kMapping, (unsigned long long)(uintptr_t)shared, nt_handle ? 1 : 0, width, height,
           seconds);
    fflush(stdout);
    Sleep(seconds * 1000);

    UnmapViewOfFile(view);
    CloseHandle(map);
    if (nt_handle && shared) CloseHandle(shared);
    upload->Release();
    shared_tex->Release();
    ctx->Release();
    device->Release();
    printf("status=done\n");
    return 0;
}
