#pragma once
#include <cstdint>

// Public xNVSE GameAPI.cpp runtime ABI (FalloutNV 1.4.0.525 only).
// https://github.com/xNVSE/NVSE/blob/master/nvse/nvse/GameAPI.cpp
// Always call the front door, including when a memory provider redirects it.
// Never patch an allocator, cache an implementation behind it or mix heaps.
struct FormHeap {
    static_assert(sizeof(void*) == 4);
    static constexpr uintptr_t Allocate = 0x00401000;
    static constexpr uintptr_t Free = 0x00401030;

    static void* allocate(uint32_t bytes) {
        return reinterpret_cast<void*(__cdecl*)(uint32_t)>(Allocate)(bytes);
    }
    static void release(void* block) {
        reinterpret_cast<void(__cdecl*)(void*)>(Free)(block);
    }
};
