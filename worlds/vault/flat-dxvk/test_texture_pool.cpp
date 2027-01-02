// Link against the same x86 objects as the DLL. This test has no device,
// game, driver, files or display. It exercises the real Windows views.
#include "util/util_unmap.h"
#include <windows.h>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

namespace {
using Pool = dxvk::MemoryFilePool;

void require(bool ok, const char* what) {
    if (!ok) {
        std::fprintf(stderr, "Texture pool failure: %s\n", what);
        std::exit(1);
    }
}

void empty(const Pool& pool) {
    const auto stats = pool.getStats();
    require(!stats.memoryAllocated && !stats.memoryUsed && !stats.memoryMapped &&
            !pool.viewBytes() && !pool.texturePressure(), "leaked backing or view");
}

void first(Pool& pool) {
    dxvk::MemoryFileRegion none, region(pool, 64);
    require(!none && bool(region), "first region must be valid, including allocation index zero");
    auto* ptr = region.map();
    require(ptr != nullptr && region.isMapped(), "first mapping");
    dxvk::MemoryFileRegion moved(std::move(region));
    require(!region && moved && moved.map() == ptr, "moved ownership");
}

// Fragment only this short-lived x86 test process. Reserve address space
// without committing any physical pages, then release it before retrying.
// A preceding slot puts the large region at a nonzero view offset.
void retry(Pool& pool) {
    dxvk::MemoryFileRegion pad(pool, 4096), large(pool, (8u << 20) + 64);
    void* holes[512]{};
    size_t count = 0;
    while (count < 512) {
        auto* reservation = VirtualAlloc(nullptr, 8u << 20, MEM_RESERVE, PAGE_NOACCESS);
        if (!reservation) break;
        holes[count++] = reservation;
    }
    const bool clean = !large.map() && !large.isMapped() && !pool.viewBytes() && !pool.getStats().memoryMapped;
    while (count) require(VirtualFree(holes[--count], 0, MEM_RELEASE) != FALSE, "address space release");
    require(clean, "failed map kept a reference or returned an offset from null");
    require(large.map() && large.isMapped(), "mapping retry");
}

struct Block {
    int id;
    uint32_t bytes;
    uint32_t seed;
    uint32_t* data;
    void verify() const {
        for (uint32_t i = 0; i < bytes / sizeof(uint32_t); ++i)
            require(data[i] == (seed ^ i), "overlap or stale mapping");
    }
};

Block create(Pool& pool, uint32_t bytes, uint32_t serial) {
    const auto id = pool.alloc(bytes);
    require(id >= 0, "allocation");
    auto* ptr = static_cast<uint32_t*>(pool.map(id));
    require(ptr && !(uintptr_t(ptr) & 63), "64-byte alignment");
    const auto extent = pool.viewBytes();
    require(ptr == pool.map(id) && extent == pool.viewBytes(), "repeated map changed the view");
    pool.unmap(id);
    require(extent == pool.viewBytes(), "premature unmap");
    const auto seed = serial * 0x9e3779b9u;
    for (uint32_t i = 0; i < bytes / sizeof(uint32_t); ++i)
        ptr[i] = seed ^ i;
    return {id, bytes, seed, ptr};
}

uint64_t test(bool packed) {
    Pool pool(packed);
    first(pool);
    empty(pool);
    retry(pool);
    empty(pool);
    constexpr uint32_t sizes[] = {
        64, 128, 1024, 2048, 2112, 4096, 4160, 16384, 16448, 21888,
        32768, 32832, 43712, 65536, 65600, 87424, 131136, 174784, 349568, 699072
    };
    constexpr size_t n = sizeof sizes / sizeof sizes[0];
    std::vector<Block> blocks;
    uint32_t serial = 1;
    for (unsigned i = 0; i < 12 * n; ++i)
        blocks.push_back(create(pool, sizes[i % n], serial++));
    blocks.push_back(create(pool, (16u << 20) + 64u, serial++)); // dedicated in packed mode
    const auto peak = pool.getStats().memoryAllocated;
    for (unsigned step = 0; step < 3; ++step) {
        const auto stats = pool.getStats();
        require(stats.memoryUsed == stats.memoryMapped && stats.memoryUsed <= stats.memoryAllocated
                && pool.viewBytes() >= stats.memoryMapped, "locked accounting");
        for (auto& block : blocks) {
            block.verify();
            pool.unmap(block.id);
        }
        require(!pool.getStats().memoryMapped && !pool.viewBytes(), "idle views");
        for (size_t i = step; i < blocks.size() - 1; i += 3) {
            pool.free(blocks[i].id);
            blocks[i] = create(pool, sizes[(i * 7 + step) % n], serial++);
            pool.unmap(blocks[i].id);
        }
        for (auto it = blocks.rbegin(); it != blocks.rend(); ++it) {
            it->data = static_cast<uint32_t*>(pool.map(it->id));
            require(it->data != nullptr, "remap after fragmentation");
            it->verify();
        }
    }
    for (auto& block : blocks) {
        pool.unmap(block.id);
        pool.free(block.id);
    }
    empty(pool);
    return peak;
}
}

int main() {
    static_assert(sizeof(void*) == 4);
    const auto stock = test(false), packed = test(true);
    require(packed < stock, "mixed backing cost");
    std::printf("x86 texture view and reuse checks passed. Mixed backing bytes %llu to %llu\n",
                static_cast<unsigned long long>(stock), static_cast<unsigned long long>(packed));
}
