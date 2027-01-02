// Counts what New Vegas asks of the graphics card in every frame: how many draws, how many triangles, and when the picture was handed over.
// Asked for a pixel, it also tells which draws made it (pixel.hpp).
// Only for measuring. It does nothing unless OPENNV_DRAWS names the shared memory that worlds/boston/meter.py reads.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <mmsystem.h>
#include <d3d9.h>
#include "pixel.hpp"
#pragma comment(lib, "winmm.lib")

namespace {
constexpr DWORD kRenderer = 0x11C73B4, kDevice = 0x288;       // where the game keeps its Direct3D device
constexpr unsigned kFrames = 1 << 16;

struct Frame { float ms, work; unsigned draws, triangles; };          // from picture to picture, and the part of it that was not waiting for ``pace``
struct Board { volatile unsigned count; volatile float pace; Frame frames[kFrames]; pixel::Question question; };        // pace: the shortest time a picture may take, 0 for none

Board* board = nullptr;
pixel::Watch* watch = nullptr;
Frame now = {};
LARGE_INTEGER last = {}, rate = {};

using Present = HRESULT(__stdcall*)(IDirect3DDevice9*, const RECT*, const RECT*, HWND, const RGNDATA*);
using Clear = HRESULT(__stdcall*)(IDirect3DDevice9*, DWORD, const D3DRECT*, DWORD, D3DCOLOR, float, DWORD);
using Reset = HRESULT(__stdcall*)(IDirect3DDevice9*, D3DPRESENT_PARAMETERS*);
using Draw = HRESULT(__stdcall*)(IDirect3DDevice9*, D3DPRIMITIVETYPE, UINT, UINT);
using DrawIndexed = HRESULT(__stdcall*)(IDirect3DDevice9*, D3DPRIMITIVETYPE, INT, UINT, UINT, UINT, UINT);
Present present = nullptr;
Clear clear = nullptr;
Reset reset = nullptr;
Draw draw = nullptr;
DrawIndexed drawIndexed = nullptr;

float since(LARGE_INTEGER from) {
    LARGE_INTEGER time;
    QueryPerformanceCounter(&time);
    return float((time.QuadPart - from.QuadPart) * 1000.0 / rate.QuadPart);
}

HRESULT __stdcall onPresent(IDirect3DDevice9* device, const RECT* from, const RECT* to, HWND window, const RGNDATA* dirty) {
    const HRESULT result = present(device, from, to, window, dirty);
    if (last.QuadPart) {
        now.work = since(last);
        for (const float pace = board->pace; (now.ms = since(last)) < pace;)
            if (pace - now.ms > 2) Sleep(1);
        board->frames[board->count % kFrames] = now;
        MemoryBarrier();
        board->count = board->count + 1;
    }
    watch->turn();
    QueryPerformanceCounter(&last);
    now = {};
    return result;
}

HRESULT __stdcall onDraw(IDirect3DDevice9* device, D3DPRIMITIVETYPE kind, UINT start, UINT count) {
    ++now.draws;
    now.triangles += count;
    const auto call = [&] { return draw(device, kind, start, count); };
    return watch->now() ? watch->around(device, pixel::Plain, count, 0, 0, call) : call();
}

HRESULT __stdcall onDrawIndexed(IDirect3DDevice9* device, D3DPRIMITIVETYPE kind, INT base, UINT low, UINT corners, UINT start, UINT count) {
    ++now.draws;
    now.triangles += count;
    const auto call = [&] { return drawIndexed(device, kind, base, low, corners, start, count); };
    return watch->now() ? watch->around(device, pixel::Indexed, count, corners, base + low, call) : call();
}

HRESULT __stdcall onClear(IDirect3DDevice9* device, DWORD many, const D3DRECT* where, DWORD what, D3DCOLOR colour, float depth, DWORD stencil) {
    const auto call = [&] { return clear(device, many, where, what, colour, depth, stencil); };
    return watch->now() ? watch->around(device, pixel::Clear, 0, 0, 0, call) : call();
}

HRESULT __stdcall onReset(IDirect3DDevice9* device, D3DPRESENT_PARAMETERS* wishes) {
    watch->lost();                                            // the card refuses a new size while anything of ours is left
    return reset(device, wishes);
}

template <class Function>
void replace(void** place, Function fresh, Function& old) {
    DWORD before;
    if (!VirtualProtect(place, sizeof *place, PAGE_EXECUTE_READWRITE, &before)) return;
    old = reinterpret_cast<Function>(*place);
    *place = reinterpret_cast<void*>(fresh);
    VirtualProtect(place, sizeof *place, before, &before);
}

DWORD __stdcall join(void*) {
    for (;; Sleep(50)) {
        char* renderer = *reinterpret_cast<char**>(kRenderer);
        auto device = renderer ? *reinterpret_cast<IDirect3DDevice9**>(renderer + kDevice) : nullptr;
        if (!device) continue;
        void** table = *reinterpret_cast<void***>(device);
        replace(table + 81, onDraw, draw);
        replace(table + 82, onDrawIndexed, drawIndexed);
        replace(table + 43, onClear, clear);
        replace(table + 16, onReset, reset);
        replace(table + 17, onPresent, present);
        return 0;
    }
}
}

struct PluginInfo { unsigned infoVersion; const char* name; unsigned version; };

extern "C" bool __cdecl NVSEPlugin_Query(const void*, PluginInfo* info) {
    info->infoVersion = 1, info->name = "OpenNV Draws", info->version = 1;
    return true;
}

extern "C" bool __cdecl NVSEPlugin_Load(const void*) {
    char name[128] = {};
    if (!GetEnvironmentVariableA("OPENNV_DRAWS", name, sizeof name)) return true;
    HANDLE memory = CreateFileMappingA(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, sizeof(Board), name);
    board = memory ? static_cast<Board*>(MapViewOfFile(memory, FILE_MAP_WRITE, 0, 0, sizeof(Board))) : nullptr;
    if (!board) return true;
    watch = new pixel::Watch(&board->question);
    timeBeginPeriod(1);                                       // otherwise the shortest sleep is as long as a picture
    QueryPerformanceFrequency(&rate);
    if (HANDLE thread = CreateThread(nullptr, 0, join, nullptr, 0, nullptr)) CloseHandle(thread);
    return true;
}
