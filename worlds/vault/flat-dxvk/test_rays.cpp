// The same HDR/depth sequence as the renderer under test, with two
// synthetic overlapping planes. No game files or desktop capture.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "../../../tools/OpenNV.FlatCapture/frame_sink.hpp"
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <wrl/client.h>

using Microsoft::WRL::ComPtr;

namespace {
struct Vertex { float x, y, z, rhw; DWORD colour; };
static_assert(sizeof(Vertex) == 20 && sizeof(void*) == 4);

bool plane(IDirect3DDevice9* dev, unsigned w, unsigned h, float z) {
    const auto x = float(w) - .5f, y = float(h) - .5f;
    constexpr DWORD white = 0x80ffffff;
    const Vertex v[] = {{-.5f,-.5f,z,1,white}, {x,-.5f,z,1,white},
                        {-.5f,y,z,1,white}, {x,y,z,1,white}};
    return SUCCEEDED(dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, v, sizeof(Vertex)));
}

bool check(IDirect3DDevice9* dev, IDirect3DSurface9* target, UINT w, UINT h, bool enabled) {
    ComPtr<IDirect3DSurface9> host;
    if (FAILED(dev->CreateOffscreenPlainSurface(w, h, D3DFMT_A16B16G16R16F,
            D3DPOOL_SYSTEMMEM, host.GetAddressOf(), nullptr))) return false;
    if (FAILED(dev->GetRenderTargetData(target, host.Get()))) return false;
    D3DLOCKED_RECT lock{};
    if (FAILED(host->LockRect(&lock, nullptr, D3DLOCK_READONLY))) return false;
    bool ok = lock.pBits && lock.Pitch >= int(w*8);
    UINT changed = 0, outside = 0, edge = 0;
    uint16_t minimum = 0x3c00;
    for (UINT y = 0; ok && y < h; ++y) {
        auto pixels = reinterpret_cast<const uint16_t*>(static_cast<const BYTE*>(lock.pBits) + y * lock.Pitch);
        for (UINT x = 0; x < w; ++x) {
            const auto p = pixels + 4*x;
            // RGB can only darken, red, green and blue remain identical and
            // 128/255 alpha is preserved. The flat foreground is occluder-free.
            if (p[0] < 0x3400 || p[0] > 0x3c00 || p[0] != p[1] || p[1] != p[2] ||
                    p[3] < 0x3803 || p[3] > 0x3805) {
                std::printf("Unexpected linear pixel %04x %04x %04x %04x\n", p[0],p[1],p[2],p[3]);
                ok = false;
                break;
            }
            if (p[0] < 0x3c00) {
                minimum = std::min(minimum,p[0]);
                ++changed;
                if (x >= w/2 && x < w*3/5) ++edge;
                if (x < w/3 || x >= w*3/4) ++outside;
            }
        }
    }
    ok = SUCCEEDED(host->UnlockRect()) && ok;
    std::printf("%ux%u changed %u near %u outside %u minimum %04x\n", w,h,changed,edge,outside,minimum);
    return ok && !outside && (enabled ? edge > h && minimum < 0x3bf0 : !changed);
}

// Draws for a while at 4K as fast as it can, so that the helper always has
// work in flight. Somebody else stops the helper meanwhile. The pictures have
// to go on, and in the end they have to be the plain ones.
int outlive(HWND window) {
    constexpr UINT w = 3840, h = 2160;
    constexpr DWORD lasts = 12000;
    ComPtr<IDirect3D9> api;
    api.Attach(Direct3DCreate9(D3D_SDK_VERSION));
    if (!api) return 2;
    D3DPRESENT_PARAMETERS pp{};
    pp.BackBufferWidth = w;
    pp.BackBufferHeight = h;
    pp.BackBufferFormat = D3DFMT_X8R8G8B8;
    pp.BackBufferCount = 1;
    pp.Windowed = TRUE;
    pp.hDeviceWindow = window;
    pp.PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
    pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
    ComPtr<IDirect3DDevice9> dev;
    if (FAILED(api->CreateDevice(0, D3DDEVTYPE_HAL, window, D3DCREATE_HARDWARE_VERTEXPROCESSING,
            &pp, dev.GetAddressOf()))) return 3;
    ComPtr<IDirect3DSurface9> hdr, depth, original;
    if (FAILED(dev->GetRenderTarget(0, original.GetAddressOf())) ||
        FAILED(dev->CreateRenderTarget(w,h,D3DFMT_A16B16G16R16F,D3DMULTISAMPLE_NONE,0,FALSE,hdr.GetAddressOf(),nullptr)) ||
        FAILED(dev->CreateDepthStencilSurface(w,h,D3DFMT_D24S8,D3DMULTISAMPLE_NONE,0,FALSE,depth.GetAddressOf(),nullptr)) ||
        FAILED(dev->SetRenderState(D3DRS_LIGHTING,FALSE)) ||
        FAILED(dev->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE)) ||
        FAILED(dev->SetRenderState(D3DRS_ZENABLE,D3DZB_TRUE)) ||
        FAILED(dev->SetFVF(D3DFVF_XYZRHW|D3DFVF_DIFFUSE))) return 5;
    const ULONGLONG began = GetTickCount64();
    ULONGLONG last = began, longest = 0;
    unsigned frames = 0;
    for (bool end = false; !end; ++frames) {
        end = GetTickCount64()-began > lasts;
        if (FAILED(dev->SetRenderTarget(0,hdr.Get())) || FAILED(dev->SetDepthStencilSurface(depth.Get())) ||
            FAILED(dev->BeginScene()) || FAILED(dev->Clear(0,nullptr,7,0,1,0))) return 7;
        for (int i = 0; i != 25; ++i) if (!plane(dev.Get(),w,h,.95f)) return 8;
        if (!plane(dev.Get(),w/2,h,.94f) || FAILED(dev->Clear(0,nullptr,D3DCLEAR_ZBUFFER,0,1,0)) ||
            FAILED(dev->EndScene()) || FAILED(dev->SetDepthStencilSurface(nullptr)) ||
            FAILED(dev->SetRenderTarget(0,original.Get()))) return 9;
        if (!frames && !check(dev.Get(),hdr.Get(),w,h,true)) return 10;
        if (end && !check(dev.Get(),hdr.Get(),w,h,false)) return 12;
        if (FAILED(dev->Present(nullptr,nullptr,nullptr,nullptr))) return 11;
        const ULONGLONG now = GetTickCount64();
        if (frames > 2) longest = std::max(longest,now-last);
        last = now;
    }
    std::printf("outlived the helper, %u frames, longest %llu ms\n",frames,longest);
    return 0;
}

int exercise(HWND window, bool enabled) {
    ComPtr<IDirect3D9> api;
    api.Attach(Direct3DCreate9(D3D_SDK_VERSION));
    if (!api) return 2;
    ComPtr<IDirect3DDevice9> device;
    for (unsigned pass = 0; pass < 3; ++pass) {
        const UINT w = pass == 1 ? 3840 : 960, h = pass == 1 ? 2160 : 540;
        D3DPRESENT_PARAMETERS pp{};
        pp.BackBufferWidth = w;
        pp.BackBufferHeight = h;
        pp.BackBufferFormat = D3DFMT_X8R8G8B8;
        pp.BackBufferCount = 1;
        pp.Windowed = TRUE;
        pp.hDeviceWindow = window;
        pp.PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
        pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
        if (!pass) {
            if (FAILED(api->CreateDevice(0, D3DDEVTYPE_HAL, window, D3DCREATE_HARDWARE_VERTEXPROCESSING,
                    &pp, device.GetAddressOf()))) return 3;
        } else if (FAILED(device->Reset(&pp))) return 4;
        auto dev = device.Get();
        ComPtr<IDirect3DSurface9> hdr, depth, original;
        if (FAILED(dev->GetRenderTarget(0, original.GetAddressOf())) ||
            FAILED(dev->CreateRenderTarget(w,h,D3DFMT_A16B16G16R16F,D3DMULTISAMPLE_NONE,0,FALSE,hdr.GetAddressOf(),nullptr)) ||
            FAILED(dev->CreateDepthStencilSurface(w,h,D3DFMT_D24S8,D3DMULTISAMPLE_NONE,0,FALSE,depth.GetAddressOf(),nullptr))) return 5;
        if (FAILED(dev->SetRenderState(D3DRS_LIGHTING,FALSE)) ||
            FAILED(dev->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE)) ||
            FAILED(dev->SetRenderState(D3DRS_ZENABLE,D3DZB_TRUE)) ||
            FAILED(dev->SetRenderState(D3DRS_ZWRITEENABLE,TRUE)) ||
            FAILED(dev->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL)) ||
            FAILED(dev->SetFVF(D3DFVF_XYZRHW|D3DFVF_DIFFUSE))) return 6;
        for (unsigned frame = 0; frame < 32; ++frame) {
            if (FAILED(dev->SetRenderTarget(0,hdr.Get())) || FAILED(dev->SetDepthStencilSurface(depth.Get())) ||
                FAILED(dev->BeginScene()) || FAILED(dev->Clear(0,nullptr,7,0,1,0))) return 7;
            for (int i = 0; i != 25; ++i) if (!plane(dev,w,h,.95f)) return 8;
            if (!plane(dev,w/2,h,.94f) || FAILED(dev->Clear(0,nullptr,D3DCLEAR_ZBUFFER,0,1,0)) ||
                FAILED(dev->EndScene()) || FAILED(dev->SetDepthStencilSurface(nullptr)) ||
                FAILED(dev->SetRenderTarget(0,original.Get()))) return 9;
            if ((frame == 0 || frame == 31) && !check(dev,hdr.Get(),w,h,enabled)) return 10;
            if (FAILED(dev->Clear(0,nullptr,D3DCLEAR_TARGET,0,1,0)) ||
                    FAILED(dev->Present(nullptr,nullptr,nullptr,nullptr))) return 11;
        }
    }
    std::puts("96 HDR passes, 2 resets, 6 verified readbacks");
    return 0;
}
}

int main(int argc, char** argv) {
    std::wstring desktop;
    if (!projection::privateDesktop(desktop) || argc != 2 ||
        (std::strcmp(argv[1],"on") && std::strcmp(argv[1],"off") && std::strcmp(argv[1],"lost"))) return 1;
    HWND window = CreateWindowW(L"STATIC", L"Private lighting check", WS_POPUP|WS_VISIBLE,
        0,0,960,540,nullptr,nullptr,GetModuleHandleW(nullptr),nullptr);
    if (!window) return 1;
    const int result = std::strcmp(argv[1],"lost") ? exercise(window,!std::strcmp(argv[1],"on")) : outlive(window);
    DestroyWindow(window);
    return result;
}
