// The wire: a line into a running New Vegas for our tests. It says what the game is doing, and does what it is told.
//
// The test names a folder in OPENNV_WIRE. Without it the plugin does nothing at all.
//   state.txt      written anew four times a second: process number, menus, place, frame times
//   in/<n>.txt     an order, taken on the next frame. The first line is its kind, the rest its text:
//                    console   lines for the game's console
//                    picture   the path of a .bmp for what the graphics card has drawn
//                    script    the body of a function; what it gives to SetFunctionValue is the answer
//   out/<n>.txt    the answer
//   faults.txt     where the game broke, if it did
//   stuck.txt      where the game stands when it no longer comes round
#include "flat_script.hpp"
#include <algorithm>
#include <array>
#include <atomic>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <d3d9.h>
#define DIRECTINPUT_VERSION 0x0800
#include <dinput.h>
#include <mmsystem.h>
#include <psapi.h>
#include <tlhelp32.h>
#include <dsound.h>
#include <sstream>
#include <vector>
#include "flight_trace.hpp"
#ifdef OPENNV_PRIVATE_TURNS
#include "turn_course.hpp"
#include "corner_course.hpp"
#include "door_course.hpp"
#endif
#ifdef OPENNV_PRIVATE_KEYS
#include "frame_sink.hpp"
#include "key_probe.hpp"
#endif
namespace fs = std::filesystem;

namespace {
fs::path wire;
Console* console = nullptr;
bool ready = false;

struct Field { const char* name; const char* text; Script* script; };
Field fields[] = {
    {"main_menu", "MenuMode 1013", nullptr}, {"loading", "MenuMode 1007", nullptr}, {"message", "MenuMode 1001", nullptr},
    {"any_menu", "MenuMode", nullptr}, {"race_menu", "MenuMode 1036", nullptr}, {"cell", "player.GetParentCell", nullptr},
    {"world", "player.GetParentWorldspace", nullptr}, {"x", "player.GetPos X", nullptr}, {"y", "player.GetPos Y", nullptr},
    {"z", "player.GetPos Z", nullptr}, {"facing", "player.GetAngle Z", nullptr}, {"things", "GetNumRefs 32 0", nullptr},
};

std::string shown(Element& e, bool precise = false) {
    char text[64] = "nothing";
    if (e.type == 1) snprintf(text, sizeof text, precise ? "%.17g" : "%.4g", e.value.number);
    else if (e.type == 2) e.value.form ? snprintf(text, sizeof text, "form %08X kind %u", e.value.form->id, e.value.form->type) : snprintf(text, sizeof text, "no form");
    else if (e.type == 3 && e.value.string) { std::string said = e.value.string; flat::release(e); return said; }
    flat::release(e);
    return text;
}

// A file appears whole or not at all, so that a reader never sees half of one.
void put(const fs::path& path, const std::string& text) {
    const fs::path fresh = path.string() + ".new";
    { std::ofstream file(fresh, std::ios::binary); file << text; }
    MoveFileExW(fresh.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING);
}

// The window may hide behind others or show nothing to them. This is what the game itself has drawn.
struct Surface { IDirect3DSurface9* it = nullptr; ~Surface() { if (it) it->Release(); } };
std::string picture(const std::string& path) {
    char* renderer = *reinterpret_cast<char**>(0x11C73B4);
    auto device = renderer ? *reinterpret_cast<IDirect3DDevice9**>(renderer + 0x288) : nullptr;
    if (!device) return "no graphics device";
    Surface drawn, plain, read;
    D3DSURFACE_DESC size;
    if (FAILED(device->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &drawn.it)) || FAILED(drawn.it->GetDesc(&size))) {
        std::ostringstream why; why << "no picture to read, the graphics say " << std::hex << device->TestCooperativeLevel(); return why.str();
    }
    if (FAILED(device->CreateRenderTarget(size.Width, size.Height, D3DFMT_X8R8G8B8, D3DMULTISAMPLE_NONE, 0, FALSE, &plain.it, nullptr)) ||
        FAILED(device->CreateOffscreenPlainSurface(size.Width, size.Height, D3DFMT_X8R8G8B8, D3DPOOL_SYSTEMMEM, &read.it, nullptr)) ||
        FAILED(device->StretchRect(drawn.it, nullptr, plain.it, nullptr, D3DTEXF_NONE)) || FAILED(device->GetRenderTargetData(plain.it, read.it))) return "the picture could not be copied";
    D3DLOCKED_RECT rows;
    if (FAILED(read.it->LockRect(&rows, nullptr, D3DLOCK_READONLY))) return "the picture could not be read";
    BITMAPFILEHEADER file = {0x4D42, DWORD(sizeof file + sizeof(BITMAPINFOHEADER) + size.Width * size.Height * 4), 0, 0, sizeof file + sizeof(BITMAPINFOHEADER)};
    BITMAPINFOHEADER head = {sizeof head, LONG(size.Width), -LONG(size.Height), 1, 32, BI_RGB};
    std::string whole(reinterpret_cast<char*>(&file), sizeof file);
    whole.append(reinterpret_cast<char*>(&head), sizeof head);
    for (unsigned y = 0; y < size.Height; ++y) whole.append(static_cast<char*>(rows.pBits) + y * rows.Pitch, size.Width * 4);
    read.it->UnlockRect();
    put(path, whole);
    return "taken";
}

double seconds();
std::string place(DWORD address);
extern HANDLE game;
#include "film.hpp"
#include "hitches.hpp"
Hitches hitches;
#ifdef OPENNV_PRIVATE_KEYS
#include "private_keys.hpp"
#endif

// Bounded main-loop timing. No pictures, GPU readbacks or file I/O per tick.
// Keep the time spent in the ordinary quarter-second status update in the measurement.
struct Intervals {
    struct Work {
        ULONGLONG cpu = 0, game = 0, cycles = 0;
        IO_COUNTERS io{};

        bool sample(bool detail) {
            FILETIME start, end, kernel, user;
            if (!GetProcessTimes(GetCurrentProcess(), &start, &end, &kernel, &user) ||
                !GetProcessIoCounters(GetCurrentProcess(), &io)) return false;
            auto ticks = [](FILETIME t) { return (ULONGLONG(t.dwHighDateTime) << 32) | t.dwLowDateTime; };
            cpu = ticks(kernel) + ticks(user);
            if (detail) {
                if (!GetThreadTimes(GetCurrentThread(), &start, &end, &kernel, &user) ||
                    !QueryThreadCycleTime(GetCurrentThread(), &cycles)) return false;
                game = ticks(kernel) + ticks(user);
            }
            return true;
        }
        bool follows(const Work& a) const {
            return cpu >= a.cpu && game >= a.game && cycles >= a.cycles &&
                io.ReadOperationCount >= a.io.ReadOperationCount && io.ReadTransferCount >= a.io.ReadTransferCount;
        }
    } from, previous;
    // Only the five longest intervals need the adjacent CPU and I/O samples.
    // Nothing is written while crossing. Comparisons sample just the endpoints.
    struct Peak {
        size_t index = 0;
        ULONGLONG cpu = 0, game = 0, cycles = 0, reads = 0, bytes = 0;
    };
    std::array<Peak, 5> peaks{};
    bool trace = false, detail = false, valid = false;
    void observe() {
        Work now;
        valid = now.sample(true) && now.follows(previous);
        if (!valid) return;
        auto at = std::find_if(peaks.begin(), peaks.end(), [&](const Peak& row) {
            return !row.index || values[count] > values[row.index - 1];
        });
        if (at != peaks.end()) {
            std::move_backward(at, peaks.end() - 1, peaks.end());
            *at = {count + 1, now.cpu - previous.cpu, now.game - previous.game, now.cycles - previous.cycles,
                   now.io.ReadOperationCount - previous.io.ReadOperationCount,
                   now.io.ReadTransferCount - previous.io.ReadTransferCount};
        }
        previous = now;
    }
    // Enough for a 14 minute crossing at 144 Hz. Allocate only in timing sessions.
    std::vector<double> values;
    size_t count = 0;
    double last = 0;
    double first = 0;
    bool collecting = false;
    // A stock game can advance its simulation by a different amount than
    // the elapsed wall time. Feed only the private flight script deltas from
    // this interval clock. Do not alter any engine timer on the control.
    Script* pilot = nullptr;
    Work endpoint;
    bool reached = false, frozen = false, failed = false;
    void advance(double elapsed) {
        if (!pilot || failed) return;
        if (!(elapsed >= 0 && elapsed < 120)) {
            failed = true;
            return;
        }
#ifdef OPENNV_PRIVATE_TURNS
        if (!collecting) return;
        const int status = privateKeys::turns::step(elapsed);
#else
        const auto micros = static_cast<int>(elapsed * 1000000 + .5);
        const double status = flat::number(pilot, micros);
#endif
        if (status == 2 && collecting) reached = true;
        else if (status != 1) failed = true;
    }
    void tick(double now) {
        if (!collecting) return advance(0);
        if (frozen) return;
        const auto elapsed = now - last;
        if (count < values.size()) {
            values[count] = (now - last) * 1000;
            if (detail && valid) observe();
        }
        hitches.frame(last, now);
        ++count;
        last = now;
        // Include the frame that consumed the last movement. The controller
        // reads position at 4 Hz and may acknowledge the endpoint much later.
        if (reached) {
            frozen = true;
            if (trace && !endpoint.sample(detail)) valid = false;
        } else advance(elapsed);
    }
    std::string start() {
        if (collecting) return "timing already active";
        if (failed) return "flight script failed";
        reached = frozen = false;
        values.resize(128 * 1024);
        wchar_t totals[2] = {};
        detail = flight_trace::enabled();
        trace = detail
            || (GetEnvironmentVariableW(L"FC_ROUTE_TOTALS", totals, 2) == 1 && totals[0] == L'1');
        if (trace && !from.sample(detail)) return "no process counters";
        peaks = {};
        previous = from;
        valid = true;
        count = 0;
        collecting = true;
        first = last = seconds();
        return "timing";
    }
    std::string finish() {
        if (!collecting) return "timing was not active";
        collecting = false;
#ifdef OPENNV_PRIVATE_TURNS
        privateKeys::turns::cancel();
        privateKeys::turns::report();
        // A private scout can reject an obstructed approach and test a
        // different start. Do not leave its timer or any key alive.
        if (failed || (pilot && !frozen)) {
            pilot = nullptr;
            failed = false;
            return "missing timed movement endpoint";
        }
#endif
        if (failed || (pilot && !frozen)) return "missing timed flight endpoint";
        if (count > values.size()) return "timing overflow";
        if (trace) {
            Work to = endpoint;
            if (!valid || (!frozen && !to.sample(detail)) || !to.follows(previous)) return "invalid process counters";
            std::ostringstream window;
            window.precision(17);
            window << GetCurrentProcessId() << ' ' << GetCurrentThreadId() << ' ' << first << ' ' << last << ' '
                   << (to.cpu - from.cpu) << ' ' << (to.io.ReadOperationCount - from.io.ReadOperationCount) << ' '
                   << (to.io.ReadTransferCount - from.io.ReadTransferCount);
            for (auto& row : peaks) if (row.index)
                window << '\n' << row.index << ' ' << row.cpu << ' ' << row.game << ' ' << row.cycles
                       << ' ' << row.reads << ' ' << row.bytes;
            put(wire / "flight.window", window.str());
        }
        std::ostringstream report;
        if (detail || pilot) report.precision(17);
        report << "intervals " << count;
        for (size_t i = 0; i < count; ++i) report << ' ' << values[i];
#ifdef OPENNV_PRIVATE_TURNS
        pilot = nullptr;
        reached = frozen = false;
#endif
        return report.str();
    }
} intervals;

std::string obey(const std::string& order) {
    std::istringstream lines(order);
    std::string kind, line, said;
    std::getline(lines, kind);
#ifdef OPENNV_PRIVATE_TURNS
    if (kind == "door clock" && !intervals.pilot && !intervals.collecting) {
        doorway::Link link{};
        if (!link.read(lines)) return "invalid door";
        intervals.pilot = privateKeys::turns::arm(nullptr, &link);
        return intervals.pilot ? "door clock ready" : "private movement refused";
    }
    if (kind == "corner clock" && !intervals.pilot && !intervals.collecting) {
        corner::Site site{};
        if (!site.read(lines)) return "invalid site";
        intervals.pilot = privateKeys::turns::arm(&site);
        return intervals.pilot ? "corner clock ready" : "private movement refused";
    }
    if (kind == "turn clock" && !intervals.pilot && !intervals.collecting) {
        intervals.pilot = privateKeys::turns::arm();
        return intervals.pilot ? "turn clock ready" : "private movement refused";
    }
#else
    if (kind == "flight clock") {
        wchar_t flag[2] = {};
        if (intervals.pilot || intervals.collecting ||
            GetEnvironmentVariableW(L"FC_PRIVATE_WIRE", flag, 2) != 1 || flag[0] != L'1' ||
            GetEnvironmentVariableW(L"FC_ROUTE_CLOCK", flag, 2) != 1 || flag[0] != L'1') return "clock unavailable";
        std::string body((std::istreambuf_iterator<char>(lines)), {});
        intervals.pilot = flat::compile("private route", body.c_str());
        return intervals.pilot ? "flight clock ready" : "flight script did not compile";
    }
#endif
    if (kind == "console") {
        while (std::getline(lines, line)) if (!line.empty()) said += (console->run(line.c_str(), nullptr) ? "done: " : "refused: ") + line + "\n";
        return said;
    }
    if (kind == "picture") { std::getline(lines, line); return picture(line); }
    if (kind == "resolution") return film.resolution();
    if (kind == "film") { std::getline(lines, line); return film.start(line); }
    if (kind == "film capped" && intervals.pilot) { std::getline(lines, line); return film.start(line, true); }
    if (kind == "end film") { film.stop(); return "ended"; }
#ifdef OPENNV_PRIVATE_KEYS
    if (kind == "keys") return privateKeys::order(lines);
    if (kind == "key-state") return privateKeys::report();
#else
    if (kind == "keys") {                                // the keys that are down from now on, by their numbers
        std::memset(keysDown, 0, sizeof keysDown), keyboard = true;
        int key;
        while (lines >> key) if (key > 0 && key < 256) keysDown[key] = 0x80;
        return joined;
    }
#endif
    if (kind != "script" && kind != "start timing" && kind != "end timing" && kind != "start hitches" && kind != "end hitches"
        && kind != "start frames" && kind != "end frames") return "unknown kind: " + kind;
    std::string body((std::istreambuf_iterator<char>(lines)), {});
    Script* script = flat::compile("order", body.c_str());
    if (!script) return "does not compile";
    Element answer;
    if (!flat::call(script, answer)) return "did not run";
    const auto result = shown(answer, intervals.pilot != nullptr);
    if (result == "1" && kind == "start timing") return intervals.start();
    if (result == "1" && kind == "end timing") return intervals.finish();
    if (result == "1" && (kind == "start hitches" || kind == "start frames")) {
#ifdef OPENNV_PRIVATE_TURNS
        constexpr int choose = 0;                        // a door is through before two seconds are over
#else
        constexpr int choose = Hitches::CHOOSE_AFTER;
#endif
        const auto begun = intervals.start();
        return begun == "timing" ? hitches.start(game, choose, kind == "start frames" ? 0. : Hitches::LONG_FRAME) : begun;
    }
    if (result == "1" && (kind == "end hitches" || kind == "end frames")) { const auto times = intervals.finish(); hitches.finish(wire / "hitches.txt", place); return times; }
    return result;
}

void orders() {
    std::vector<fs::path> waiting;
    std::error_code wrong;
    for (auto& entry : fs::directory_iterator(wire / "in", wrong)) if (entry.path().extension() == ".txt") waiting.push_back(entry.path());
    std::sort(waiting.begin(), waiting.end());
    for (auto& path : waiting) {
        std::string order;
        {
            // A sharing violation may briefly prevent opening a published
            // file. Leave it queued for the next frame in that case.
            std::ifstream file(path, std::ios::binary);
            if (!file) continue;
            order.assign(std::istreambuf_iterator<char>(file), {});
            if (file.bad()) continue;
        }
        // Take ownership before executing even if another reader has the
        // file locked. An action must never be applied twice.
        if (!fs::remove(path, wrong)) continue;
        put(wire / "out" / path.filename(), obey(order));
    }
}

double seconds() {
    static const LARGE_INTEGER every = [] { LARGE_INTEGER f; QueryPerformanceFrequency(&f); return f; }();
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    return double(now.QuadPart) / double(every.QuadPart);
}

void frame() {
    static double before = seconds(), told = 0, slowest = 0;
    static unsigned frames = 0, since = 0;
    const double now = seconds();
    intervals.tick(now);
    slowest = std::max(slowest, now - before);
    film.frame();
    before = now;
    ++frames, ++since;
    if (!ready) return;
    orders();                                            // on every frame, for whoever steers the game waits on the answer
    before = seconds();
    if (now - told < .25) return;
    std::ostringstream text;
    text << "process " << GetCurrentProcessId() << "\nframe " << frames << "\nfps " << (told ? since / (now - told) : 0) << "\nslowest_ms " << slowest * 1000 << "\n";
    for (auto& field : fields) {
        Element value;
        text << field.name << " " << (field.script && flat::call(field.script, value) ? shown(value) : "unknown") << "\n";
    }
#ifdef OPENNV_PRIVATE_KEYS
    text << "keyboard " << privateKeys::report() << "\n";
#ifdef OPENNV_PRIVATE_TURNS
    text << "course " << (privateKeys::turns::failed ? "failed" : privateKeys::turns::done ? "done" :
        privateKeys::turns::armed ? "active" : "idle") << "\n";
#endif
#endif
    put(wire / "state.txt", text.str());
    told = now, slowest = 0, since = 0;
    before = seconds();
}

// Where in which program an address stands, if a program stands there.
std::string place(DWORD address) {
    MEMORY_BASIC_INFORMATION about;
    if (!VirtualQuery(reinterpret_cast<void*>(address), &about, sizeof about) || about.State != MEM_COMMIT || !(about.Protect & 0xF0)) return "";
    char name[MAX_PATH] = "", text[MAX_PATH + 40];
    if (about.Type == MEM_IMAGE) GetModuleFileNameA(static_cast<HMODULE>(about.AllocationBase), name, MAX_PATH);
    const char* last = strrchr(name, '\\');
    snprintf(text, sizeof text, "%s+%lX", last ? last + 1 : "?", address - (about.Type == MEM_IMAGE ? reinterpret_cast<DWORD>(about.AllocationBase) : 0));
    return text;
}

// Keep the first eight C++ exceptions and eight hardware faults separately.
// A handled startup exception must not exhaust the hardware-fault budget.
LONG CALLBACK fault(EXCEPTION_POINTERS* what) {
    static LONG cpp = 0, hardware = 0;
    const auto& e = *what->ExceptionRecord;
    if (e.ExceptionCode != EXCEPTION_ACCESS_VIOLATION && e.ExceptionCode != EXCEPTION_STACK_OVERFLOW && e.ExceptionCode != 0xE06D7363) return EXCEPTION_CONTINUE_SEARCH;
    if (InterlockedIncrement(e.ExceptionCode == 0xE06D7363 ? &cpp : &hardware) > 8) return EXCEPTION_CONTINUE_SEARCH;
    HMODULE module = nullptr;
    char name[MAX_PATH] = "?", text[600];
    GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, static_cast<char*>(e.ExceptionAddress), &module);
    if (module) GetModuleFileNameA(module, name, MAX_PATH);
    const int size = snprintf(text, sizeof text, "%08lX at %p, %s + %X, touching %08lX, eax %08lX ecx %08lX edx %08lX esi %08lX edi %08lX\r\n", e.ExceptionCode, e.ExceptionAddress, name,
        unsigned(static_cast<char*>(e.ExceptionAddress) - reinterpret_cast<char*>(module)), e.NumberParameters > 1 ? static_cast<unsigned long>(e.ExceptionInformation[1]) : 0ul,
        what->ContextRecord->Eax, what->ContextRecord->Ecx, what->ContextRecord->Edx, what->ContextRecord->Esi, what->ContextRecord->Edi);
    std::string callers;                                 // everything on the stack that lies behind a call
    const DWORD* stack = reinterpret_cast<const DWORD*>(what->ContextRecord->Esp);
    for (int k = 0, found = 0; k < 700 && found < 24; ++k) {
        DWORD value; BYTE before[6]; SIZE_T got;
        if (!ReadProcessMemory(GetCurrentProcess(), stack + k, &value, 4, &got)) break;
        const std::string where = value > 0x10000 ? place(value) : "";
        if (where.empty() || !ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(value - 6), before, 6, &got)) continue;
        if (before[1] == 0xE8 || before[4] == 0xFF || before[3] == 0xFF || before[0] == 0xFF) callers += "  " + where, ++found;
    }
    // What lies on top of the stack, and what each of it points to: this names the thing that the game had in hand.
    callers += "\r\n  stack";
    for (int k = 0; k < 96; ++k) {
        DWORD value, behind[4]; SIZE_T got;
        if (!ReadProcessMemory(GetCurrentProcess(), stack + k, &value, 4, &got)) break;
        char word[36];
        // Every record of the game keeps its number in its fourth word.
        if (value > 0x10000 && ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(value), behind, sizeof behind, &got)) snprintf(word, sizeof word, " %lX>%lX#%lX", value, behind[0], behind[3]);
        else snprintf(word, sizeof word, " %lX", value);
        callers += word;
    }
    callers += "\r\n";
    HANDLE file = CreateFileW((wire / "faults.txt").c_str(), FILE_APPEND_DATA, FILE_SHARE_READ, nullptr, OPEN_ALWAYS, 0, nullptr);
    DWORD written;
    if (file != INVALID_HANDLE_VALUE) WriteFile(file, text, DWORD(std::min(size, int(sizeof text) - 1)), &written, nullptr), WriteFile(file, callers.data(), DWORD(callers.size()), &written, nullptr), CloseHandle(file);
    return EXCEPTION_CONTINUE_SEARCH;
}

// When the game has not come round for three seconds, this says where its own thread stands: the place, then the callers found on its stack.
std::atomic<ULONGLONG> came = 0;
HANDLE game = nullptr;


DWORD WINAPI watch(void*) {
    for (int told = 0; told < 12;) {
        Sleep(3000);
        if (GetTickCount64() - came < 3000) continue;
        static DWORD stack[3000];
        CONTEXT at = {}; at.ContextFlags = CONTEXT_CONTROL | CONTEXT_INTEGER;
        SIZE_T size = 0;
        if (SuspendThread(game) == DWORD(-1)) return 0;
        GetThreadContext(game, &at);
        for (SIZE_T want = sizeof stack; want >= 1024 && !ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(at.Esp), stack, want, &size); want /= 2) size = 0;
        ResumeThread(game);                              // nothing above may ask for memory: the stopped thread may hold its lock
        std::ostringstream text;
        text << "quiet for " << (GetTickCount64() - came) / 1000 << " s at " << place(at.Eip);
        int callers = 0;
        for (SIZE_T k = 0; k < size / 4 && callers < 45; ++k) {
            BYTE before[6]; SIZE_T got;
            const std::string where = stack[k] > 0x10000 ? place(stack[k]) : "";
            if (where.empty() || !ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(stack[k] - 6), before, 6, &got)) continue;
            if (before[1] == 0xE8 || before[4] == 0xFF || before[3] == 0xFF || before[0] == 0xFF) text << " < " << where, ++callers;
        }
        std::ofstream(wire / "stuck.txt", std::ios::app) << text.str() << "\n";
        ++told;
    }
    return 0;
}

void __cdecl heard(Message* message) {
    came = GetTickCount64();
    if (intervals.pilot && (message->type == PreLoadGame || message->type == ExitMenu ||
        message->type == ExitGame || message->type == ExitGameConsole)) {
        intervals.pilot = nullptr;
        intervals.failed = true;
    }
    if (!game && message->type == MainLoop && DuplicateHandle(GetCurrentProcess(), GetCurrentThread(), GetCurrentProcess(), &game, 0, FALSE, DUPLICATE_SAME_ACCESS)) CloseHandle(CreateThread(nullptr, 0, watch, nullptr, 0, nullptr));
    if (message->type == DeferredInit) {
#ifdef OPENNV_PRIVATE_KEYS
        privateKeys::start();
#endif
        for (auto& field : fields) field.script = flat::compile(field.name, (std::string("begin function {}\nSetFunctionValue (") + field.text + ")\nend\n").c_str());
        ready = true;
    }
#ifdef OPENNV_PRIVATE_KEYS
    if (message->type == PreLoadGame || message->type == ExitMenu ||
        message->type == ExitGame || message->type == ExitGameConsole) privateKeys::release();
#endif
    if (message->type == MainLoop) frame();
}
}

extern "C" bool __cdecl NVSEPlugin_Query(const NVSE* nvse, PluginInfo* info) {
    info->infoVersion = 1, info->name = "OpenNV Wire", info->version = 1;
    return flat::knownRuntime(nvse);
}

extern "C" bool __cdecl NVSEPlugin_Load(const NVSE* nvse) {
    wchar_t folder[MAX_PATH] = {};
    if (!GetEnvironmentVariableW(L"OPENNV_WIRE", folder, MAX_PATH)) return true;
    wire = folder;
#ifdef OPENNV_PRIVATE_KEYS
    if (!privateKeys::worker()) return true;
#ifdef OPENNV_PRIVATE_TURNS
    if (!privateKeys::turns::enabled() || GetModuleHandleW(L"FCTestPicture.dll") || !privateKeys::attach()) return true;
#endif
#endif
    console = static_cast<Console*>(nvse->queryInterface(1));
    AddVectoredExceptionHandler(1, fault);
    CloseHandle(CreateThread(nullptr, 0, [](void*) -> DWORD { joined = joinDevices(); return 0; }, nullptr, 0, nullptr));      // waits by itself until the plugins are loaded
    return console && flat::start(nvse, "OpenNVWire", heard);
}
