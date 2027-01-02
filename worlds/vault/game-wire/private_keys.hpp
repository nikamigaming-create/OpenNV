#pragma once
// Included only in the disposable flat worker build. Like tests/flat-picture.cpp,
// provide private DirectInput state and never forward any desktop key or mouse data.
namespace privateKeys {
probe::Key key;
DWORD thread = 0;
HWND window = nullptr;
bool installed = false;
bool notified = false;
Script* use = nullptr;
std::atomic<unsigned> otherThreads{0};

probe::Mode mode() {
    wchar_t flag[2]{};
    wchar_t option[16]{};
    const bool own = GetEnvironmentVariableW(L"FC_PRIVATE_WIRE", flag, 2) == 1 && flag[0] == L'1';
    const bool renderer = GetEnvironmentVariableW(L"FC_PRIVATE_RENDERER", nullptr, 0) != 0;
    if (GetEnvironmentVariableW(L"FC_PRIVATE_KEYS", option, 16) >= 16) return probe::Mode::Off;
    return probe::mode(own, renderer || flat::headsetLoaded(), option);
}

bool desktop() {
    std::wstring label;
    return projection::privateDesktop(label);
}

bool folder(const fs::path& path) {
    const DWORD flags = GetFileAttributesW(path.c_str());
    return flags != INVALID_FILE_ATTRIBUTES && (flags & FILE_ATTRIBUTE_DIRECTORY)
        && !(flags & FILE_ATTRIBUTE_REPARSE_POINT);
}

bool worker() {
    if (mode() == probe::Mode::Off || !desktop()) return false;
    wchar_t path[MAX_PATH]{};
    const auto count = GetModuleFileNameW(nullptr, path, MAX_PATH);
    if (!count || count >= MAX_PATH || !probe::layout(wire, path)) return false;
    for (auto parent = wire; parent != parent.root_path(); parent = parent.parent_path()) {
        if (!folder(parent)) return false;
    }
    const auto root = wire.parent_path();
    return folder(wire / "in") && folder(wire / "out") && folder(root / "game")
        && folder(root / "organizer") && folder(root / "organizer" / "profiles");
}

bool ownWindow() {
    if (!window || thread != GetCurrentThreadId() || mode() == probe::Mode::Off) return false;
    DWORD owner = 0;
    const auto ownerThread = GetWindowThreadProcessId(window, &owner);
    return probe::ownsWindow(desktop(), IsWindowVisible(window) != FALSE, owner, ownerThread,
                             GetCurrentProcessId(), thread);
}

bool mayNotify() {
    return mode() == probe::Mode::Activate && ownWindow() && window == film.gameWindow();
}

#ifdef OPENNV_PRIVATE_TURNS
#include "turn_input.hpp"
#endif

void release() {
#ifdef OPENNV_PRIVATE_TURNS
    turns::cancel();
#endif
    key.release();
}

HRESULT __stdcall state(void*, DWORD size, void* data) {
    if (!data) return DIERR_INVALIDPARAM;
#ifdef OPENNV_PRIVATE_TURNS
    if (thread == GetCurrentThreadId()) {
        turns::read(size, data);
        return DI_OK;
    }
#endif
    if (size != 256 || thread != GetCurrentThreadId()) {
        if (size == 256) ++otherThreads;
        std::memset(data, 0, size);
        return DI_OK;
    }
    const auto now = GetTickCount64();
    if (key.down(now) && !ownWindow()) release();
    key.read(data, now);
    return DI_OK;
}

HRESULT __stdcall noEvents(void*, DWORD, void*, DWORD* count, DWORD) {
    if (count) *count = 0;
    return DI_OK;
}

#ifdef OPENNV_PRIVATE_TURNS
std::atomic<unsigned> acquired{0};
HRESULT __stdcall privateAcquire(void*) {
    // The non-input desktop cannot acquire a physical input device. These
    // devices report only the disposable worker's state, including at startup.
    if (!desktop()) return DIERR_OTHERAPPHASPRIO;
    ++acquired;
    return DI_OK;
}
#endif

bool useTable(void** table) {
    // These methods are shared by DirectInput devices in this process.
    constexpr unsigned getState = 9;
    constexpr unsigned getEvents = 10;
#ifdef OPENNV_PRIVATE_TURNS
    constexpr unsigned first = 7; // Acquire
#else
    constexpr unsigned first = getState;
#endif
    const auto length = (getEvents + 1 - first) * sizeof(void*);
    DWORD previous = 0;
    if (!VirtualProtect(table + first, length, PAGE_READWRITE, &previous)) return false;
    table[getState] = reinterpret_cast<void*>(&state);
    table[getEvents] = reinterpret_cast<void*>(&noEvents);
#ifdef OPENNV_PRIVATE_TURNS
    table[first] = reinterpret_cast<void*>(&privateAcquire);
#endif
    DWORD ignored = 0;
    return VirtualProtect(table + first, length, previous, &ignored) != FALSE;
}

bool attach() {
    // Keep these two devices alive for the lifetime of the worker and its shared table.
    static IDirectInput8A* input = nullptr;
    static IDirectInputDevice8A* keyboard = nullptr;
    static IDirectInputDevice8A* mouse = nullptr;
    if (input) return keyboard && mouse;
    if (FAILED(DirectInput8Create(GetModuleHandleW(nullptr), DIRECTINPUT_VERSION, IID_IDirectInput8A,
                                  reinterpret_cast<void**>(&input), nullptr))) return false;
    if (FAILED(input->CreateDevice(GUID_SysKeyboard, &keyboard, nullptr)) ||
        FAILED(input->CreateDevice(GUID_SysMouse, &mouse, nullptr))) return false;
    auto keys = *reinterpret_cast<void***>(keyboard);
    auto pointer = *reinterpret_cast<void***>(mouse);
    return useTable(keys) && (keys == pointer || useTable(pointer));
}

void start() {
    if (thread || !worker() || GetModuleHandleW(L"FCTestPicture.dll")) return;
    thread = GetCurrentThreadId();
    window = film.gameWindow();
    if (!ownWindow()) return;
    use = flat::compile("private Use binding", R"NV(int iKey
begin function {}
SetFunctionValue 0
if MenuMode || GetController || IsControlDisabled 5 || IsControlPressed 5
    return
endif
let iKey := GetControl 5
if iKey > 0 && iKey < 255 && (IsKeyDisabled iKey) == 0
    SetFunctionValue iKey
endif
end)NV");
    if (!use || !attach()) return;
    installed = true;
    // Notify only the game's own graphics window, synchronously on its own thread.
    // This does not activate a desktop, move focus or deliver a key message.
    if (!mayNotify()) return;
    SendMessageA(window, WM_ACTIVATEAPP, TRUE, 0);
    if (!mayNotify()) return;
    SendMessageA(window, WM_ACTIVATE, WA_ACTIVE, 0);
    notified = true;
}

std::string order(std::istream& command) {
#ifdef OPENNV_PRIVATE_TURNS
    (void)command;
    return "private input refused";
#else
    if (!installed || !ownWindow() || window != film.gameWindow()) {
        release();
        return "private input refused";
    }
    command >> std::ws;
    const int binding = command.eof() ? 0 : static_cast<int>(flat::number(use));
    if (!key.request(command, binding, GetTickCount64())) return "private Use not ready";
    return "keys";
#endif
}

std::string report() {
    std::ostringstream text;
    text << "installed=" << installed << " guard=" << ownWindow() << " notified=" << notified
         << " other=" << otherThreads.load();
#ifdef OPENNV_PRIVATE_TURNS
    text << " acquired=" << acquired.load() << " keys=" << turns::keyPolls << " mouse=" << turns::mousePolls << " otherSizes=" << turns::unknownPolls
         << " held=" << turns::input.keys << " moves=" << turns::input.moves;
#else
    text << " " << key.report(GetTickCount64());
#endif
    return text.str();
}
}
