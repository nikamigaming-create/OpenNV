#pragma once
#include <cmath>
#include <cstdint>
#include <vector>

// Visit one native world group in file order. Only the engine opens the
// master and decodes fields. Skip child groups as units. Never read a save,
// construct a cell, mutate references, or replace the game's loader.
namespace land_index {
constexpr uint32_t id(char a, char b, char c, char d) {
    return uint32_t(a) | uint32_t(b) << 8 | uint32_t(c) << 16 | uint32_t(d) << 24;
}
constexpr uint32_t group = id('G','R','U','P'), world = id('W','R','L','D');
constexpr uint32_t cell = id('C','E','L','L'), grid = id('X','C','L','C');

// Public TESFile current header, not an on-disk loader. GRUP aliases
// flags with its label and form with its group type.
struct Header {
    uint32_t type, size, flags, form, stamp, version;
};
static_assert(sizeof(Header) == 24 && alignof(Header) == 4);

struct Range {
    int32_t minX, minY, maxX, maxY;
    // World extents are in game units, before conversion to grid coordinates.
    static bool convert(float units, int32_t& cellCoord) {
        if (!std::isfinite(units) || units < -134217728.f || units >= 134217728.f) return false;
        const int32_t v = static_cast<int32_t>(units);
        cellCoord = v / 4096 - ((v < 0 && v % 4096) ? 1 : 0);
        return true;
    }
    bool contains(int32_t x, int32_t y) const {
        return x >= minX && x <= maxX && y >= minY && y <= maxY;
    }
    uint32_t slot(int32_t x, int32_t y) const {
        // Only after slots() and contains() validated this rectangle.
        return uint32_t(y - minY) * uint32_t(maxX - minX + 1) + uint32_t(x - minX);
    }
    uint32_t slots() const {
        if (minX > maxX || minY > maxY) return 0;
        const uint64_t width = int64_t(maxX) - minX + 1, height = int64_t(maxY) - minY + 1;
        if (width > (UINT32_MAX / sizeof(uint32_t)) / height) return 0;
        return static_cast<uint32_t>(width * height);
    }
};

struct Entry {
    int32_t x, y;
    uint32_t slot, position;
};

enum class Status {
    Ready, NoRegion, BadWorld, MissingGroup, OutsideFile, Truncated, BadGroup,
    UnknownForm, MissingGrid, OutsideGrid, BadSlot, Duplicate, Empty, Disagreement, Count
};

struct Plan {
    uint32_t root = 0;
    std::vector<Entry> cells;
    std::vector<uint32_t> offsets;
};

template<class Reader>
Status scan(Reader& file, Range bounds, uint32_t base, Plan& plan) {
    plan = {};
    const auto count = bounds.slots();
    if (!count || count > file.length() / sizeof(uint32_t)) return Status::NoRegion;
    if (!file.selectWorld() || file.current().type != world) return Status::BadWorld;
    plan.root = file.position();
    const auto root = file.current();
    const auto owner = root.form;
    if (root.flags & (0x20 | 0x1000)) return Status::BadWorld;
    if (!file.next()) return Status::MissingGroup;
    const auto main = file.current();
    if (main.type != group || main.form != 1 || !file.owns(owner, main.flags)) return Status::MissingGroup;
    const auto begin = file.position();
    if (begin > file.length() || main.size < sizeof(Header) || main.size > file.length() - begin)
        return Status::OutsideFile;
    const auto end = begin + main.size;
    if (begin <= plan.root || begin - plan.root < sizeof(Header)
        || begin - plan.root - sizeof(Header) != root.size) return Status::MissingGroup;
    if (base != plan.root) return Status::NoRegion;
    uint32_t limits[3] = {end};
    unsigned depth = 0;
    uint32_t expected = begin + sizeof(Header);
    bool skip = false;
    while (expected < end) {
        if (!(skip ? file.skipGroup() : file.next())) return Status::Truncated;
        const auto at = file.position();
        if (at != expected || at > limits[depth]) return Status::Truncated;
        while (depth && at == limits[depth]) --depth;
        const auto h = file.current();
        const auto remaining = limits[depth] - at;
        if (remaining < sizeof(Header)) return Status::Truncated;
        expected = at + sizeof(Header);
        skip = false;
        // Group sizes include the header. A record size excludes it.
        if (h.type == group) {
            if (h.size < sizeof(Header) || h.size > remaining) return Status::BadGroup;
            if (h.form == 6) {
                expected = at + h.size;
                skip = true;
            } else if (depth < 2 && h.form == 4 + depth) {
                limits[++depth] = at + h.size;
            } else {
                return Status::BadGroup;
            }
        } else {
            if (h.type != cell || h.size > remaining - sizeof(Header)) return Status::UnknownForm;
            expected += h.size;
            if (h.flags & (0x20 | 0x1000 | 0x40000)) return Status::UnknownForm;
            if (!depth && (h.flags & 0x400)) continue; // Persistent world cell has no grid position.
            if (depth != 2) return Status::BadGroup;
            int32_t x, y;
            if (!file.coordinates(x, y)) return Status::MissingGrid;
            if (!bounds.contains(x, y)) return Status::OutsideGrid;
            const auto key = file.slot(x, y);
            if (key >= count || key != bounds.slot(x, y) || at <= base) return Status::BadSlot;
            // A tiny override can inherit a whole world's extent. Negative
            // lookups matter here too. Skip allocation for empty groups.
            if (plan.offsets.empty()) plan.offsets.resize(count);
            if (plan.offsets[key]) return Status::Duplicate;
            plan.offsets[key] = at - base;
            plan.cells.push_back({x, y, key, at});
        }
    }
    if (plan.cells.empty()) return Status::Empty;
    // Ask the unmodified game to find representative cells by itself.
    for (auto i : {size_t(0), plan.cells.size() / 2, plan.cells.size() - 1}) {
        const auto& e = plan.cells[i];
        if (!file.matches(e)) return Status::Disagreement;
    }
    return Status::Ready;
}
} // namespace land_index
