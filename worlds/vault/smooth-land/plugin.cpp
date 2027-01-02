// Smooth Land: New Vegas waits less while new land comes in. Works in flat and beside TTWVR, which keeps its own memory and drawing.
//
// Five waits of the game's main thread, all found by looking at what it did in its long frames (game-wire/hitches.hpp):
//   the crossing   Into a cell whose files still load, the game waits for them in naps of 50 ms, even if they are done after one.
//   the textures   Drawing takes the renderer's lock for every texture, and so waits while the loader makes another one. A texture gets
//                  its graphics data as the last step of its making, so one that has it needs no lock.
//   the clock      The game times each picture with a clock that moves about every 15.6 ms. If that has not moved, or by less than ten, the
//                  game sleeps for the rest of ten. It now reads an exact clock and does not sleep.
//   far blocks     Every block of far buildings and rocks that has loaded is copied to graphics memory in one picture, however many
//                  there are. Now a picture takes one, or as many as fit in two ms, and the next picture goes on.
//   small copies   A picture file without its smaller sizes gets them made on the spot, 20 ms for each picture of a loading screen, and a
//                  door shows four or five. A loading screen is shown at full size, so its pictures are now made in that size only.
//   free pages     For its small pieces of memory the game looks for a free page from the start of a long list, number by number, thousands
//                  of times at a door. Ours looks at 32 numbers at a time and finds the same page. Flat only.
// And one blink:
//   land swaps     When far land changes to finer or coarser pieces, the game takes the old ones away in the picture in which it hangs in
//                  the new ones. Those do not show until the next picture, so mountains vanish for one. The old ones now stay for two more.
// Each hook looks at the game's own code first. If that is not what it knows, another mod was there before and the hook stays out.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <mmsystem.h>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include <intrin.h>
#include "../map-world/stage/nvse_api.hpp"
#include "../game-wire/flight_trace.hpp"
#include "form_heap.hpp"
#include "land_swaps.hpp"
#include "loading_pictures.hpp"
#include "streaming_api.hpp"
#include "cell_lookup.hpp"
#include "free_page.hpp"

namespace {
constexpr u32 Runtime = 0x040020D0;                       // 1.4.0.525
constexpr const char* Settings = "Data\\NVSE\\Plugins\\OpenNVSmoothLand.ini";
bool enableIndex = false;

namespace crossing {
constexpr DWORD Nap = 0xC3E105, Crossing = 0x943964, WaitForFiles = 0xC3DFA0;
constexpr BYTE Known[] = {0x6A, 0x32, 0xFF, 0x15, 0x04, 0xF1, 0xFD, 0x00};      // Sleep(50)
constexpr BYTE KnownCall[] = {0xE8, 0x37, 0xA6, 0x2F, 0x00};                    // WaitForFiles
thread_local void* walking = nullptr;

// Take matching samples at the edges and at each poll. Process counters
// include cached reads and other threads. They cannot identify a disk wait.
void observeLoad() {
    if (!flight_trace::timeline()) return;
    streaming::observe(walking);
    IO_COUNTERS io{};
    if (!GetProcessIoCounters(GetCurrentProcess(), &io)) {
        flight_trace::Span failed("CellCounterError", GetLastError(), true);
        return;
    }
    flight_trace::Span reads("CellReads", io.ReadOperationCount, true);
    flight_trace::Span bytes("CellBytes", io.ReadTransferCount, true);
}

// Loading screens keep the long naps: they draw their progress after each one.
void __cdecl nap() {
    if (!walking) return Sleep(50);
    observeLoad();
    flight_trace::Span trace("CellNap", 1, true);
    Sleep(1);
}

void __fastcall wait(void* loader, void*, int priority) {
    flight_trace::Span trace("CellWait", static_cast<uint32_t>(priority), true);
    void* previous = walking;
    walking = loader;
    observeLoad();
    reinterpret_cast<void(__thiscall*)(void*, int)>(WaitForFiles)(loader, priority);
    observeLoad();
    walking = previous;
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

// The far land. Its manager only looks when the player has moved or something has loaded, so what is left over has to ask for the next look.
namespace farLand {
constexpr DWORD ActiveManager = 0x11D8670, LookAgain = 0x28;
constexpr DWORD MenusShown = 0x11F308F, LoadingScreen = 1007;
unsigned picture = 0;
bool waiting = false;
thread_local bool gameThread = false;

bool loading() { return reinterpret_cast<const char*>(MenusShown)[LoadingScreen] != 0; }      // nobody sees a pause or a blink there

// xNVSE's MainGameLoop is the frame boundary. Timer queries can come from
// several threads, including during a load, and cannot advance terrain.
void nextPicture() {
    gameThread = true;
    ++picture;
    flight_trace::Span trace("LandFrame", picture, true);
    streaming::beforeFrame();
    if (!waiting) return;
    char* manager = *reinterpret_cast<char**>(ActiveManager);
    if (manager) manager[LookAgain] = 1;
    waiting = false;
}
}

namespace blocks {
constexpr DWORD Attach = 0x6FE0DD, AttachOne = 0x6F5CA0;                        // in BGSTerrainNode's look at its blocks
constexpr BYTE Known[] = {0x8B, 0x55, 0xD4, 0x8B, 0x4A, 0x14, 0xE8, 0xB8, 0x7B, 0xFF, 0xFF};
const DWORD attached = 0x6FE0E8, later = 0x6FE1FE;
LONGLONG budget = 0, spent = 0;                          // QPC ticks, two milliseconds per picture
unsigned lastPicture = 0;

bool __fastcall attach(void* block) {
    if (!farLand::gameThread) {
        reinterpret_cast<void(__thiscall*)(void*)>(AttachOne)(block);
        return true;
    }
    if (lastPicture != farLand::picture) lastPicture = farLand::picture, spent = 0;
    if (spent >= budget && !farLand::loading()) return farLand::waiting = true, false;
    const auto before = flight_trace::now();
    reinterpret_cast<void(__thiscall*)(void*)>(AttachOne)(block);
    const auto after = flight_trace::now();
    spent += after - before;
    if (auto* log = flight_trace::timeline())
        flight_trace::record(log, before, after, "AttachBlock", farLand::picture, false);
    return true;
}

__declspec(naked) void take() {
    __asm {
        mov edx, [ebp - 0x2C]
        mov ecx, [edx + 0x14]
        call attach
        test al, al
        jz notNow
        jmp attached
    notNow:
        jmp later
    }
}
}

namespace swaps {
constexpr DWORD ToFiner = 0x6FDC22, FinerReady = 0x6FE920;                      // may the coarse piece go?
constexpr DWORD HideCoarse = 0x6FDC85, TakeAway = 0x6FD7B0;
constexpr DWORD AfterReflections = 0x6FB6A2;                                    // the largest pieces are looked at again there, in every picture
constexpr DWORD ToCoarser = 0x6FDE67;                                           // may the fine pieces go?
constexpr BYTE KnownFiner[] = {0xE8, 0xF9, 0x0C, 0x00, 0x00}, KnownCoarser[] = {0xE8, 0x14, 0xBF, 0x05, 0x00},
               KnownHide[] = {0xE8, 0x26, 0xFB, 0xFF, 0xFF}, KnownAfter[] = {0xE8, 0x79, 0x32, 0x00, 0x00};
constexpr size_t Node = 0, Land = 4, Hung = 0x29;                               // of a piece of land
constexpr size_t Piece = 0x10, FinerStillThere = 0xD;                           // of the node that holds one
constexpr size_t Flags = 0x30;                                                  // of the land's model, the first says hidden
terrain::Swaps<FormHeap> underWay;
bool enabled = false;
using terrain::Look;

bool watched(const void* what) {
    return farLand::gameThread && underWay.watched(what, farLand::picture);
}

// Has the new land been hanging for two pictures? It is asked again in every picture until then.
Look look(const void* what) {
    if (!farLand::gameThread || farLand::loading()) return Look::Unwatched;
    const auto state = underWay.look(what, farLand::picture);
    if (state == Look::Begun || state == Look::Waiting) farLand::waiting = true;
    return state;
}

// xNVSE delivers these on the game thread. Give back the old storage while
// its heap is alive. Only keys for the current world may delay removal.
void __cdecl message(Message* event) {
    if (enableIndex && event->type == DeferredInit) {
        enableIndex = false;
        cell_lookup::start();
    }
    if (event->type == MainLoop) farLand::nextPicture();
    if (event->type == PreLoadGame || event->type == NewGame || event->type == ExitMenu || exitToDesktop(event->type) ||
        event->type == DeferredInit || event->type == PostLoadGame)
        farLand::waiting = false;
    if (!enabled) return;
    static bool started = false;
    static uint32_t failures = 0;
    const char* note = nullptr;
    if (event->type == PreLoadGame || event->type == ExitMenu || exitToDesktop(event->type)) {
        underWay.end();
        started = false;
        note = "cleared";
    } else if (event->type == DeferredInit || event->type == PostLoadGame || event->type == NewGame) {
        started = false;
        note = underWay.begin() ? "ready" : "unavailable";
    } else if (event->type == MainLoop && !started && underWay.peak()) {
        started = true;
        note = "tracking";
    }
    if (failures != underWay.failures()) {
        failures = underWay.failures();
        note = "allocation failure";
    }
    if (!note) return;
    FILE* file = nullptr;
    if (!fopen_s(&file, "OpenNVSmoothLand.log", "a") && file) {
        std::fprintf(file, "land table on FormHeap: %s\n", note);
        std::fclose(file);
    }
}

void takeAway(char* node, DWORD what) { reinterpret_cast<void(__thiscall*)(void*, DWORD)>(TakeAway)(node, what); }

// Yes lets the game start to fade the fine land in and take the coarse piece away. The fade starts at once, and the piece goes two pictures later.
bool __fastcall finer(char* node, void*, bool deep) {
    if (!reinterpret_cast<bool(__thiscall*)(void*, bool)>(FinerReady)(node, deep)) return false;
    const char* coarse = *reinterpret_cast<char**>(node + Piece);
    const char* land = *reinterpret_cast<char* const*>(coarse + Land);
    if (!coarse[Hung] || !land || land[Flags] & 1) return true;                 // nobody sees it
    const Look now = look(node);
    if (now == Look::Over) takeAway(node, 1);
    return now == Look::Begun || now == Look::Unwatched;
}

bool __fastcall largestMayGo(char* node, void*, bool deep) { return !watched(node) && reinterpret_cast<bool(__thiscall*)(void*, bool)>(FinerReady)(node, deep); }

void __fastcall hideCoarse(char* node, void*, DWORD what) { if (!watched(node)) takeAway(node, what); }

bool __fastcall coarser(const char* piece) {
    if (!piece[Hung]) return false;
    const char* node = *reinterpret_cast<char* const*>(piece + Node);
    if (!node[FinerStillThere]) return true;
    const Look now = look(piece);
    return now == Look::Over || now == Look::Unwatched;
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

namespace copies {
// The one place where the game makes a flat picture from a file, in NiDX9_CreateD3DTextureFromFileOrEntry, as New-Vegas-RTX names it.
constexpr DWORD Make = 0xE68DCD;
constexpr BYTE Known[] = {0xE8, 0x4A, 0xE0, 0x07, 0x00};    // D3DXCreateTextureFromFileInMemory, in the game's own import table
constexpr DWORD MakeAsUsual = Make + sizeof Known + 0x7E04A;
constexpr size_t PathFrom = 0x468;                          // from the first argument of that call to the path of the file, in the caller's frame
using Usual = HRESULT(WINAPI*)(IDirect3DDevice9*, const void*, UINT, IDirect3DTexture9**);
using Exactly = HRESULT(WINAPI*)(IDirect3DDevice9*, const void*, UINT, UINT, UINT, UINT, DWORD, D3DFORMAT, D3DPOOL, DWORD, DWORD, D3DCOLOR, void*, PALETTEENTRY*, IDirect3DTexture9**);
Exactly exactly = nullptr;

uint32_t screenLines(IDirect3DDevice9* device) {
    IDirect3DSurface9* screen = nullptr;
    D3DSURFACE_DESC what{};
    if (FAILED(device->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &screen))) return 0;
    if (FAILED(screen->GetDesc(&what))) what.Height = 0;
    screen->Release();
    return what.Height;
}

// In the headset a loading screen hangs on a panel and may be seen small, so there its pictures keep their smaller sizes.
bool oneSizeWillDo(IDirect3DDevice9* device, const uint8_t* file, size_t size, const char* path) {
    return pictures::single(file, size) && !GetModuleHandleA("TTWVR.dll") && pictures::ofLoadingScreen(path, screenLines(device));
}

HRESULT WINAPI make(IDirect3DDevice9* device, const void* file, UINT size, IDirect3DTexture9** picture) {
    char path[MAX_PATH];
    strncpy_s(path, static_cast<const char*>(_AddressOfReturnAddress()) + sizeof(void*) + PathFrom, _TRUNCATE);
    if (!oneSizeWillDo(device, static_cast<const uint8_t*>(file), size, path))
        return reinterpret_cast<Usual>(MakeAsUsual)(device, file, size, picture);
    // The call above also stretches a picture to the next power of two, 1920 x 1080 points to 2048 x 2048. This one keeps what the file has.
    constexpr UINT OwnSize = UINT(-2), One = 1, Default = UINT(-1);               // D3DX_DEFAULT_NONPOW2, and D3DX_DEFAULT
    return exactly(device, file, size, OwnSize, OwnSize, One, 0, D3DFMT_UNKNOWN, D3DPOOL_MANAGED, Default, Default, 0, nullptr, nullptr, picture);
}
}

bool same(DWORD address, const BYTE* known, size_t size) { return !std::memcmp(reinterpret_cast<void*>(address), known, size); }

constexpr const char* Locked = "off, the game's code cannot be changed";

// Asked for all places of a change before the first is written, so that none is ever half made.
bool open(std::initializer_list<DWORD> places) {
    for (const DWORD place : places) {
        DWORD before;
        if (!VirtualProtect(reinterpret_cast<void*>(place), 16, PAGE_EXECUTE_READWRITE, &before)) return false;
        VirtualProtect(reinterpret_cast<void*>(place), 16, before, &before);
    }
    return true;
}

void put(DWORD address, const BYTE* code, size_t size) {
    DWORD before;
    if (!VirtualProtect(reinterpret_cast<void*>(address), size, PAGE_EXECUTE_READWRITE, &before)) return;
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

bool wanted(const char* key, int otherwise = 1) { return GetPrivateProfileIntA("Smooth Land", key, otherwise, Settings) != 0; }

const char* crossings() {
    if (!wanted("bShortNaps")) return "off in the settings";
    if (!same(crossing::Nap, crossing::Known, sizeof crossing::Known) || !same(crossing::Crossing, crossing::KnownCall, 5)) return "left to another mod";
    if (!open({crossing::Nap, crossing::Crossing})) return Locked;
    timeBeginPeriod(1);                                   // or a nap of one takes up to sixteen
    lead(crossing::Nap, 0xE8, crossing::nap, sizeof crossing::Known);
    lead(crossing::Crossing, 0xE8, crossing::wait, 5);
    return "on";
}

const char* readyTextures() {
    if (!wanted("bReadyTextures")) return "off in the settings";
    if (!same(textures::Prepare, textures::Known, 5) || !same(textures::Precache, textures::Known, 5)) return "left to another mod";
    if (!open({textures::Prepare, textures::Precache})) return Locked;
    lead(textures::Prepare, 0xE9, textures::prepare, 5);
    lead(textures::Precache, 0xE9, textures::precache, 5);
    return "on";
}

const char* loadingPictures() {
    if (!wanted("bLoadingPictures")) return "off in the settings";
    const HMODULE library = GetModuleHandleA("d3dx9_38.dll");
    copies::exactly = library ? reinterpret_cast<copies::Exactly>(GetProcAddress(library, "D3DXCreateTextureFromFileInMemoryEx")) : nullptr;
    if (!copies::exactly) return "off, no picture library";
    if (!same(copies::Make, copies::Known, sizeof copies::Known)) return "left to another mod";
    if (!open({copies::Make})) return Locked;
    lead(copies::Make, 0xE8, copies::make, sizeof copies::Known);
    return "on";
}

const char* exactClock() {
    if (!wanted("bExactClock")) return "off in the settings";
    if (!same(timing::Read, timing::KnownRead, 5) || !same(timing::Nap, timing::KnownNap, sizeof timing::KnownNap)) return "left to another mod";
    if (!open({timing::Read, timing::Nap})) return Locked;
    QueryPerformanceFrequency(&timing::rate);
    QueryPerformanceCounter(&timing::start);
    timing::startTicks = GetTickCount();
    lead(timing::Read, 0xE8, timing::now, 5);
    put(timing::Nap, timing::OverNap, sizeof timing::OverNap);
    return "on";
}

// The game's search for a free page, under the lock that its caller holds. The only part of its memory that we touch.
namespace freePages {
constexpr DWORD Search = 0xAA6DB0;
constexpr size_t Length = 72;
constexpr uint64_t Known = 0x7FC9666573F34BB9;
struct Pool { char before[0x48]; const uint16_t* uses; uint32_t pages; };
static_assert(offsetof(Pool, uses) == 0x48 && offsetof(Pool, pages) == 0x4C);

uint32_t __fastcall search(const Pool* pool) { return pages::firstFree(pool->uses, pool->pages); }
}

// Asked once all plugins are in, so that TTWVR and other memory mods have shown themselves.
const char* fastPages() {
    if (!wanted("bFastPages", 0)) return "off in the settings";
    if (GetModuleHandleA("TTWVR.dll")) return "off, TTWVR keeps its own memory";
    if (pages::mark(reinterpret_cast<const void*>(freePages::Search), freePages::Length) != freePages::Known) return "left to another mod";
    if (!open({freePages::Search})) return Locked;
    lead(freePages::Search, 0xE9, freePages::search, 5);
    return "on";
}

void note(const char* what, const char* state) {
    FILE* file = nullptr;
    if (!fopen_s(&file, "OpenNVSmoothLand.log", "a") && file) std::fprintf(file, "%s: %s\n", what, state), std::fclose(file);
}

// This answer comes after every plugin has been loaded.
void __cdecl message(Message* event) {
    if (event->type == PostLoad) note("fast pages", fastPages());
    swaps::message(event);
}

const char* farBlocks(bool pictures) {
    if (!wanted("bFarBlocksInTurn")) return "off in the settings";
    if (!pictures) return "off, missing main loop events";
    if (!same(blocks::Attach, blocks::Known, sizeof blocks::Known)) return "left to another mod";
    LARGE_INTEGER frequency;
    if (!QueryPerformanceFrequency(&frequency) || frequency.QuadPart <= 0) return "off, no clock";
    blocks::budget = (frequency.QuadPart + 499) / 500;
    if (!open({blocks::Attach})) return Locked;
    lead(blocks::Attach, 0xE9, blocks::take, sizeof blocks::Known);
    return "on";
}

const char* landSwaps(bool pictures) {
    if (!wanted("bNoBlinkingLand")) return "off in the settings";
    if (!pictures) return "off, missing main loop events";
    if (!same(swaps::ToFiner, swaps::KnownFiner, 5) || !same(swaps::ToCoarser, swaps::KnownCoarser, 5) ||
        !same(swaps::HideCoarse, swaps::KnownHide, 5) || !same(swaps::AfterReflections, swaps::KnownAfter, 5)) return "left to another mod";
    if (!open({swaps::ToFiner, swaps::AfterReflections, swaps::HideCoarse, swaps::ToCoarser})) return Locked;
    swaps::enabled = true;
    lead(swaps::ToFiner, 0xE8, swaps::finer, 5);
    lead(swaps::AfterReflections, 0xE8, swaps::largestMayGo, 5);
    lead(swaps::HideCoarse, 0xE8, swaps::hideCoarse, 5);
    lead(swaps::ToCoarser, 0xE8, swaps::coarser, 5);
    return "on";
}
}

extern "C" bool __cdecl NVSEPlugin_Query(const NVSE* nvse, PluginInfo* info) {
    info->infoVersion = 1, info->name = "OpenNV Smooth Land", info->version = 2;
    return !nvse->isEditor && nvse->runtime == Runtime && nvse->version >= 6;
}

extern "C" bool __cdecl NVSEPlugin_Load(const NVSE* nvse) {
    flight_trace::timeline();
    const char* naps = crossings();
    const char* ready = readyTextures();
    const char* exact = exactClock();
    const char* loading = loadingPictures();
    auto* events = static_cast<Messaging*>(nvse->queryInterface(2));
    enableIndex = GetPrivateProfileIntA("Smooth Land", "bIndexCells", 0, Settings) != 0;
    const bool pictures = events && events->listen(nvse->getPluginHandle(), "NVSE", message);
    const char* far_ = farBlocks(pictures);
    const char* land = landSwaps(pictures);
    FILE* log = nullptr;
    if (!fopen_s(&log, "OpenNVSmoothLand.log", "w") && log) std::fprintf(log, "short naps: %s\nready textures: %s\nexact clock: %s\nloading pictures: %s\nfar blocks in turn: %s\nno blinking land: %s\n", naps, ready, exact, loading, far_, land), std::fclose(log);
    return true;
}
