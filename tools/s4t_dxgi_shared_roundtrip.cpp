// S4T local DXGI shared-texture roundtrip (same process). No OBS.
// Creates a D3D11 shared texture, opens it via shared handle, stages to CPU,
// writes BGRA8 raw + JSON summary. Isolated probe only.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <dxgi.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#pragma comment(lib, "d3d11.lib")
#pragma comment(lib, "dxgi.lib")

namespace {

void fail(const char *msg, HRESULT hr = S_OK) {
    if (FAILED(hr))
        fprintf(stderr, "error=%s hr=0x%08lx\n", msg, (unsigned long)hr);
    else
        fprintf(stderr, "error=%s\n", msg);
    exit(2);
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
    unsigned width = 64;
    unsigned height = 36;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--out" && i + 1 < argc) out_dir = argv[++i];
        else if (a == "--width" && i + 1 < argc) width = (unsigned)atoi(argv[++i]);
        else if (a == "--height" && i + 1 < argc) height = (unsigned)atoi(argv[++i]);
        else fail("usage: s4t_dxgi_shared_roundtrip --out DIR [--width N] [--height N]");
    }
    if (width < 2 || height < 2 || width > 3840 || height > 2160) fail("bad geometry");

    CreateDirectoryA(out_dir.c_str(), nullptr);

    ID3D11Device *device = nullptr;
    ID3D11DeviceContext *ctx = nullptr;
    D3D_FEATURE_LEVEL level = D3D_FEATURE_LEVEL_11_0;
    HRESULT hr = D3D11CreateDevice(
        nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0, nullptr, 0,
        D3D11_SDK_VERSION, &device, &level, &ctx);
    if (FAILED(hr)) fail("D3D11CreateDevice", hr);

    std::vector<uint8_t> src((size_t)width * height * 4);
    for (unsigned y = 0; y < height; ++y) {
        for (unsigned x = 0; x < width; ++x) {
            size_t i = ((size_t)y * width + x) * 4;
            src[i + 0] = (uint8_t)(x * 255 / (width - 1));   // B
            src[i + 1] = (uint8_t)(y * 255 / (height - 1));  // G
            src[i + 2] = 64;                                 // R
            src[i + 3] = 255;                                // A
        }
    }
    src[0] = 1;
    src[1] = 2;
    src[2] = 3;
    src[3] = 255;

    // Shared DEFAULT texture (no initial data — upload via staging copy).
    D3D11_TEXTURE2D_DESC shared_desc = {};
    shared_desc.Width = width;
    shared_desc.Height = height;
    shared_desc.MipLevels = 1;
    shared_desc.ArraySize = 1;
    shared_desc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
    shared_desc.SampleDesc.Count = 1;
    shared_desc.Usage = D3D11_USAGE_DEFAULT;
    shared_desc.BindFlags = D3D11_BIND_SHADER_RESOURCE | D3D11_BIND_RENDER_TARGET;
    shared_desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED;

    ID3D11Texture2D *shared_tex = nullptr;
    hr = device->CreateTexture2D(&shared_desc, nullptr, &shared_tex);
    if (FAILED(hr)) fail("CreateTexture2D shared", hr);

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
    for (unsigned y = 0; y < height; ++y) {
        memcpy((uint8_t *)map_up.pData + (size_t)y * map_up.RowPitch,
               src.data() + (size_t)y * width * 4,
               (size_t)width * 4);
    }
    ctx->Unmap(upload, 0);
    ctx->CopyResource(shared_tex, upload);

    IDXGIResource *dxgi = nullptr;
    hr = shared_tex->QueryInterface(__uuidof(IDXGIResource), (void **)&dxgi);
    if (FAILED(hr)) fail("QueryInterface IDXGIResource", hr);
    HANDLE shared = nullptr;
    hr = dxgi->GetSharedHandle(&shared);
    dxgi->Release();
    if (FAILED(hr) || !shared) fail("GetSharedHandle", hr);

    ID3D11Texture2D *opened = nullptr;
    hr = device->OpenSharedResource(shared, __uuidof(ID3D11Texture2D), (void **)&opened);
    if (FAILED(hr)) fail("OpenSharedResource", hr);

    D3D11_TEXTURE2D_DESC staging_desc = shared_desc;
    staging_desc.Usage = D3D11_USAGE_STAGING;
    staging_desc.BindFlags = 0;
    staging_desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    staging_desc.MiscFlags = 0;
    ID3D11Texture2D *staging = nullptr;
    hr = device->CreateTexture2D(&staging_desc, nullptr, &staging);
    if (FAILED(hr)) fail("CreateTexture2D staging", hr);
    ctx->CopyResource(staging, opened);

    D3D11_MAPPED_SUBRESOURCE map = {};
    hr = ctx->Map(staging, 0, D3D11_MAP_READ, 0, &map);
    if (FAILED(hr)) fail("Map staging", hr);

    std::vector<uint8_t> dst((size_t)width * height * 4);
    for (unsigned y = 0; y < height; ++y) {
        memcpy(dst.data() + (size_t)y * width * 4,
               (uint8_t *)map.pData + (size_t)y * map.RowPitch,
               (size_t)width * 4);
    }
    ctx->Unmap(staging, 0);

    bool match = dst.size() == src.size() && memcmp(dst.data(), src.data(), src.size()) == 0;
    std::string raw_path = out_dir + "/s4t-dxgi-roundtrip.bgra8";
    std::string json_path = out_dir + "/s4t-dxgi-roundtrip.json";
    FILE *raw = fopen(raw_path.c_str(), "wb");
    if (!raw) fail("open raw");
    if (fwrite(dst.data(), 1, dst.size(), raw) != dst.size()) fail("write raw");
    fclose(raw);

    char adapter[256] = "unknown";
    IDXGIDevice *dxgi_dev = nullptr;
    if (SUCCEEDED(device->QueryInterface(__uuidof(IDXGIDevice), (void **)&dxgi_dev))) {
        IDXGIAdapter *ad = nullptr;
        if (SUCCEEDED(dxgi_dev->GetAdapter(&ad))) {
            DXGI_ADAPTER_DESC adesc = {};
            if (SUCCEEDED(ad->GetDesc(&adesc))) {
                WideCharToMultiByte(CP_UTF8, 0, adesc.Description, -1, adapter, sizeof(adapter),
                                    nullptr, nullptr);
            }
            ad->Release();
        }
        dxgi_dev->Release();
    }

    FILE *js = fopen(json_path.c_str(), "wb");
    if (!js) fail("open json");
    fprintf(js,
            "{\"schema\":\"yx-cwb.s4t.dxgi-roundtrip.v1\",\"status\":\"%s\","
            "\"width\":%u,\"height\":%u,\"format\":\"BGRA8_UNORM\","
            "\"shared_handle\":%llu,\"bytes\":%zu,\"pixel_match\":%s,"
            "\"adapter\":\"%s\",\"obs_producer\":false,\"claim\":\"local_dxgi_same_process\"}\n",
            match ? "pass" : "fail", width, height, (unsigned long long)(uintptr_t)shared,
            dst.size(), match ? "true" : "false", json_escape(adapter).c_str());
    fclose(js);

    staging->Release();
    opened->Release();
    upload->Release();
    shared_tex->Release();
    ctx->Release();
    device->Release();

    printf("status=%s adapter=%s raw=%s json=%s\n", match ? "pass" : "fail", adapter,
           raw_path.c_str(), json_path.c_str());
    return match ? 0 : 1;
}
