// Diagnostic only. Compare the two system runtimes on the inactive
// desktop without a game, camera, wrapper, file capture or input.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "../../../tools/OpenNV.FlatCapture/frame_sink.hpp"
#include <cstdio>

static void check(IDirect3D9* api, HWND window, const char* kind) {
    if (!api) {
        std::printf("%s unavailable\n", kind);
        return;
    }
    std::printf("%s adapters %u\n", kind, api->GetAdapterCount());
    for (UINT i = 0; i < api->GetAdapterCount(); ++i) {
        D3DDISPLAYMODE mode{};
        D3DADAPTER_IDENTIFIER9 id{};
        api->GetAdapterIdentifier(i, 0, &id);
        auto hr = api->GetAdapterDisplayMode(i, &mode);
        std::printf("%s adapter %u %s mode %ux%u format %u result %08lX\n",
                    kind, i, id.Description, mode.Width, mode.Height, unsigned(mode.Format), hr);
        for (auto format : {D3DFMT_X8R8G8B8, D3DFMT_A8R8G8B8, D3DFMT_UNKNOWN}) {
            D3DPRESENT_PARAMETERS p{};
            p.Windowed = TRUE;
            p.hDeviceWindow = window;
            p.BackBufferFormat = format;
            p.BackBufferCount = 1;
            p.BackBufferWidth = 1280;
            p.BackBufferHeight = 720;
            p.SwapEffect = D3DSWAPEFFECT_DISCARD;
            p.PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
            IDirect3DDevice9* device = nullptr;
            auto capability = api->CheckDeviceType(i, D3DDEVTYPE_HAL, mode.Format, format, TRUE);
            auto created = api->CreateDevice(i, D3DDEVTYPE_HAL, window, D3DCREATE_HARDWARE_VERTEXPROCESSING |
                                             D3DCREATE_MULTITHREADED, &p, &device);
            std::printf("%s format %u check %08lX create %08lX", kind, unsigned(format), capability, created);
            if (device) {
                device->Clear(0, nullptr, D3DCLEAR_TARGET, 0xff2a4c77, 1.f, 0);
                auto present = device->Present(nullptr, nullptr, nullptr, nullptr);
                IDirect3DTexture9* texture = nullptr;
                auto managed = device->CreateTexture(32, 32, 1, 0, D3DFMT_A8R8G8B8, D3DPOOL_MANAGED, &texture, nullptr);
                std::printf(" present %08lX managed %08lX", present, managed);
                if (texture) texture->Release();
                device->Release();
            }
            std::puts("");
        }
    }
    api->Release();
}

int main() {
    std::wstring desktop;
    if (!projection::privateDesktop(desktop)) return 2;
    auto system = LoadLibraryExW(L"d3d9.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!system) return 3;
    wchar_t path[MAX_PATH]{};
    if (!GetModuleFileNameW(system, path, MAX_PATH)) return 4;
    std::printf("System runtime %ls\n", path);
    auto window = CreateWindowExW(WS_EX_NOACTIVATE, L"STATIC", L"Adapter test", WS_POPUP | WS_VISIBLE,
                                  0, 0, 1280, 720, nullptr, nullptr, GetModuleHandle(nullptr), nullptr);
    if (!window) return 5;
    const auto create = reinterpret_cast<decltype(&Direct3DCreate9)>(GetProcAddress(system, "Direct3DCreate9"));
    const auto createEx = reinterpret_cast<decltype(&Direct3DCreate9Ex)>(GetProcAddress(system, "Direct3DCreate9Ex"));
    if (!create || !createEx) return 6;
    check(create(D3D_SDK_VERSION), window, "D3D9");
    IDirect3D9Ex* extended = nullptr;
    const auto hr = createEx(D3D_SDK_VERSION, &extended);
    std::printf("Create9Ex %08lX\n", hr);
    check(extended, window, "D3D9Ex");
    DestroyWindow(window);
    FreeLibrary(system);
    return projection::privateDesktop(desktop) ? 0 : 7;
}
