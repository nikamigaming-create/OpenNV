#pragma once
#include <cstddef>
#include <cstdint>

// x86 managed texture backing only. The D3D, buffer and Vulkan allocators
// never see scaled addresses. A slot in the file pool's private page
// allocator represents 4 KiB rather than 64 KiB. The high bits still
// identify a chunk. Only the offset *inside* that chunk is scaled back.
namespace opennv {
constexpr uint32_t mapping = 65536, slot = 4096, scale = mapping / slot;
constexpr uint32_t budget = 16u << 20;

constexpr uint64_t units(uint32_t bytes, bool packed) {
    return packed ? uint64_t(bytes) * scale : bytes;
}

constexpr uint32_t offset(uint32_t encoded, bool packed) {
    return packed ? encoded / scale : encoded;
}

// Keep complete regions including DXVK's guard and alignment. Round the
// end of the file up so the last Windows view never spans the end. Larger
// requests use DXVK's existing dedicated file path.
constexpr uint32_t textureChunk(uint32_t bytes) {
    if (!bytes || bytes > budget) return 0;
    if (bytes <= mapping) return budget;
    const auto region = (bytes + slot - 1) & ~(slot - 1);
    const auto used = (budget / region) * region;
    return (used + mapping - 1) & ~(mapping - 1);
}

struct View {
    uint32_t first, last, prefix;
};

// A caller has already validated a non-empty range inside one chunk.
// Keep the fallback for different system granularities. Chunk offsets and
// both endpoints fit 32 bits, even in the original 256 MiB allocator.
constexpr View view(uint32_t start, uint32_t size, uint32_t granularity) {
    const auto end = start + size - 1;
    if (granularity == mapping)
        return {start / mapping, end / mapping, start % mapping};
    return {start / granularity, end / granularity, start % granularity};
}
} // namespace opennv
