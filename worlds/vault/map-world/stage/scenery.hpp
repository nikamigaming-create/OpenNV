// What a story needs besides people: vehicles that are pushed about, the lamps of the towns, the lamps of the room, and the traffic.
#pragma once
#include "war.hpp"

namespace stage {

struct Thing {
    static constexpr int Most = 16;
    std::string name, model;
    float size = 1;
    V at, from, to;
    float facing = 0, fromFacing = 0, toFacing = 0, gone = 0, lasts = 0;
    bool grounded = true, seen = true;
};

// The map's land in squares; the lamps of a town go out with its square. The map's writer (game.py) has the same numbers.
struct Towns {
    static constexpr int Across = 7, Up = 5, Count = Across * Up;
    static constexpr float Side = 64, West = -234, South = -160;
    std::array<bool, Count> dark{};

    void set(float x, float y, float reach, bool out) {
        for (int k = 0; k < Count; ++k) {
            const float a = West + Side * float(k % Across), b = South + Side * float(k / Across);
            const float dx = x - std::clamp(x, a, a + Side), dy = y - std::clamp(y, b, b + Side);
            if (dx * dx + dy * dy <= reach * reach) dark[std::size_t(k)] = out;
        }
    }
};

struct Scenery {
    std::vector<Thing> things;
    Towns towns;
    bool roomDark = false, still = false, ruined = false;      // ``ruined``: the light over the land after the war

    Thing* thing(const std::string& name) {
        for (auto& t : things) if (t.name == name) return &t;
        return nullptr;
    }
    // ``turns``: it looks where it goes.
    void send(Thing& t, V to, float seconds, bool grounded) {
        t.from = t.at, t.to = to, t.fromFacing = t.facing, t.gone = 0, t.lasts = std::max(seconds, .01f), t.grounded = grounded;
        const float x = to.x - t.at.x, y = to.y - t.at.y;
        t.toFacing = t.facing + (x * x + y * y > .01f ? std::remainder(std::atan2(-x, y) - t.facing, 6.2832f) : 0);
    }
    void tick(float seconds, const Ground& ground) {
        for (auto& t : things) {
            if (t.lasts <= 0) continue;
            t.gone += seconds;
            const float share = std::min(1.f, t.gone / t.lasts);
            t.at = figure::blend(t.from, t.to, share);
            t.facing = t.fromFacing + (t.toFacing - t.fromFacing) * std::min(1.f, t.gone / std::min(.6f, t.lasts));
            if (t.grounded) t.at.z = ground.high(t.at.x, t.at.y);
            if (share >= 1) t.lasts = 0;
        }
    }
};
}
