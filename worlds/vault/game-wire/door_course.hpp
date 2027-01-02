#pragma once
#include <cmath>
#include <istream>
#include <string>

// Measure from one real Use binding in a disposable process until forward
// input moves the player at the destination. No reference activation calls.
namespace doorway {
struct Link {
    unsigned source, cell, world;
    double x, y, z;
    bool read(std::istream& in) {
        std::string extra;
        return (in >> source >> cell >> world >> x >> y >> z) && !(in >> extra)
            && source && cell && std::isfinite(x + y + z);
    }
    bool there(unsigned parent, unsigned space, double a, double b, double c) const {
        if (!parent || (world ? world != space : cell != parent)) return false;
        return std::hypot(a-x, b-y) <= 210. && std::abs(c-z) <= 145.;
    }
};

enum Phase : unsigned { Aim, Use, Wait, Forward, Stop, Arrived, Blocked };
struct Guide {
    Link link{};
    Phase phase = Aim;
    double press = 0, arrived = 0, moved = 0, initialX = 0, initialY = 0;
    unsigned polls = 0;
    // Call once per game loop. The poll count is from the preceding tick.
    Phase step(double t, unsigned keys, unsigned focus, unsigned parent, unsigned world,
            double x, double y, double z, bool free, unsigned flags, bool grounded) {
        const bool there = link.there(parent, world, x, y, z);
        if (!std::isfinite(t+x+y+z) || t > 30.) return phase = Blocked;
        if (phase == Aim) {
            if (!free || focus != link.source || there || keys || (flags & 15)) return phase = Blocked;
            if (t < .42) return phase;
            press = t;
            return phase = Use;
        }
        if (phase == Use) {
            if (!keys) return phase = Blocked;
            polls = keys;
            phase = Wait;
        }
        if (phase == Wait) {
            if (t - press > 14.) return phase = Blocked;
            if (!(free && there)) return phase;
            initialX = x;
            initialY = y;
            arrived = t;
            return phase = Forward;
        }
        if (!there || !free) return phase = Blocked;
        if (phase == Forward) {
            if (t - arrived > 3.) return phase = Blocked;
            if (keys > polls && (flags & 15) == 1 && grounded && std::hypot(x-initialX, y-initialY) >= 8.) {
                moved = t;
                phase = Stop;
            }
        }
        if (phase == Stop) {
            if (t - moved > 3.) return phase = Blocked;
            if (t - moved > .7 && !(flags & 15) && grounded) phase = Arrived;
        }
        return phase;
    }
};
} // namespace doorway
