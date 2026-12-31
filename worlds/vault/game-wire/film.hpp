// A film of what the game draws, keys that nobody presses, and sound while the game lies behind everything. From the pinball table of
// Filthy Casuals (art/wire). Needs a "Surface" that lets go of itself, and "seconds()".
#pragma once
class Film {
    static constexpr int Turns = 3;
    bool pacedByRenderer = false;
    struct Head { unsigned width, height, slots, missed; long long written; };
    HANDLE mapping = nullptr;
    Head* head = nullptr;
    IDirect3DSurface9 *drawn[Turns] = {}, *read[Turns] = {};
    bool asked[Turns] = {};
    long long stamps[Turns] = {}, frames = 0;
    double due = 0;

    IDirect3DDevice9* device() {
        char* renderer = *reinterpret_cast<char**>(0x11C73B4);
        return renderer ? *reinterpret_cast<IDirect3DDevice9**>(renderer + 0x288) : nullptr;
    }
    char* slot(long long number) { return reinterpret_cast<char*>(head + 1) + size_t(number % head->slots) * (8 + size_t(head->width) * head->height * 4); }

    void hand(int turn) {
        D3DLOCKED_RECT rows;
        if (!asked[turn] || FAILED(read[turn]->LockRect(&rows, nullptr, D3DLOCK_READONLY))) {
            ++head->missed;
            return;
        }
        char* to = slot(head->written);
        std::memcpy(to, &stamps[turn], 8);
        for (unsigned y = 0; y < head->height; ++y) std::memcpy(to + 8 + size_t(y) * head->width * 4, static_cast<char*>(rows.pBits) + y * rows.Pitch, head->width * 4);
        read[turn]->UnlockRect();
        MemoryBarrier();
        ++head->written;
    }

public:
    std::string resolution() {
        Surface back;
        D3DSURFACE_DESC size{};
        auto dev = device();
        if (!dev || FAILED(dev->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &back.it)) ||
            FAILED(back.it->GetDesc(&size))) return "no backbuffer";
        return std::to_string(size.Width) + " " + std::to_string(size.Height);
    }
#ifdef OPENNV_PRIVATE_KEYS
    HWND gameWindow() {
        auto dev = device();
        D3DDEVICE_CREATION_PARAMETERS parameters{};
        if (!dev || FAILED(dev->GetCreationParameters(&parameters))) return nullptr;
        return parameters.hFocusWindow;
    }
#endif
    std::string start(const std::string& name, bool capped = false) {
        stop();
        auto dev = device();
        Surface back;
        D3DSURFACE_DESC size;
        if (!dev || FAILED(dev->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &back.it)) || FAILED(back.it->GetDesc(&size))) return "no picture";
        for (auto& it : drawn) if (FAILED(dev->CreateRenderTarget(size.Width, size.Height, D3DFMT_X8R8G8B8, D3DMULTISAMPLE_NONE, 0, FALSE, &it, nullptr))) return stop(), "no room on the card";
        for (auto& it : read) if (FAILED(dev->CreateOffscreenPlainSurface(size.Width, size.Height, D3DFMT_X8R8G8B8, D3DPOOL_SYSTEMMEM, &it, nullptr))) return stop(), "no room to read";
        // The UHD camera is deliberately opt-in. Keep its transfer ring
        // below 256 MiB in the game's 32-bit address space.
        wchar_t option[2]{};
        const bool uhd = capped && GetEnvironmentVariableW(L"FC_UHD_REEL", option, 2) == 1 && option[0] == L'1';
        if (capped && (size.Width != (uhd ? 3840u : 1280u) || size.Height != (uhd ? 2160u : 720u)))
            return stop(), "unexpected comparison size";
        pacedByRenderer = capped;
        const unsigned slots = capped && !uhd ? 24 : 8;
        const DWORD whole = sizeof(Head) + slots * (8 + size.Width * size.Height * 4);
        mapping = CreateFileMappingA(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, whole, name.c_str());
        head = mapping ? static_cast<Head*>(MapViewOfFile(mapping, FILE_MAP_ALL_ACCESS, 0, 0, 0)) : nullptr;
        if (!head) return stop(), "no shared memory";
        *head = {size.Width, size.Height, slots, 0, 0};
        frames = 0, due = 0;
        timeBeginPeriod(1);
        return std::to_string(size.Width) + " " + std::to_string(size.Height) + (capped ? " " + std::to_string(slots) : "");
    }
    void stop() {
        for (auto& it : drawn) if (it) it->Release(), it = nullptr;
        for (auto& it : read) if (it) it->Release(), it = nullptr;
        if (head) UnmapViewOfFile(head), head = nullptr, timeEndPeriod(1);
        if (mapping) CloseHandle(mapping), mapping = nullptr;
    }
    // Asks the card to copy the picture just drawn, and hands over the oldest copy, which it has finished by now. To ask for a picture and
    // read it at once would make the game wait until the card has drawn everything.
    void frame() {
        if (!head) return;
        auto dev = device();
        Surface back;
        if (!dev || FAILED(dev->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &back.it))) {
            ++head->missed;
            return;
        }
        LARGE_INTEGER now;
        QueryPerformanceCounter(&now);
        const int turn = int(frames % Turns);
        if (frames >= Turns) hand(turn);
        asked[turn] = SUCCEEDED(dev->StretchRect(back.it, nullptr, drawn[turn], nullptr, D3DTEXF_NONE)) &&
                      SUCCEEDED(dev->GetRenderTargetData(drawn[turn], read[turn]));
        stamps[turn] = now.QuadPart;
        ++frames;
        if (pacedByRenderer) return;
        constexpr double Every = 1. / 60;
        due += Every;
        if (due < seconds()) due = seconds();             // late: go on at once, or one long frame makes two
        while (due - seconds() > .002) Sleep(1);
        while (seconds() < due) YieldProcessor();
    }
} film;

// ---- the game lies outside the screen and not in front: it shall hear our keys, and be heard, all the same
template <class F> F swap(void* object, int entry, F ours) {
    void** place = *reinterpret_cast<void***>(object) + entry;
    DWORD was;
    VirtualProtect(place, 4, PAGE_READWRITE, &was);
    F theirs = reinterpret_cast<F>(*place);
    *place = reinterpret_cast<void*>(ours);
    VirtualProtect(place, 4, was, &was);
    return theirs;
}
#ifndef OPENNV_PRIVATE_KEYS
bool keyboard = false;
unsigned char keysDown[256];
using GetState = HRESULT(__stdcall*)(void*, DWORD, void*);
GetState getState;
HRESULT __stdcall ourState(void* device, DWORD size, void* to) {
    const HRESULT said = getState(device, size, to);
    if (!keyboard || size != 256) return said;
    if (FAILED(said)) std::memset(to, 0, 256);
    for (int k = 0; k < 256; ++k) static_cast<unsigned char*>(to)[k] |= keysDown[k];
    return DI_OK;
}
#endif
using CreateBuffer = HRESULT(__stdcall*)(void*, const DSBUFFERDESC*, IDirectSoundBuffer**, IUnknown*);
CreateBuffer createBuffer;
HRESULT __stdcall ourBuffer(void* sound, const DSBUFFERDESC* what, IDirectSoundBuffer** to, IUnknown* outer) {
    DSBUFFERDESC own{};
    std::memcpy(&own, what, std::min<size_t>(what->dwSize, sizeof own));
    if (!(own.dwFlags & DSBCAPS_PRIMARYBUFFER)) own.dwFlags = (own.dwFlags & ~DSBCAPS_STICKYFOCUS) | DSBCAPS_GLOBALFOCUS;
    return createBuffer(sound, &own, to, outer);
}
std::string joinDevices() {
    std::string said;
#ifndef OPENNV_PRIVATE_KEYS
    using MakeInput = HRESULT(__stdcall*)(HINSTANCE, DWORD, REFIID, void**, IUnknown*);
    const auto makeInput = reinterpret_cast<MakeInput>(GetProcAddress(LoadLibraryA("dinput8.dll"), "DirectInput8Create"));
    IDirectInput8A* input = nullptr;
    IDirectInputDevice8A* keys = nullptr;
    if (makeInput && SUCCEEDED(makeInput(GetModuleHandleA(nullptr), DIRECTINPUT_VERSION, IID_IDirectInput8A, reinterpret_cast<void**>(&input), nullptr)) &&
        SUCCEEDED(input->CreateDevice(GUID_SysKeyboard, &keys, nullptr))) getState = swap<GetState>(keys, 9, ourState), said += "keys ";
#endif
    using MakeSound = HRESULT(__stdcall*)(const GUID*, IDirectSound8**, IUnknown*);
    const auto makeSound = reinterpret_cast<MakeSound>(GetProcAddress(LoadLibraryA("dsound.dll"), "DirectSoundCreate8"));
    IDirectSound8* sound = nullptr;
    if (makeSound && SUCCEEDED(makeSound(nullptr, &sound, nullptr))) createBuffer = swap<CreateBuffer>(sound, 3, ourBuffer), said += "sound";
    return said;                                    // the devices stay: their tables are the game's as well
}
std::string joined;
