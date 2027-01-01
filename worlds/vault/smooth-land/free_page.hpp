#pragma once
#include <cstddef>
#include <cstdint>
#include <emmintrin.h>

// New Vegas takes its small pieces of memory out of pages of 4 KB. For each pool it keeps a list with one number for each page: how many
// pieces of it are in use, or 0xFFFF if it is free. To take a new page the game walks that list from its start, one number after the other.
// A door takes thousands of pages out of lists with thousands of numbers.
//
// This looks at 32 numbers at a time. It remembers nothing, so nothing can go out of date, and it gives the very page that the game
// would have found. The caller holds the pool's lock, as ever.
namespace pages {
constexpr uint16_t Free = 0xFFFF;
constexpr uint32_t None = UINT32_MAX;

inline uint32_t firstFree(const uint16_t* uses, uint32_t count) {
    const __m128i free = _mm_set1_epi16(short(Free));
    const auto eight = [&](uint32_t from) { return _mm_cmpeq_epi16(_mm_loadu_si128(reinterpret_cast<const __m128i*>(uses+from)), free); };
    uint32_t page = 0;
    for (; page+32 <= count; page += 32)
        if (_mm_movemask_epi8(_mm_or_si128(_mm_or_si128(eight(page), eight(page+8)), _mm_or_si128(eight(page+16), eight(page+24))))) break;
    for (; page < count; ++page) if (uses[page] == Free) return page;
    return None;
}

// FNV-1a, to know the game's own code again without keeping a copy of it here.
inline uint64_t mark(const void* code, size_t size) {
    uint64_t hash = 14695981039346656037ull;
    for (size_t i=0; i<size; ++i) hash = (hash ^ static_cast<const uint8_t*>(code)[i])*1099511628211ull;
    return hash;
}
}
