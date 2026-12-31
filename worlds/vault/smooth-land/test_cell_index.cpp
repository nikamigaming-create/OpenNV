#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "cell_lookup.hpp"
#include <cassert>
#include <cstdio>
#include <limits>

namespace {
using namespace land_index;

template<class T>
void put(unsigned char* object, size_t offset, T value) {
    std::memcpy(object + offset, &value, sizeof value);
}

void checkOwner() {
    unsigned char worldForm[16] = {}, file[8] = {}, master[0x410] = {}, first[0x410] = {};
    void* parents[] = {first};
    put(file, 4, static_cast<void*>(master));
    put(master, 0x3FC, 1u);
    put(master, 0x400, parents);
    put(master, 0x40C, uint8_t(8));
    put(first, 0x40C, uint8_t(5));
    cell_lookup::Cursor cursor{file, worldForm};
    put(worldForm, 0xC, 0x08001234u);
    assert(cursor.owns(0x08001234, 0x01001234));
    assert(cursor.owns(0x01001234, 0x08001234));
    assert(!cursor.owns(0x08001234, 0x02001234));
    assert(!cursor.owns(0x08001234, 0x00001234));
    assert(!cursor.owns(0x08001234, 0x01004321));
    assert(!cursor.owns(0x05001234, 0x00001234));
    put(worldForm, 0xC, 0x05001234u);
    assert(cursor.owns(0x05001234, 0x00001234));
    put(master, 0x400, static_cast<void**>(nullptr));
    assert(!cursor.owns(0x05001234, 0x00001234));
}

// An engine-shaped cursor. The last group ends at EOF. A reader must
// never step into a child group or require another record after the world.
struct SimulatedFile {
    struct Row {
        uint32_t at;
        Header h;
        int32_t x = 0, y = 0;
    };
    Row rows[10] = {
        {100, {world, 16, 0, 12, 0, 0}},
        {140, {group, 276, 12, 1, 0, 0}},
        {164, {cell, 8, 0x400, 13, 0, 0}},
        {196, {group, 48, 13, 6, 0, 0}},
        {244, {group, 172, 0, 4, 0, 0}},
        {268, {group, 148, 0, 5, 0, 0}},
        {292, {cell, 14, 0, 14, 0, 0}, -1, -2},
        {330, {group, 24, 14, 6, 0, 0}},
        {354, {cell, 14, 0, 15, 0, 0}, 1, 2},
        {392, {group, 24, 15, 6, 0, 0}},
    };
    unsigned cursor = 0;
    bool readable = true, goodSlot = true, agreement = true;
    uint32_t length() const { return 416; }
    bool selectWorld() { cursor = 0; return true; }
    bool owns(uint32_t record, uint32_t label) const { return record == label; }
    Header current() const { return rows[cursor].h; }
    uint32_t position() const { return rows[cursor].at; }
    bool next() {
        assert(current().type != group || current().form != 6);
        return ++cursor < 10;
    }
    bool skipGroup() {
        assert(current().type == group && current().form == 6);
        return ++cursor < 10;
    }
    bool coordinates(int32_t& x, int32_t& y) const {
        x = rows[cursor].x;
        y = rows[cursor].y;
        return readable;
    }
    uint32_t slot(int32_t x, int32_t y) const {
        return goodSlot ? (x + 1) + (y + 2) * 3 : UINT32_MAX;
    }
    bool matches(const Entry& e) const {
        return agreement && (e.position == 292 || e.position == 354);
    }
};

Status examine(SimulatedFile file, Range bounds = {-1, -2, 1, 2}) {
    Plan plan;
    const auto status = scan(file, bounds, 100, plan);
    if (status == Status::Ready) {
        assert(plan.root == 100 && plan.cells.size() == 2);
        std::vector<uint32_t> expected(15, 0);
        expected[0] = 292 - 100;
        expected[14] = 354 - 100;
        assert(plan.offsets == expected);
    }
    return status;
}
}

int main() {
    checkOwner();
    int32_t c;
    assert(Range::convert(-4097.f, c) && c == -2);
    assert(Range::convert(-4096.f, c) && c == -1);
    assert(Range::convert(-1.f, c) && c == -1);
    assert(Range::convert(4095.f, c) && c == 0);
    assert(Range::convert(4096.f, c) && c == 1);
    assert(!Range::convert(std::numeric_limits<float>::quiet_NaN(), c));
    assert(!Range::convert(134217728.f, c));
    assert(examine({}) == Status::Ready);
    {
        SimulatedFile sparse;
        sparse.rows[6].x = -4;
        sparse.rows[6].y = -5;
        sparse.rows[8].x = 4;
        sparse.rows[8].y = 5;
        struct Wide : SimulatedFile {
            uint32_t slot(int32_t x, int32_t y) const { return (x + 4) + (y + 5) * 9; }
        } wide{sparse};
        Plan plan;
        assert(scan(wide, {-4, -5, 4, 5}, 100, plan) == Status::Ready);
        assert(plan.offsets.size() == 99 && plan.offsets.front() == 192 && plan.offsets.back() == 254);
        assert(plan.offsets[49] == 0 && plan.offsets.size() * sizeof(uint32_t) > wide.rows[1].h.size);
    }
    assert(examine({}, {1, 0, -5, 0}) == Status::NoRegion);
    assert(examine({}, {-32768, -32768, 32767, 32767}) == Status::NoRegion);
    assert(examine({}, {-1, -2, 1, 1}) == Status::OutsideGrid);
    SimulatedFile f;
    f.rows[1].h.flags++;
    assert(examine(f) == Status::MissingGroup);
    f = {};
    f.rows[1].h.size = UINT32_MAX;
    assert(examine(f) == Status::OutsideFile);
    f = {};
    f.rows[4].h.size++;
    assert(examine(f) == Status::BadGroup);
    f = {};
    f.rows[6].at++;
    assert(examine(f) == Status::Truncated);
    f = {};
    f.rows[6].h.type = grid;
    assert(examine(f) == Status::UnknownForm);
    f = {};
    f.readable = false;
    assert(examine(f) == Status::MissingGrid);
    f = {};
    f.goodSlot = false;
    assert(examine(f) == Status::BadSlot);
    f = {};
    f.rows[8].x = -1;
    f.rows[8].y = -2;
    assert(examine(f) == Status::Duplicate);
    f = {};
    f.agreement = false;
    assert(examine(f) == Status::Disagreement);
    std::puts("Cell lookups verified with synthetic native cursor");
}
