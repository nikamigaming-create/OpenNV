#pragma once
#include <windows.h>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <thread>
#include <utility>
#include "cell_index.hpp"
#include "form_heap.hpp"
#include "../game-wire/flight_trace.hpp"

// Public New Vegas 1.4.0.525 Win32 ABI. CommonLibNV febc19fa
// (TESDataHandler, TESFile, TESWorldSpace, Offsets) and JohnnyGuitarNVSE
// de79e2fc (TESFile and TESWorldSpace). Call the game's own implementations.
// The cursor only visits the engine's current header and decoded chunks.
namespace cell_lookup {
using namespace land_index;
static_assert(sizeof(void*) == 4 && sizeof(int) == 4 && sizeof(float) == 4);
#if !defined(_M_IX86)
#error This plugin targets little-endian Win32 x86 only.
#endif

struct OffsetData {
    uint32_t* entries;
    float left, bottom, right, top;
    uint32_t base;
};
struct Node { void* value; Node* next; };
static_assert(sizeof(OffsetData) == 24 && offsetof(OffsetData, base) == 20);
static_assert(alignof(OffsetData) == 4 && sizeof(Node) == 8);

template<class T>
T field(const void* object, size_t offset) {
    T value;
    std::memcpy(&value, static_cast<const unsigned char*>(object) + offset, sizeof value);
    return value;
}

inline OffsetData* data(void* space, void* master) {
    using Get = OffsetData* (__thiscall*)(void*, void*);
    return reinterpret_cast<Get>(0x588A90)(space, master);
}

inline void* reader(void* master) {
    using ThreadFile = void* (__thiscall*)(void*);
    auto* file = reinterpret_cast<ThreadFile>(0x4739B0)(master);
    if (!file || file == master || field<void*>(file, 4) != master
        || field<uint8_t>(file, 0x299)) return nullptr; // conversion required
    return file;
}

struct Cursor {
    void* file;
    void* space;

    uint32_t length() const { return field<uint32_t>(file, 0x260); }
    uint32_t position() const { return field<uint32_t>(file, 0x264); }
    Header current() const { return field<Header>(file, 0x240); }
    // The engine can return a resolved WRLD ID with a file-local GRUP
    // label. Validate the local master ordinal, not just the low 24 bits.
    bool owns(uint32_t record, uint32_t label) const {
        if (record == label) return true;
        const auto loaded = field<uint32_t>(space, 0xC);
        if (record != loaded && label != loaded) return false;
        const auto local = record == loaded ? label : record;
        const auto ordinal = local >> 24;
        auto* master = field<void*>(file, 4);
        if (!master) return false;
        const auto count = field<uint32_t>(master, 0x3FC);
        if (count >= 255 || ordinal > count) return false;
        if (ordinal < count) {
            auto** masters = field<void**>(master, 0x400);
            if (!masters || !masters[ordinal]) return false;
            master = masters[ordinal];
        }
        const auto index = field<uint8_t>(master, 0x40C);
        return index != 255 && ((uint32_t(index) << 24) | (local & 0x00FFFFFFu)) == loaded;
    }
    bool selectWorld() const {
        using Find = bool (__thiscall*)(void*, void*);
        return reinterpret_cast<Find>(0x4734D0)(file, space);
    }
    bool next() const {
        using Next = bool (__thiscall*)(void*, bool);
        return reinterpret_cast<Next>(0x472150)(file, true);
    }
    bool skipGroup() const {
        using NextGroup = bool (__thiscall*)(void*);
        return reinterpret_cast<NextGroup>(0x473660)(file);
    }
    uint32_t slot(int32_t x, int32_t y) const {
        using Index = uint32_t (__thiscall*)(void*, void*, int32_t, int32_t);
        return reinterpret_cast<Index>(0x584530)(space, file, x, y);
    }
    bool coordinates(int32_t& x, int32_t& y) const {
        using Tag = uint32_t (__thiscall*)(void*);
        using NextChunk = bool (__thiscall*)(void*);
        using Read = bool (__thiscall*)(void*, void*, uint32_t);
        do {
            const auto code = reinterpret_cast<Tag>(0x4726B0)(file);
            if (!code) return false;
            if (code == grid) {
                const auto bytes = field<uint32_t>(file, 0x25C);
                if (bytes != 8 && bytes != 12) return false;
                int32_t values[3] = {};
                if (!reinterpret_cast<Read>(0x472890)(file, values, bytes)) return false;
                x = values[0];
                y = values[1];
                return true;
            }
        } while (reinterpret_cast<NextChunk>(0x4726F0)(file));
        return false;
    }
    bool find(int32_t x, int32_t y) const {
        using Find = bool (__thiscall*)(void*, void*, int32_t, int32_t);
        return reinterpret_cast<Find>(0x5854F0)(space, file, x, y);
    }
    bool matches(const Entry& e) const {
        return find(e.x, e.y) && position() == e.position && current().type == cell;
    }
};

struct Table {
    uint32_t ordinal;
    void* master;
    void* space;
    OffsetData* target;
    OffsetData original;
    Range bounds;
    Plan plan;
    uint32_t* installed = nullptr;
};

struct Batch {
    unsigned files = 0, existing = 0, unavailable = 0;
    unsigned skipped[unsigned(Status::Count)] = {};
    std::vector<Table> tables;

    bool collect() {
        auto* handler = *reinterpret_cast<unsigned char**>(0x11C3F2C);
        if (!handler) return false;
        files = field<unsigned>(handler, 0x218);
        if (!files || files > 255) return false;
        for (unsigned i = 0; i < files; ++i) {
            auto* master = field<void*>(handler, 0x21C + i * sizeof(void*));
            if (!master || !(field<unsigned>(master, 0x3E8) & 1)) continue;
            if (field<uint8_t>(master, 0x299) || field<uint8_t>(master, 0x40C) != i) {
                ++unavailable;
                continue;
            }
            void* file = nullptr;
            for (auto* node = reinterpret_cast<Node*>(handler + 0x10); node; node = node->next) {
                if (!node->value) continue;
                auto* target = data(node->value, master);
                if (!target) continue;
                if (target->entries) {
                    ++existing;
                    continue;
                }
                OffsetData original = *target;
                Range bounds;
                if (!Range::convert(original.left, bounds.minX) || !Range::convert(original.bottom, bounds.minY)
                    || !Range::convert(original.right, bounds.maxX) || !Range::convert(original.top, bounds.maxY)
                    || !bounds.slots()) {
                    ++skipped[unsigned(Status::NoRegion)];
                    continue;
                }
                if (!file) file = reader(master);
                if (!file || data(node->value, file) != target) {
                    ++unavailable;
                    break;
                }
                Cursor cursor{file, node->value};
                Plan plan;
                auto result = scan(cursor, bounds, original.base, plan);
                if (result != Status::Ready) {
                    ++skipped[unsigned(result)];
                    continue;
                }
                tables.push_back({i, master, node->value, target, original, bounds, std::move(plan)});
            }
        }
        return true;
    }
};

// DeferredInit only. On the game thread, recheck the owner and all bounds.
// Publish a complete, game-owned array into an empty slot. No pointers need
// to survive in this plugin. Never take a table back from the engine.
inline bool publish(Table& table) {
    auto* target = data(table.space, table.master);
    if (target != table.target || std::memcmp(target, &table.original, sizeof(OffsetData))) return false;
    const auto bytes = table.plan.offsets.size() * sizeof(uint32_t);
    auto* fresh = static_cast<uint32_t*>(FormHeap::allocate(bytes));
    if (!fresh) return false;
    std::memcpy(fresh, table.plan.offsets.data(), bytes);
    if (InterlockedCompareExchangePointer(reinterpret_cast<void* volatile*>(&target->entries), fresh, nullptr)) {
        FormHeap::release(fresh);
        return false;
    }
    table.installed = fresh;
    return true;
}

inline bool diagnostic(const wchar_t* name) {
    wchar_t option[2] = {};
    return flight_trace::timeline() && GetEnvironmentVariableW(name, option, 2) == 1 && option[0] == L'1';
}


// Query the same coordinates through the original entry point on both sides
// of publication. Private checks only. Read counts are process-wide.
struct Trial {
    uint32_t queries = 0;
    LONGLONG ticks = 0;
    uint64_t reads = 0;
    bool valid = false;

    void run(const Batch& batch, bool installed) {
        for (const auto& t : batch.tables) {
            if (installed && !t.installed) return;
            auto* file = reader(t.master);
            if (!file || data(t.space, file) != t.target) return;
            Cursor cursor{file, t.space};
            const auto& cells = t.plan.cells;
            const auto& offsets = t.plan.offsets;
            size_t hole = 0;
            while (hole < offsets.size() && offsets[hole]) ++hole;
            IO_COUNTERS first{}, last{};
            if (!GetProcessIoCounters(GetCurrentProcess(), &first)) return;
            const auto begin = flight_trace::now();
            for (auto i : {size_t(0), cells.size() / 2, cells.size() - 1}) {
                if (!cursor.matches(cells[i])) return;
                ++queries;
            }
            if (hole < offsets.size()) {
                const auto& b = t.bounds;
                const int32_t width = b.maxX - b.minX + 1;
                if (cursor.find(b.minX + int32_t(hole) % width, b.minY + int32_t(hole) / width)) return;
                ++queries;
            }
            ticks += flight_trace::now() - begin;
            if (!GetProcessIoCounters(GetCurrentProcess(), &last) || last.ReadOperationCount < first.ReadOperationCount)
                return;
            reads += last.ReadOperationCount - first.ReadOperationCount;
        }
        valid = queries != 0;
    }
};

// Only an explicitly requested, private test emits a copy. Never open an
// old file. The controller checks it against C# after exit and deletes it.
inline bool audit(const Batch& batch, uint32_t count) {
    wchar_t path[MAX_PATH] = {};
    const auto used = GetEnvironmentVariableW(L"OPENNV_WIRE", path, MAX_PATH);
    constexpr wchar_t suffix[] = L"\\cells.bin";
    if (!used || used > MAX_PATH - _countof(suffix) || wcscat_s(path, suffix)) return false;
    FILE* f = nullptr;
    if (_wfopen_s(&f, path, L"wbx") || !f) return false;
    const uint32_t header[] = {id('O','M','A','P'), 1, count};
    bool ok = std::fwrite(header, sizeof header, 1, f) == 1;
    for (unsigned i = 0; i < batch.files && ok; ++i) {
        uint32_t n = 0;
        for (const auto& t : batch.tables) if (t.ordinal == i && t.installed) ++n;
        ok = std::fwrite(&n, sizeof n, 1, f) == 1;
        for (const auto& t : batch.tables) {
            if (!ok || t.ordinal != i || !t.installed) continue;
            const auto& b = t.bounds;
            const uint32_t fields[] = {t.plan.root, t.original.base, uint32_t(b.minX), uint32_t(b.minY),
                                       uint32_t(b.maxX), uint32_t(b.maxY), b.slots()};
            ok = std::fwrite(fields, sizeof fields, 1, f) == 1
                && std::fwrite(t.installed, sizeof(uint32_t), b.slots(), f) == b.slots();
        }
    }
    return std::fclose(f) == 0 && ok;
}

// Read on one engine-managed file cursor per master. Join before returning
// control to the game. No asynchronous request, open save or live reference
// can outlast this work.
inline void start() {
    if (diagnostic(L"FC_SKIP_CELL_INDEX")) return;
    const auto begin = flight_trace::now();
    const bool requested = diagnostic(L"FC_CELL_AUDIT");
    Batch batch;
    Trial before, after;
    bool complete = false;
    try {
        std::thread worker([&] {
            try {
                complete = batch.collect();
                if (complete && requested) before.run(batch, false);
            }
            catch (...) { complete = false; }
        });
        worker.join();
    } catch (...) { complete = false; }

    unsigned count = 0, cells = 0, bytes = 0;
    if (complete) {
        for (auto& t : batch.tables) {
            if (!publish(t)) continue;
            ++count;
            cells += t.plan.cells.size();
            bytes += t.plan.offsets.size() * sizeof(uint32_t);
        }
    }
    LARGE_INTEGER rate;
    QueryPerformanceFrequency(&rate);
    const double ms = 1000. * double(flight_trace::now() - begin) / double(rate.QuadPart);
    if (requested && before.valid) {
        try {
            std::thread worker([&] { after.run(batch, true); });
            worker.join();
        } catch (...) { after.valid = false; }
    }
    const bool written = requested && before.valid && after.valid && before.queries == after.queries
        && audit(batch, count);
    FILE* log = nullptr;
    if (fopen_s(&log, "OpenNVSmoothLand.log", "a") || !log) return;
    std::fprintf(log, "cell index: %s tables %u cells %u bytes %u ms %.2f existing %u unavailable %u unpublished %zu",
                 complete ? "checked" : "unavailable", count, cells, bytes, ms, batch.existing, batch.unavailable,
                 batch.tables.size() - count);
    constexpr const char* names[] = {"ready", "bounds", "world", "group", "length", "gap", "nesting",
        "record", "coordinates", "outside", "slot", "duplicate", "empty", "lookup"};
    static_assert(_countof(names) == unsigned(Status::Count));
    for (unsigned i = 1; i < _countof(names); ++i)
        if (batch.skipped[i]) std::fprintf(log, " %s %u", names[i], batch.skipped[i]);
    if (requested) {
        std::fprintf(log, " audit %s lookups %u/%u ms %.3f/%.3f reads %llu/%llu", written ? "written" : "failed",
                     before.queries, after.queries, 1000. * double(before.ticks) / double(rate.QuadPart),
                     1000. * double(after.ticks) / double(rate.QuadPart), before.reads, after.reads);
    }
    std::fprintf(log, "\n");
    std::fclose(log);
}
} // namespace cell_lookup
