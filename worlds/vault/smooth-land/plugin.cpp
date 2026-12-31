// Smooth Land: New Vegas waits less while new land comes in. Works in flat and beside TTWVR, which keeps its own memory and drawing.
//
// Three waits of the game's main thread, all found by looking at what it did in its long frames (game-wire/hitches.hpp):
//   the crossing   Into a cell whose files still load, the game waits for them in naps of 50 ms, even if they are done after one.
//   the textures   Drawing takes the renderer's lock for every texture, and so waits while the loader makes another one. A texture gets
//                  its graphics data as the last step of its making, so one that has it needs no lock.
//   the clock      The game times each picture with a clock that moves about every 15.6 ms. If that has not moved, or by less than ten, the
//                  game sleeps for the rest of ten. It now reads an exact clock and does not sleep.
// Each hook looks at the game's own code first. If that is not what it knows, another mod was there before and the hook stays out.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <mmsystem.h>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include "../map-world/stage/nvse_api.hpp"

namespace {
constexpr u32 Runtime = 0x040020D0;                       // 1.4.0.525
constexpr const char* Settings = "Data\\NVSE\\Plugins\\OpenNVSmoothLand.ini";

namespace crossing {
constexpr DWORD Nap = 0xC3E105, Crossing = 0x943964, WaitForFiles = 0xC3DFA0;
constexpr BYTE Known[] = {0x6A, 0x32, 0xFF, 0x15, 0x04, 0xF1, 0xFD, 0x00};      // Sleep(50)
constexpr BYTE KnownCall[] = {0xE8, 0x37, 0xA6, 0x2F, 0x00};                    // WaitForFiles
bool walking = false;                                     // only the main thread waits here

// Loading screens keep the long naps: they draw their progress after each one.
void __cdecl nap() { Sleep(walking ? 1 : 50); }

void __fastcall wait(void* loader, void*, int priority) {
    walking = true;
    reinterpret_cast<void(__thiscall*)(void*, int)>(WaitForFiles)(loader, priority);
    walking = false;
}
}

namespace textures {
constexpr DWORD Prepare = 0xE90B38, Precache = 0xE90C83;
constexpr BYTE Known[] = {0xA1, 0x48, 0x47, 0x1F, 0x01};                        // mov eax, the renderer
const DWORD prepareLocked = 0xE90B3D, prepareReady = 0xE90B80, precacheLocked = 0xE90C88, precacheReady = 0xE90CC4;

// The texture is in ebp, in the other place in ebx. Its graphics data goes on in esi, as it does behind the lock.
__declspec(naked) void prepare() {
    __asm {
        mov eax, [ebp + 0x24]
        test eax, eax
        jz making
        push esi
        push edi
        mov esi, eax
        jmp prepareReady
    making:
        mov eax, ds:[0x11F4748]
        jmp prepareLocked
    }
}

__declspec(naked) void precache() {
    __asm {
        mov eax, [ebx + 0x24]
        test eax, eax
        jz making
        push esi
        push edi
        mov esi, eax
        jmp precacheReady
    making:
        mov eax, ds:[0x11F4748]
        jmp precacheLocked
    }
}
}

namespace timing {
constexpr DWORD Read = 0x771527;                          // GameTimerRecord::Update asks for the time
constexpr BYTE KnownRead[] = {0xE8, 0xB4, 0x6A, 0xCE, 0xFF};
constexpr DWORD Nap = 0xAA4FC7;                           // BSTimer::Update: a picture under ten ms sleeps, and counts as ten
constexpr BYTE KnownNap[] = {0x83, 0x7D, 0xF4, 0x0A, 0x73, 0x1C, 0xB9, 0x0A, 0x00, 0x00, 0x00, 0x2B, 0x4D, 0xF4, 0x89, 0x4D, 0xF0,
                             0x8B, 0x55, 0xF0, 0x52, 0xFF, 0x15, 0x04, 0xF1, 0xFD, 0x00, 0xC7, 0x45, 0xF4, 0x0A, 0x00, 0x00, 0x00};
constexpr BYTE OverNap[] = {0xEB, 0x20};                  // to 0xAA4FE9. No time at all already counts as one ms before this
static_assert(Nap + sizeof OverNap + OverNap[1] == 0xAA4FE9);
LARGE_INTEGER rate, start;
DWORD startTicks = 0;

// Milliseconds on the game's own scale, so what it compares with other times still fits.
DWORD __cdecl now() {
    LARGE_INTEGER at;
    QueryPerformanceCounter(&at);
    return startTicks + static_cast<DWORD>((at.QuadPart - start.QuadPart) * 1000 / rate.QuadPart);
}
}

bool same(DWORD address, const BYTE* known, size_t size) { return !std::memcmp(reinterpret_cast<void*>(address), known, size); }

void put(DWORD address, const BYTE* code, size_t size) {
    DWORD before;
    VirtualProtect(reinterpret_cast<void*>(address), size, PAGE_EXECUTE_READWRITE, &before);
    std::memcpy(reinterpret_cast<void*>(address), code, size);
    VirtualProtect(reinterpret_cast<void*>(address), size, before, &before);
    FlushInstructionCache(GetCurrentProcess(), reinterpret_cast<void*>(address), size);
}

// A call or a jump to ours, and nothing in the bytes left over.
void lead(DWORD address, BYTE how, const void* ours, size_t size) {
    BYTE code[16];
    std::memset(code, 0x90, sizeof code);
    code[0] = how;
    const DWORD far_ = reinterpret_cast<DWORD>(ours) - address - 5;
    std::memcpy(code + 1, &far_, 4);
    put(address, code, size);
}

bool wanted(const char* key) { return GetPrivateProfileIntA("Smooth Land", key, 1, Settings) != 0; }

const char* crossings() {
    if (!wanted("bShortNaps")) return "off in the settings";
    if (!same(crossing::Nap, crossing::Known, sizeof crossing::Known) || !same(crossing::Crossing, crossing::KnownCall, 5)) return "left to another mod";
    timeBeginPeriod(1);                                   // or a nap of one takes up to sixteen
    lead(crossing::Nap, 0xE8, crossing::nap, sizeof crossing::Known);
    lead(crossing::Crossing, 0xE8, crossing::wait, 5);
    return "on";
}

const char* readyTextures() {
    if (!wanted("bReadyTextures")) return "off in the settings";
    if (!same(textures::Prepare, textures::Known, 5) || !same(textures::Precache, textures::Known, 5)) return "left to another mod";
    lead(textures::Prepare, 0xE9, textures::prepare, 5);
    lead(textures::Precache, 0xE9, textures::precache, 5);
    return "on";
}

const char* exactClock() {
    if (!wanted("bExactClock")) return "off in the settings";
    if (!same(timing::Read, timing::KnownRead, 5) || !same(timing::Nap, timing::KnownNap, sizeof timing::KnownNap)) return "left to another mod";
    QueryPerformanceFrequency(&timing::rate);
    QueryPerformanceCounter(&timing::start);
    timing::startTicks = GetTickCount();
    lead(timing::Read, 0xE8, timing::now, 5);
    put(timing::Nap, timing::OverNap, sizeof timing::OverNap);
    return "on";
}
}

extern "C" bool __cdecl NVSEPlugin_Query(const NVSE* nvse, PluginInfo* info) {
    info->infoVersion = 1, info->name = "OpenNV Smooth Land", info->version = 1;
    return !nvse->isEditor && nvse->runtime == Runtime && nvse->version >= 6;
}

extern "C" bool __cdecl NVSEPlugin_Load(const NVSE*) {
    const char* naps = crossings();
    const char* ready = readyTextures();
    const char* exact = exactClock();
    FILE* log = nullptr;
    if (!fopen_s(&log, "OpenNVSmoothLand.log", "w") && log) std::fprintf(log, "short naps: %s\nready textures: %s\nexact clock: %s\n", naps, ready, exact), std::fclose(log);
    return true;
}
