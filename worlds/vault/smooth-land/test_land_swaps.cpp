#include "land_swaps.hpp"
#include <cassert>
#include <cstdlib>
#include <cstdio>

struct TestHeap {
    static inline unsigned outstanding = 0;
    static inline bool deny = false;
    static void* allocate(uint32_t bytes) {
        if (deny) return nullptr;
        void* block = std::malloc(bytes);
        assert(block);
        ++outstanding;
        return block;
    }
    static void release(void* block) {
        assert(block && outstanding);
        --outstanding;
        std::free(block);
    }
};

int main() {
    using terrain::Look;
    terrain::Swaps<TestHeap> table;
    int keys[99]{};
    assert(table.look(keys, 0) == Look::Unwatched);
    TestHeap::deny = true;
    assert(!table.begin() && table.failures() == 1);
    TestHeap::deny = false;
    assert(table.begin());
    assert(table.look(nullptr, 0) == Look::Unwatched);
    for (int i = 0; i < 32; ++i) assert(table.look(keys + i, 0) == Look::Begun);
    TestHeap::deny = true;
    assert(table.look(keys + 32, 0) == Look::Unwatched);
    assert(table.failures() == 2 && table.watched(keys, 1));
    TestHeap::deny = false;
    for (int i = 32; i < 99; ++i) assert(table.look(keys + i, 0) == Look::Begun);
    assert(table.peak() == 99 && TestHeap::outstanding == 1);
    for (int& key : keys) {
        assert(table.look(&key, 0) == Look::Waiting);
        assert(table.look(&key, 1) == Look::Waiting);
        assert(table.look(&key, 2) == Look::Over);
        assert(!table.watched(&key, 2));
    }
    assert(table.look(keys, UINT32_MAX) == Look::Begun);
    assert(table.look(keys, 0) == Look::Waiting);
    assert(table.look(keys, 1) == Look::Over);
    assert(table.look(keys, 2) == Look::Begun);
    assert(!table.watched(keys, 603));
    assert(table.look(keys, 603) == Look::Begun);
    assert(table.begin() && !table.watched(keys, 604));
    assert(table.look(keys, 604) == Look::Begun);
    table.end();
    table.end();
    assert(!table.watched(keys, 605) && TestHeap::outstanding == 0);
    assert(table.begin() && table.look(keys, 606) == Look::Begun);
    table.end();
    assert(!TestHeap::outstanding);
    std::puts("Smooth Land swap ownership, growth, failure and load transitions passed");
}
