#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iterator>

// Only the disposable flat controller uses this fixed course. Codes 0..3
// are the game's forward, back, left and right bindings. 4 means neutral.
namespace course {
constexpr unsigned neutral = 4;
struct Leg { unsigned endMs, control; double heading; };
constexpr Leg legs[] = {
#define TURN(end, control, heading, label) {end, control, heading},
#include "turns.inc"
#undef TURN
};
constexpr double length = legs[std::size(legs) - 1].endMs * .001;

struct Target { unsigned leg, control; double heading; };

inline Target target(double seconds) {
    const auto ms = 1000. * seconds;
    double previous = 0, heading = 0;
    for (unsigned i = 0; i < std::size(legs); ++i) {
        const auto& l = legs[i];
        if (ms < l.endMs) {
            const double u = (ms - previous) / (l.endMs - previous);
            return {i, l.control, heading + (l.heading - heading) * u * u * (3. - 2. * u)};
        }
        previous = l.endMs;
        heading = l.heading;
    }
    return {unsigned(std::size(legs)), neutral, 0};
}

// Each private mouse report carries a relative motion once. Sampling angle
// feedback avoids tying a requested look to the renderer's frame count.
// There is no command for a position, camera matrix or absolute orientation.
struct Mouse {
    double start = 0, previous = 0, distance = 0, counts = 0;
    bool began = false;
    int next(double desired, double observed, int delivered) {
        if (!began) {
            began = true;
            start = previous = observed;
        }
        distance += std::abs(std::remainder(observed - previous, 360.));
        counts += std::abs(delivered);
        previous = observed;
        const double error = std::remainder(start + desired - observed, 360.);
        const double gain = counts < 48. ? .12 : std::clamp(distance / counts, .002, 5.);
        const double bound = counts < 48. ? 8. : 96.;
        return std::abs(error) < .065 ? 0 :
            int(std::round(std::clamp(.45 * error / gain, -bound, bound)));
    }
};

struct Input {
    unsigned key = 0;
    int pending = 0, delivered = 0;
    unsigned keys = 0, moves = 0;
    std::uint64_t until = 0;

    void clear() {
        key = 0;
        pending = 0;
        until = 0;
    }
    void offer(unsigned code, int dx, std::uint64_t now) {
        key = code;
        pending = dx;
        delivered = 0;
        until = now + 500;
    }
    bool live(std::uint64_t now, bool owned) {
        if (owned && until > now) return true;
        clear();
        return false;
    }
    unsigned keyboard() {
        if (key) ++keys;
        return key;
    }
    int mouse() {
        if (!pending) return 0;
        ++moves;
        delivered = pending;
        pending = 0;
        return delivered;
    }
};
} // namespace course
