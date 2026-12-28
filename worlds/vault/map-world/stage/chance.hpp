// Chance that comes out the same for the same seed, so that a battle can be told again, or played alike at two tables.
#pragma once
#include <cstdint>

namespace stage {
class Chance {
    std::uint32_t state;

public:
    explicit Chance(std::uint32_t seed = 1) { start(seed); }
    void start(std::uint32_t seed) { state = seed * 2654435761u | 1u; }
    float between(float low, float high) {
        state ^= state << 13, state ^= state >> 17, state ^= state << 5;
        return low + (high - low) * float(state >> 8) / float(1 << 24);
    }
};
}
