#pragma once
// Local diagnostics shared by the game plugin and the flat renderer. Each DLL writes its own
// fixed-size file on the private wire. No names of game objects, pointers or pixels cross over.
#include <windows.h>
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace flight_trace {
constexpr unsigned capacity = 65536;
// Version 2. Keep the immutable clock, the interlocked cursor and each
// producer's record on separate lines. The mapping is allocation-granularity
// aligned on Windows. The wire reader checks every offset, size and version.
struct alignas(64) Event {
    volatile LONG committed;
    DWORD thread;
    LONGLONG begin, end;
    char label[32];
    uint64_t detail;
};
struct Timeline {
    DWORD version, pid;
    LONGLONG frequency;
    BYTE clockPadding[48];
    alignas(64) volatile LONG reserved;
    DWORD limit;
    BYTE cursorPadding[56];
    Event events[capacity];
};
static_assert(alignof(Event) == 64 && sizeof(Event) == 64 && offsetof(Event, detail) == 56);
static_assert(offsetof(Timeline, reserved) == 64 && offsetof(Timeline, events) == 128);
static_assert(sizeof(Timeline) == 128 + capacity * sizeof(Event));

inline bool enabled() {
    wchar_t flag[2] = {};
    return GetEnvironmentVariableW(L"FC_PRIVATE_WIRE", flag, 2) == 1 && flag[0] == L'1'
        && GetEnvironmentVariableW(L"FC_FLIGHT_TRACE", flag, 2) == 1 && flag[0] == L'1';
}

inline Timeline* open(const wchar_t* name) {
    if (!enabled()) return nullptr;
    wchar_t path[MAX_PATH] = {};
    const auto used = GetEnvironmentVariableW(L"OPENNV_WIRE", path, MAX_PATH);
    if (!used || used + 1 + wcslen(name) >= MAX_PATH || wcscat_s(path, L"\\") || wcscat_s(path, name)) return nullptr;
    HANDLE file = CreateFileW(path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ, nullptr, CREATE_NEW,
                              FILE_ATTRIBUTE_TEMPORARY, nullptr);
    if (file == INVALID_HANDLE_VALUE) return nullptr;
    HANDLE section = CreateFileMappingW(file, nullptr, PAGE_READWRITE, 0, sizeof(Timeline), nullptr);
    CloseHandle(file);
    if (!section) return nullptr;
    auto* result = static_cast<Timeline*>(MapViewOfFile(section, FILE_MAP_WRITE, 0, 0, sizeof(Timeline)));
    CloseHandle(section);
    if (!result) return nullptr;
    LARGE_INTEGER rate;
    QueryPerformanceFrequency(&rate);
    result->version = 2;
    result->pid = GetCurrentProcessId();
    result->frequency = rate.QuadPart;
    result->limit = capacity;
    return result;
}

// Like the device, keep the view alive until process exit. Never unmap under another producer.
inline Timeline* timeline() {
#ifdef OPENNV_FLAT_DXVK
    static Timeline* const log = open(L"dxvk.events");
#else
    static Timeline* const log = open(L"land.events");
#endif
    return log;
}

inline LONGLONG now() {
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return t.QuadPart;
}

inline void record(Timeline* log, LONGLONG begin, LONGLONG end, const char* label, uint64_t detail, bool always) {
    // Ignore short calls except at explicit frame or work boundaries.
    if (!always && (end - begin) * 2000 < log->frequency) return;
    const auto id = static_cast<unsigned>(InterlockedIncrement(&log->reserved));
    if (!id || id > capacity) return;  // The reader rejects overflow, never wraps.
    auto& e = log->events[id - 1];
    e.thread = GetCurrentThreadId();
    e.begin = begin;
    e.end = end;
    e.detail = detail;
    strcpy_s(e.label, label);
    InterlockedExchange(&e.committed, static_cast<LONG>(id));
}

class Span {
public:
    template<size_t N>
    explicit Span(const char (&what)[N], uint64_t detail = 0, bool always = false)
      : log_(timeline()), begin_(log_ ? now() : 0), label_(what), detail_(detail), always_(always) {
        static_assert(N <= sizeof(Event::label));
    }
    Span(const Span&) = delete;
    Span& operator=(const Span&) = delete;
    ~Span() {
        if (log_) record(log_, begin_, now(), label_, detail_, always_);
    }
private:
    Timeline* log_;
    LONGLONG begin_;
    const char* label_;
    uint64_t detail_;
    bool always_;
};
} // namespace flight_trace
