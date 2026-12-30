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
    std::vector<V> road;                // many places close together, when it follows a road
    std::vector<float> miles;           // how far each of them is from the first

    // The place that lies ``far`` along the road.
    V along(float far) const {
        const std::size_t k = std::size_t(std::clamp<std::ptrdiff_t>(std::lower_bound(miles.begin(), miles.end(), far) - miles.begin(), 1, std::ptrdiff_t(miles.size()) - 1));
        return figure::blend(road[k - 1], road[k], std::clamp((far - miles[k - 1]) / std::max(miles[k] - miles[k - 1], .001f), 0.f, 1.f));
    }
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
    enum Music { TheRooms, Before, War, Silence, After, Haul, MusicCount } music = TheRooms;      // the game's own pieces, named by OpenNV.esp in this order
    int score = 0;                                             // which cut of our own tune begins now, until somebody has asked for it
    bool engine = false;                                       // the big truck is heard
    bool roomDark = false, still = false, ruined = false;      // ``ruined``: the light over the land after the war

    Thing* thing(const std::string& name) {
        for (auto& t : things) if (t.name == name) return &t;
        return nullptr;
    }
    // ``turns``: it looks where it goes.
    void send(Thing& t, V to, float seconds, bool grounded) {
        t.road.clear();
        t.from = t.at, t.to = to, t.fromFacing = t.facing, t.gone = 0, t.lasts = std::max(seconds, .01f), t.grounded = grounded;
        const float x = to.x - t.at.x, y = to.y - t.at.y;
        t.toFacing = t.facing + (x * x + y * y > .01f ? std::remainder(std::atan2(-x, y) - t.facing, 6.2832f) : 0);
    }
    // Over a road with bends, from where it stands. The bends are rounded, so that it never turns on the spot.
    void follow(Thing& t, const std::vector<V>& stops, float seconds) {
        constexpr int Steps = 12;
        std::vector<V> places{t.at};
        places.insert(places.end(), stops.begin(), stops.end());
        const auto stop = [&](std::ptrdiff_t k) { return places[std::size_t(std::clamp<std::ptrdiff_t>(k, 0, std::ptrdiff_t(places.size()) - 1))]; };
        std::vector<V> road;
        for (std::ptrdiff_t k = 0; k + 1 < std::ptrdiff_t(places.size()); ++k)
            for (int n = 0; n < Steps; ++n) {
                const V a = stop(k - 1), b = stop(k), c = stop(k + 1), d = stop(k + 2);
                const float s = float(n) / Steps;
                const auto round = [s](float w, float x, float y, float z) { return x + .5f * s * (y - w + s * (2 * w - 5 * x + 4 * y - z + s * (3 * (x - y) + z - w))); };
                road.push_back({round(a.x, b.x, c.x, d.x), round(a.y, b.y, c.y, d.y), b.z});
            }
        road.push_back(places.back());
        std::vector<float> miles{0};
        for (std::size_t k = 1; k < road.size(); ++k) miles.push_back(miles.back() + std::hypot(road[k].x - road[k - 1].x, road[k].y - road[k - 1].y));
        send(t, places.back(), seconds, true);
        t.road = std::move(road), t.miles = std::move(miles);
    }
    void tick(float seconds, const Ground& ground) {
        for (auto& t : things) {
            if (t.lasts <= 0) continue;
            t.gone += seconds;
            const float share = std::min(1.f, t.gone / t.lasts);
            t.at = figure::blend(t.from, t.to, share);
            t.facing = t.fromFacing + (t.toFacing - t.fromFacing) * std::min(1.f, t.gone / std::min(.6f, t.lasts));
            if (!t.road.empty()) {
                constexpr float Axles = 3;                          // from the middle of a truck to its wheels
                const float far = share * t.miles.back();
                const V back = t.along(far - Axles), front = t.along(far + Axles);
                t.at = t.along(far);
                if (std::hypot(front.x - back.x, front.y - back.y) > .01f) t.facing = std::atan2(back.x - front.x, front.y - back.y);
            }
            if (t.grounded) t.at.z = ground.high(t.at.x, t.at.y);
            if (share >= 1) t.lasts = 0;
        }
    }
};
}
