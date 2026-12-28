// Looks for the backpack of Kupo's headset mod on this PC. Nothing of it comes with us: without that mod there is no backpack.
#pragma once
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <string>

namespace finder {
constexpr const char *Kupos = "NVVR\\Pack\\pack.nif", *Ours = "FCBackpack\\pack.nif";       // under Data\Meshes

inline bool there(const std::wstring& path) { const DWORD a = GetFileAttributesW(path.c_str()); return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY); }
inline bool there(const std::string& path) { const DWORD a = GetFileAttributesA(path.c_str()); return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY); }

// The folder in which a mod manager keeps all mods, seen from where this file really lies. Empty when there is none.
inline std::wstring modsFolder(HMODULE self) {
    wchar_t text[1024];
    if (!GetModuleFileNameW(self, text, 1024)) return {};
    const HANDLE file = CreateFileW(text, 0, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, 0, nullptr);
    if (file == INVALID_HANDLE_VALUE) return {};
    const DWORD length = GetFinalPathNameByHandleW(file, text, 1024, FILE_NAME_NORMALIZED);
    CloseHandle(file);
    if (!length || length >= 1024) return {};
    std::wstring path = text;
    for (int up = 0; up < 4; ++up) {                                                         // the file, Plugins, NVSE, our mod
        const auto cut = path.find_last_of(L'\\');
        if (cut == path.npos) return {};
        path.resize(cut);
    }
    return path;
}

// The model's path under Meshes, or nothing. ``data`` is the game's Data folder, with a backslash at its end.
inline std::string pack(HMODULE self, const std::string& data) {
    const std::string meshes = data + "Meshes\\", copy = meshes + Ours;
    if (there(meshes + Kupos)) return Kupos;
    const std::wstring mods = modsFolder(self);
    WIN32_FIND_DATAW one{};
    const HANDLE all = mods.empty() ? INVALID_HANDLE_VALUE : FindFirstFileW((mods + L"\\*").c_str(), &one);
    std::wstring found;
    if (all != INVALID_HANDLE_VALUE) {
        do {
            if (!(one.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || one.cFileName[0] == L'.') continue;
            const std::wstring path = mods + L"\\" + one.cFileName + L"\\Meshes\\NVVR\\Pack\\pack.nif";
            if (there(path)) found = path;
        } while (found.empty() && FindNextFileW(all, &one));
        FindClose(all);
    }
    if (found.empty()) { DeleteFileA(copy.c_str()); return {}; }                             // the mod is gone, and with it what we borrowed
    CreateDirectoryA((meshes + "FCBackpack").c_str(), nullptr);
    const std::wstring to(copy.begin(), copy.end());
    return CopyFileW(found.c_str(), to.c_str(), FALSE) ? Ours : "";
}
}
