#pragma once
#include "lines.hpp"
#include "cues.hpp"
#include <memory>
#include <windows.h>

namespace lines {
struct Archive {
    HANDLE file = INVALID_HANDLE_VALUE;
    unsigned pos = 0, size = 0;

    explicit Archive(const std::string& name) {
        file = CreateFileA(name.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                           FILE_ATTRIBUTE_NORMAL | FILE_FLAG_RANDOM_ACCESS, nullptr);
        LARGE_INTEGER length{};
        if (file != INVALID_HANDLE_VALUE && GetFileSizeEx(file, &length) &&
            length.QuadPart > 0 && length.QuadPart < 0x100000000LL) size = length.LowPart;
    }
    Archive(const Archive&) = delete;
    Archive& operator=(const Archive&) = delete;
    ~Archive() { if (file != INVALID_HANDLE_VALUE) CloseHandle(file); }
    bool seek(unsigned to) {
        LARGE_INTEGER offset{};
        offset.QuadPart = to;
        if (to > size || !SetFilePointerEx(file, offset, nullptr, FILE_BEGIN)) return false;
        pos = to;
        return true;
    }
    bool skip(unsigned bytes) { return bytes <= size - pos && seek(pos + bytes); }
    bool read(void* out, unsigned bytes) {
        DWORD n = 0;
        if (bytes > size - pos || !ReadFile(file, out, bytes, &n, nullptr) || n != bytes) return false;
        pos += bytes;
        return true;
    }
};

// The public libvorbisfile callback interface, using only the decoder
// already loaded by the game. No DLL search or access to the user's profile.
struct Callbacks {
    size_t (__cdecl* read)(void*, size_t, size_t, void*);
    int (__cdecl* seek)(void*, std::int64_t, int);
    int (__cdecl* close)(void*);
    long (__cdecl* tell)(void*);
};
inline size_t __cdecl bytes(void* dst, size_t len, size_t count, void* input) {
    auto& data = *static_cast<Memory*>(input);
    if (!len || data.pos >= data.size) return 0;
    count = std::min(count, (data.size - data.pos) / len);
    return data.read(dst, unsigned(count * len)) ? count : 0;
}

template<class T> T function(HMODULE module, const char* name) {
    FARPROC symbol = GetProcAddress(module, name);
    T fn;
    static_assert(sizeof(fn) == sizeof(symbol));
    std::memcpy(&fn, &symbol, sizeof(fn));
    return fn;
}

inline bool decode(Memory stream, dispatch::Wave& wave) {
    HMODULE decoder = GetModuleHandleA("libvorbisfile.dll");
    if (!decoder) return false;
    const auto open = function<int (__cdecl*)(void*, void*, const char*, long, Callbacks)>(decoder, "ov_open_callbacks");
    const auto clear = function<int (__cdecl*)(void*)>(decoder, "ov_clear");
    const auto read = function<long (__cdecl*)(void*, char*, int, int, int, int, int*)>(decoder, "ov_read");
    struct Info { int version, channels; long hz; };
    const auto info = function<const Info* (__cdecl*)(void*, int)>(decoder, "ov_info");
    if (!open || !clear || !read || !info) return false;
    // Reserve aligned space for the decoder's opaque OggVorbis_File. The
    // decoder owns the contents. The game uses the x86 Vorbis ABI.
    auto state = std::make_unique<std::uint64_t[]>(8192);
    if (open(&stream, state.get(), nullptr, 0, {bytes, nullptr, nullptr, nullptr})) return false;
    std::unique_ptr<void, decltype(clear)> guard(state.get(), clear);
    const Info* format = info(state.get(), -1);
    if (!format || format->version || format->channels != 1 || format->hz < 8000 || format->hz > 48000)
        return false;
    wave.sampleRate = unsigned(format->hz);
    wave.channels = 1;
    wave.file.clear();
    unsigned char temp[8192];
    for (;;) {
        int streamIndex = 0;
        const long n = read(state.get(), reinterpret_cast<char*>(temp), sizeof(temp), 0, 2, 1, &streamIndex);
        if (n == 0) break;
        if (n < 0 || n > long(sizeof(temp)) || n % 2 || streamIndex ||
            wave.file.size() + size_t(n) > wave.sampleRate * 20) return false;
        wave.file.insert(wave.file.end(), temp, temp + n);
    }
    wave.offset = 0;
    wave.size = unsigned(wave.file.size());
    return wave.frames() > wave.sampleRate / 2;
}

inline int play(const std::string& name, unsigned slot, dispatch::Wave& wave) {
    static Index index;
    static unsigned knownLength = 0;
    if (slot >= index.size()) return -10;
    Archive archive(name);
    if (!archive.size) return -11;
    if (knownLength != archive.size) {
        if (!lookup(archive, index)) return -12;
        knownLength = archive.size;
    }
    const auto span = index[slot];
    if (!span.bytes || !archive.seek(span.offset)) return -13;
    std::vector<unsigned char> compressed(span.bytes);
    if (!archive.read(compressed.data(), span.bytes) || std::memcmp(compressed.data(), "OggS", 4)) return -14;
    if (!GetModuleHandleA("libvorbisfile.dll")) return -15;
    if (!decode({compressed.data(), span.bytes, 0}, wave)) return -16;
    return 1;
}
}
