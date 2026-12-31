#include "texture_chunks.hpp"
#include <cstdio>
#include <cstdlib>
#include <initializer_list>

namespace {
using namespace opennv;
constexpr uint32_t MiB = 1024 * 1024, maximum = 256 * MiB;
static_assert(sizeof(void*) == 4);
static_assert(units(budget, true) == maximum && units(budget, false) == budget);
static_assert(units(UINT32_MAX, true) > UINT32_MAX && units(budget + 1, true) > maximum);
static_assert(textureChunk(0) == 0 && textureChunk(budget + 1) == 0);
static_assert(textureChunk(1) == budget && textureChunk(mapping) == budget);
static_assert(textureChunk(4 * MiB) == budget);
static_assert(textureChunk(4 * MiB + 64) == 12 * MiB + mapping);
static_assert(textureChunk(budget) == budget);

void check(uint32_t bytes) {
    const auto size = textureChunk(bytes);
    const auto stride = (bytes + slot - 1) / slot * slot;
    if (size < bytes || size % mapping || size > budget || size / stride != budget / stride
        || size - (size / stride) * stride >= mapping) std::abort();
    for (uint32_t i = 0; i + stride <= size; i += stride) {
        const auto address = units(i, true) | (uint64_t(51) << 28);
        const auto actual = offset(uint32_t(address & (maximum - 1)), true);
        if (actual != i || address >> 28 != 51 || (actual & 63)) std::abort();
        const auto v = view(actual, bytes, mapping);
        if (v.first * mapping + v.prefix != i || v.prefix >= mapping || (v.last + 1) * mapping > size
            || v.last * mapping >= i + bytes || (v.last + 1) * mapping < i + bytes) std::abort();
    }
}
}

int main() {
    for (uint32_t i = slot; i <= budget; i += slot) {
        check(i - slot + 1);
        check(i - 1);
        check(i);
    }
    for (uint32_t i = 0; i < maximum; i += 64) {
        for (auto page : {mapping, mapping * 2}) {
            const auto v = view(i, 64, page);
            if (v.first != i / page || v.first != v.last || v.prefix != i % page || offset(i, false) != i)
                std::abort();
        }
    }
    std::puts("x86 texture slots, guard bytes, chunk indices and mapping views passed");
}
