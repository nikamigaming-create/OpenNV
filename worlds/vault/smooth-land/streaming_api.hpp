#pragma once
#include <cstdint>
#include "../game-wire/flight_trace.hpp"

// New Vegas 1.4.0.525 only. Public game-side x86 ABI, no plugin internals.
// JohnnyGuitarNVSE de79e2fc, JG/internal/Game/Bethesda/
// IOManager.cpp, BSTaskManager.inl, ExteriorCellLoader.cpp, TES.cpp and
// TESObjectCELL.cpp. Layouts also described by CommonLibNV febc19fa.
// The loader remains the owner. Read on the game thread, never retain a cell.
namespace streaming {
static_assert(sizeof(void*) == 4);
using Count = unsigned (__thiscall*)(void*);
using Bucket = unsigned (__thiscall*)(void*, unsigned);
using CellAt = void* (__thiscall*)(void*, int, int);

inline void* io() { return *reinterpret_cast<void**>(0x1202D98); }
inline void* exterior() { return *reinterpret_cast<void**>(0x11C9618); }
inline unsigned char* game() { return *reinterpret_cast<unsigned char**>(0x11DEA10); }
inline unsigned tasks(void* loader) { return reinterpret_cast<Count>(0x4491F0)(loader); }

inline void beforeFrame() {
    if (!flight_trace::timeline()) return;
    auto* loader = io();
    if (loader) flight_trace::Span sample("LoadTasks", tasks(loader), true);
}

inline void observe(void* loader) {
    if (!flight_trace::timeline()) return;
    if (!loader || loader != io()) {
        flight_trace::Span bad("UnknownLoader", 0, true);
        return;
    }
    flight_trace::Span total("CellTasks", tasks(loader), true);
    flight_trace::Span urgent("Urgent", reinterpret_cast<Bucket>(0xC3E860)(loader, 0), true);
    flight_trace::Span post("FinishQueue", reinterpret_cast<Count>(0x446DA0)(loader), true);
    auto* cells = exterior();
    flight_trace::Span outside("QueuedCells", cells ? reinterpret_cast<Count>(0x5285A0)(cells) : 0, true);

    // Count outstanding critical references in the centre and adjacent
    // cells. Requests can finish during this sample. No count is authority
    // to attach anything or to exit the wait.
    auto* tes = game();
    if (!tes) return;
    auto* grid = *reinterpret_cast<const int**>(tes + 8);
    if (!grid || grid[3] < 3) return;
    uint64_t critical = 0;
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            auto* cell = reinterpret_cast<CellAt>(0x451900)(tes, grid[1] + i, grid[2] + j);
            if (cell) critical += reinterpret_cast<Count>(0x4FD400)(cell);
        }
    }
    flight_trace::Span nearby("NearbyCritical", critical, true);
}
} // namespace streaming
