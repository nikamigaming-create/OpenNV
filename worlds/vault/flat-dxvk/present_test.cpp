// Exercise the real device and the same private projection path used for films.
// Only synthetic data is read back. No player files or game are needed.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "../../../tools/OpenNV.FlatCapture/frame_sink.hpp"
#include <atomic>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <thread>
#include <vector>
#include <wrl/client.h>

using Microsoft::WRL::ComPtr;

namespace {
// Keep more live texture data than the standard x86 texture mapping budget.
// Every word has its own pattern so a swapped page, pitch or stale view fails.
using Images = std::vector<ComPtr<IDirect3DTexture9>>;

// Mips can start mid-line. Respect the returned pitch and the compressed
// block rows. Touch only application bytes, leaving DXVK's guard intact.
bool checkLevel(IDirect3DTexture9* texture, UINT level, UINT seed, bool write) {
    D3DSURFACE_DESC desc{};
    if (FAILED(texture->GetLevelDesc(level, &desc))) return false;
    const bool blocks = desc.Format == D3DFMT_DXT1 || desc.Format == D3DFMT_DXT5;
    const UINT rows = blocks ? (desc.Height + 3) / 4 : desc.Height;
    const UINT bytes = blocks ? (desc.Width + 3) / 4 * (desc.Format == D3DFMT_DXT1 ? 8 : 16)
                              : desc.Width * (desc.Format == D3DFMT_A8 ? 1 : 4);
    D3DLOCKED_RECT lock{};
    if (FAILED(texture->LockRect(level, &lock, nullptr, write ? 0 : D3DLOCK_READONLY))) return false;
    bool ok = lock.pBits && lock.Pitch >= int(bytes);
    for (UINT y = 0; ok && y < rows; ++y) {
        auto* row = static_cast<BYTE*>(lock.pBits) + y * lock.Pitch;
        for (UINT x = 0; x < bytes; ++x) {
            const auto value = BYTE((seed * 37 + level * 17 + y * 3 + x) ^ (x >> 5) ^ (y >> 6));
            if (write) row[x] = value;
            else if (row[x] != value) { ok = false; break; }
        }
    }
    return SUCCEEDED(texture->UnlockRect(level)) && ok;
}

bool mixed(IDirect3DDevice9* dev) {
    struct Shape { UINT width, height, levels; D3DFORMAT format; };
    constexpr Shape shapes[] = {
        {1, 1, 1, D3DFMT_A8}, {31, 17, 0, D3DFMT_A8}, {127, 129, 1, D3DFMT_A8R8G8B8},
        {128, 128, 1, D3DFMT_A8R8G8B8}, {129, 127, 0, D3DFMT_A8R8G8B8},
        {256, 128, 0, D3DFMT_DXT1}, {516, 260, 0, D3DFMT_DXT5},
        {1024, 1024, 0, D3DFMT_DXT1}, {1024, 512, 0, D3DFMT_DXT5},
        {2048, 2048, 1, D3DFMT_A8R8G8B8}
    };
    constexpr UINT count = sizeof shapes / sizeof shapes[0];
    Images images(count);
    for (UINT round = 0; round < 2; ++round) {
        for (UINT i = round; i < count; i += round ? 2 : 1) {
            const auto& s = shapes[i];
            if (FAILED(dev->CreateTexture(s.width, s.height, s.levels, 0, s.format, D3DPOOL_MANAGED,
                                           images[i].ReleaseAndGetAddressOf(), nullptr))) return false;
            for (UINT level = 0; level < images[i]->GetLevelCount(); ++level)
                if (!checkLevel(images[i].Get(), level, i + 100 * round, true)) return false;
        }
        for (UINT n = count; n; --n) {
            const auto i = n - 1;
            for (UINT level = images[i]->GetLevelCount(); level; --level)
                if (!checkLevel(images[i].Get(), level - 1, i + 100 * round * (i % 2), false)) return false;
        }
        if (!round) for (UINT i = 1; i < count; i += 2) images[i].Reset();
    }
    return true;
}

bool verifyImages(IDirect3DDevice9* dev, Images& images, bool initialize) {
    constexpr UINT side = 1024;
    for (UINT i = 0; i < images.size(); ++i) {
        auto& texture = images[i];
        if (initialize && FAILED(dev->CreateTexture(side, side, 1, 0, D3DFMT_A8R8G8B8, D3DPOOL_MANAGED,
                                                     texture.GetAddressOf(), nullptr))) return false;
        D3DLOCKED_RECT lock{};
        if (FAILED(texture->LockRect(0, &lock, nullptr, initialize ? 0 : D3DLOCK_READONLY))) return false;
        bool exact = lock.pBits && lock.Pitch >= int(side * 4) && !(uintptr_t(lock.pBits) & 3);
        for (UINT y = 0; y < side && exact; ++y) {
            auto* row = reinterpret_cast<DWORD*>(static_cast<BYTE*>(lock.pBits) + y * lock.Pitch);
            for (UINT x = 0; x < side; ++x) {
                const DWORD expected = 0xb25cdd71u ^ ((i * side + y) * side + x);
                if (initialize) row[x] = expected;
                else if (row[x] != expected) { exact = false; break; }
            }
        }
        if (FAILED(texture->UnlockRect(0)) || !exact) return false;
        texture->PreLoad();
    }
    return true;
}

bool managed(IDirect3DDevice9* dev) {
    ComPtr<IDirect3DTexture9> texture;
    if (FAILED(dev->CreateTexture(64, 64, 1, 0, D3DFMT_A8R8G8B8, D3DPOOL_MANAGED,
                                  texture.GetAddressOf(), nullptr))) return false;
    D3DSURFACE_DESC desc{};
    if (FAILED(texture->GetLevelDesc(0, &desc)) || desc.Pool != D3DPOOL_MANAGED || desc.Usage != 0) return false;
    D3DLOCKED_RECT lock{};
    if (FAILED(texture->LockRect(0, &lock, nullptr, 0))) return false;
    for (UINT y = 0; y < 64; ++y)
        std::memset(static_cast<BYTE*>(lock.pBits) + y * lock.Pitch, 0x38, 64 * 4);
    if (FAILED(texture->UnlockRect(0))) return false;
    ComPtr<IDirect3DVertexBuffer9> vertices;
    if (FAILED(dev->CreateVertexBuffer(256, D3DUSAGE_WRITEONLY, 0, D3DPOOL_MANAGED,
                                       vertices.GetAddressOf(), nullptr))) return false;
    D3DVERTEXBUFFER_DESC buffer{};
    void* data = nullptr;
    if (FAILED(vertices->GetDesc(&buffer)) || buffer.Pool != D3DPOOL_MANAGED
        || buffer.Usage != D3DUSAGE_WRITEONLY || FAILED(vertices->Lock(0, 256, &data, 0))) return false;
    std::memset(data, 0x62, 256);
    return SUCCEEDED(vertices->Unlock());
}

bool pixels(IDirect3DDevice9* dev, const D3DPRESENT_PARAMETERS& pp, DWORD color) {
    ComPtr<IDirect3DSurface9> back, surface;
    if (FAILED(dev->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, back.GetAddressOf())) ||
        FAILED(dev->CreateOffscreenPlainSurface(pp.BackBufferWidth, pp.BackBufferHeight,
              pp.BackBufferFormat, D3DPOOL_SYSTEMMEM, surface.GetAddressOf(), nullptr)) ||
        FAILED(dev->GetRenderTargetData(back.Get(), surface.Get()))) return false;
    D3DLOCKED_RECT lock{};
    if (FAILED(surface->LockRect(&lock, nullptr, D3DLOCK_READONLY))) return false;
    bool exact = lock.pBits && lock.Pitch >= int(pp.BackBufferWidth * sizeof(DWORD));
    for (UINT y = 0; y < pp.BackBufferHeight && exact; ++y) {
        const auto* line = reinterpret_cast<const DWORD*>(static_cast<const BYTE*>(lock.pBits) + y * lock.Pitch);
        for (UINT x = 0; x < pp.BackBufferWidth; ++x)
            if ((line[x] ^ color) & 0xffffff) { exact = false; break; }
    }
    return SUCCEEDED(surface->UnlockRect()) && exact;
}

// CPU remapping alone cannot tell us whether an upload used the right
// texture, subresource or pitch. Sample a known texel across the entire
// backbuffer and check all RGB bytes. Include distant slots after Reset.
bool sampleImages(IDirect3DDevice9* dev, const D3DPRESENT_PARAMETERS& pp, const Images& images) {
    struct Vertex { float x, y, z, rhw, u, v; };
    static_assert(sizeof(Vertex) == 24);
    if (FAILED(dev->SetFVF(D3DFVF_XYZRHW | D3DFVF_TEX1)) ||
        FAILED(dev->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE)) ||
        FAILED(dev->SetRenderState(D3DRS_ZENABLE, FALSE)) ||
        FAILED(dev->SetRenderState(D3DRS_LIGHTING, FALSE)) ||
        FAILED(dev->SetTextureStageState(0, D3DTSS_COLOROP, D3DTOP_SELECTARG1)) ||
        FAILED(dev->SetTextureStageState(0, D3DTSS_COLORARG1, D3DTA_TEXTURE)) ||
        FAILED(dev->SetTextureStageState(0, D3DTSS_ALPHAOP, D3DTOP_DISABLE)) ||
        FAILED(dev->SetSamplerState(0, D3DSAMP_MINFILTER, D3DTEXF_POINT)) ||
        FAILED(dev->SetSamplerState(0, D3DSAMP_MAGFILTER, D3DTEXF_POINT))) return false;
    struct Texel { UINT image, x, y; };
    const Texel probes[] = {{0, 0, 0}, {UINT(images.size() / 2), 317, 743},
                            {UINT(images.size() - 1), 1023, 1023}};
    const float w = float(pp.BackBufferWidth) - .5f, h = float(pp.BackBufferHeight) - .5f;
    for (const auto& p : probes) {
        const float u = (float(p.x) + .5f) / 1024.f, v = (float(p.y) + .5f) / 1024.f;
        const Vertex strip[] = {{-.5f, -.5f, 0, 1, u, v}, {w, -.5f, 0, 1, u, v},
                                {-.5f, h, 0, 1, u, v}, {w, h, 0, 1, u, v}};
        if (FAILED(dev->SetTexture(0, images[p.image].Get())) || FAILED(dev->BeginScene())) return false;
        const auto draw = dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, strip, sizeof(Vertex));
        const DWORD expected = 0xb25cdd71u ^ ((p.image * 1024 + p.y) * 1024 + p.x);
        if (FAILED(dev->EndScene()) || FAILED(draw) || !pixels(dev, pp, expected)) return false;
    }
    return SUCCEEDED(dev->SetTexture(0, nullptr));
}

// Only this private, 32-bit synthetic device process is affected. Reserve
// address ranges without committing any pages. Hold each successful lock
// while asking for another, so eviction must respect all live pointers.
// Once no full view fits, release the reservations and retry the same lock.
bool checkAddressPressure(const Images& images) {
    void* ranges[1024] = {};
    D3DLOCKED_RECT locks[40] = {};
    UINT count = 0, held = 0;
    if (images.size() != _countof(locks)) return false;
    while (count < _countof(ranges)) {
        void* ptr = VirtualAlloc(nullptr, 4u << 20, MEM_RESERVE, PAGE_NOACCESS);
        if (!ptr) break;
        ranges[count++] = ptr;
    }
    HRESULT status = S_OK;
    while (held < images.size()) {
        status = images[held]->LockRect(0, &locks[held], nullptr, D3DLOCK_READONLY);
        if (FAILED(status)) break;
        ++held;
    }
    bool ok = held && status == E_OUTOFMEMORY;
    while (count) if (!VirtualFree(ranges[--count], 0, MEM_RELEASE)) ok = false;
    if (ok) {
        if (SUCCEEDED(images[held]->LockRect(0, &locks[held], nullptr, D3DLOCK_READONLY))) ++held;
        else ok = false;
    }
    while (held) {
        --held;
        const auto* first = static_cast<const DWORD*>(locks[held].pBits);
        if (!first || *first != (0xb25cdd71u ^ (held << 20))) ok = false;
        if (FAILED(images[held]->UnlockRect(0))) ok = false;
    }
    return ok;
}

int run(HWND window, UINT count) {
    ComPtr<IDirect3D9> api;
    api.Attach(Direct3DCreate9(D3D_SDK_VERSION));
    if (!api) return 2;
    ComPtr<IDirect3DDevice9> device;
    Images images(count);
    unsigned total = 0;
    for (unsigned pass = 0; pass < 3; ++pass) {
        D3DPRESENT_PARAMETERS pp{};
        pp.BackBufferWidth = pass == 1 ? 800 : 640;
        pp.BackBufferHeight = pass == 1 ? 450 : 360;
        pp.BackBufferFormat = D3DFMT_X8R8G8B8;
        pp.BackBufferCount = 1;
        pp.Windowed = TRUE;
        pp.hDeviceWindow = window;
        pp.PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
        pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
        if (!pass) {
            if (FAILED(api->CreateDevice(0, D3DDEVTYPE_HAL, window, D3DCREATE_HARDWARE_VERTEXPROCESSING
                                        | D3DCREATE_MULTITHREADED, &pp, device.GetAddressOf()))) return 3;
        } else if (FAILED(device->Reset(&pp))) return 4;
        if (!pass && !mixed(device.Get())) return 9;
        if (!verifyImages(device.Get(), images, !pass)) return 7;
        if (!pass && count == 40 && !checkAddressPressure(images)) return 11;
        if (!sampleImages(device.Get(), pp, images)) return 12;
        std::atomic<bool> running{true};
        bool ok = true, resources = true;
        unsigned loads = 0;
        std::thread loader([&] {
            while (running.load() && (resources = managed(device.Get()))) {
                ++loads;
                Sleep(1);
            }
        });
        for (unsigned i = 0; i < 90 && ok; ++i) {
            MSG msg{};
            while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) DispatchMessageW(&msg);
            const DWORD color = (i & 1) ? 0xff21a543 : 0xffc23581;
            ok = SUCCEEDED(device->Clear(0, nullptr, D3DCLEAR_TARGET, color, 1, 0))
                && (i % 9 || pixels(device.Get(), pp, color))
                && SUCCEEDED(device->Present(nullptr, nullptr, nullptr, nullptr));
        }
        running.store(false);
        loader.join();
        if (!resources || !loads) return 5;
        if (!ok) return 6;
        total += loads;
    }
    std::printf("270 presents, 2 resets, 30 clear and 9 textured readbacks, %u MiB verified twice, %u managed texture/buffer pairs\n",
                count * 4, total);
    return 0;
}
}

int main(int argc, char** argv) {
    static_assert(sizeof(void*) == 4);
    const DWORD pixel = 0xA1B2C3D4u;
    const BYTE bgra[] = {0xD4, 0xC3, 0xB2, 0xA1};
    if (std::memcmp(&pixel, bgra, sizeof pixel)) return 10;
    if (argc > 2 || (argc == 2 && std::strcmp(argv[1], "--large"))) return 8;
    std::wstring desktop;
    if (!projection::privateDesktop(desktop)) return 1;
    HWND window = CreateWindowW(L"STATIC", L"Private graphics check", WS_POPUP | WS_VISIBLE,
                                0, 0, 800, 450, nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!window) return 1;
    const int result = run(window, argc == 2 ? 1056 : 40);
    DestroyWindow(window);
    return result;
}
