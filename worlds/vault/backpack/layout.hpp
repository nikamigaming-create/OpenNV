// Where things go in the backpack, and which of them the pointer is on. Nothing in here knows the game, so it can be tried without it.
// The pack is measured in its own units: x across, z up, and its open side looks along +y.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <vector>
#include "../map-world/stage/scene_adapter.hpp"

namespace pack {
using scene::Transform;
using scene::Vec;

// ``Inside`` is behind the open side; guns hang on the other three.
enum class Side { Inside, Left, Right, Front };

struct Place {
    Side side;
    Vec middle;                 // of the room that a thing has
    Vec room;                   // across, deep, high; ``deep`` goes into the pack or away from its wall
};

constexpr Vec Middle{0, -16, 35};
constexpr float Half = 21.5f, Front = -39.5f, Mouth = 4, Bottom = 1, Top = 71;
constexpr int Across = 4, Rows = 5, Cells = Across * Rows, OnASide = 4, OnTheFront = 4, Hooks = 2 * OnASide + OnTheFront;

// Row by row from the bottom of the pack, so that a few things stand on its floor.
inline Place cell(int number) {
    constexpr float Wide = 2 * (Half - 2.5f) / Across, High = (Top - Bottom) / Rows;
    const int column = number % Across, row = number / Across;
    // Whoever looks into the open side has +x at their left hand.
    return {Side::Inside, {Half - 2.5f - Wide * (float(column) + .5f), Mouth - 13, Bottom + High * (float(row) + .5f)}, {Wide - 1.4f, 20, High - 2.2f}};
}
// First both sides, from the mouth on, then the front.
inline Place hook(int number) {
    constexpr float Depth = (Mouth - Front - 4) / OnASide, Wide = 2 * Half / OnTheFront;
    if (number >= 2 * OnASide) return {Side::Front, {Half - Wide * (float(number - 2 * OnASide) + .5f), Front - 3, 35}, {Wide - .8f, 9, 74}};
    const bool left = number % 2 == 0;
    return {left ? Side::Left : Side::Right, {left ? Half + 3 : -Half - 3, Mouth - 2 - Depth * (float(number / 2) + .5f), 35}, {Depth - .6f, 9, 74}};
}
inline Vec outward(Side side) {
    switch (side) {
    case Side::Left: return {1, 0, 0};
    case Side::Right: return {-1, 0, 0};
    case Side::Front: return {0, -1, 0};
    default: return {0, 1, 0};
    }
}

struct Box {
    Vec low, high;
    Vec size() const { return high - low; }
    Vec middle() const { return (low + high) * .5f; }
};

// Turns the model's axes: its ``across`` axis goes along the wall, ``deep`` away from it and ``up`` stays up. Never mirrored.
inline Transform fitted(const Place& place, const Box& box, float most = 1) {
    const Vec size = box.size();
    const std::array<float, 3> long_{size.x, size.y, size.z};
    std::array<int, 3> axis{0, 1, 2};                              // the model's axes that become across, deep and up
    if (place.side == Side::Inside) {
        if (long_[1] > long_[0]) std::swap(axis[0], axis[1]);      // the broad side to whoever looks
    } else {
        std::sort(axis.begin(), axis.end(), [&](int a, int b) { return long_[std::size_t(a)] < long_[std::size_t(b)]; });
        std::swap(axis[0], axis[1]);                               // thinnest: away from the wall; longest: up
    }
    const Vec away = outward(place.side), up{0, 0, 1}, along = scene::cross(up, away);
    const std::array<Vec, 3> to{along, away, up};
    Transform t{};
    for (std::size_t k = 0; k < 3; ++k) {
        const std::size_t from = std::size_t(axis[k]);
        t.r[0][from] = to[k].x, t.r[1][from] = to[k].y, t.r[2][from] = to[k].z;
    }
    const auto determinant = [&] {
        return t.r[0][0] * (t.r[1][1] * t.r[2][2] - t.r[1][2] * t.r[2][1]) - t.r[0][1] * (t.r[1][0] * t.r[2][2] - t.r[1][2] * t.r[2][0]) + t.r[0][2] * (t.r[1][0] * t.r[2][1] - t.r[1][1] * t.r[2][0]);
    };
    if (determinant() < 0) for (auto& row : t.r) row[axis[1]] = -row[axis[1]];
    const std::array<float, 3> room{place.room.x, place.room.y, place.room.z};
    t.scale = most;
    for (std::size_t k = 0; k < 3; ++k) t.scale = std::min(t.scale, room[k] / std::max(long_[std::size_t(axis[k])], .01f));
    Vec at = place.middle;
    if (place.side == Side::Inside) at.z += (long_[std::size_t(axis[2])] * t.scale - place.room.z) * .5f;      // it stands on its shelf
    else at = at + away * ((long_[std::size_t(axis[1])] * t.scale - 6) * .5f);                                 // its back is on the cloth
    t.p = at - scene::rotate(t, box.middle()) * t.scale;
    return t;
}

// The camera: x right, y ahead, z up, and how far one sees to the right and up at a distance of one.
struct Eye {
    Vec at, right, ahead, up;
    float wide = .8f, high = .45f;

    static float dot(Vec a, Vec b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
    // On the screen: 0 left and top, 1 right and bottom; z is how far ahead.
    Vec seen(Vec point) const {
        const Vec to = point - at;
        const float far_ = std::max(dot(to, ahead), .01f);
        return {.5f + dot(to, right) / far_ / wide * .5f, .5f - dot(to, up) / far_ / high * .5f, far_};
    }
};

// How the pack is held: turned about itself, then tipped towards the eye.
struct Pose {
    float turn = 0, tip = .22f, away = 46;                          // with no turn the open side looks at the player
    static constexpr float Size = .42f, Nearest = 24, Farthest = 70, Steepest = 1.35f;

    void turned(float by, float over) {
        turn = std::remainder(turn + by, 6.2831853f);
        tip = std::clamp(tip + over, -Steepest, Steepest);
    }
    void nearer(float by) { away = std::clamp(away - by, Nearest, Farthest); }
    Transform world(const Eye& eye) const {
        const float c = std::cos(turn), s = std::sin(turn), cc = std::cos(tip), ss = std::sin(tip);
        // The pack's own axes as the eye has them (right, ahead, up). Unturned, +y looks back at the eye and +x lies to the left.
        const auto held = [&](Vec v) {
            const Vec spun{-(c * v.x - s * v.y), -(s * v.x + c * v.y), v.z};
            return Vec{spun.x, spun.y * cc - spun.z * ss, spun.y * ss + spun.z * cc};
        };
        const auto out = [&](Vec v) { return eye.right * v.x + eye.ahead * v.y + eye.up * v.z; };
        const std::array<Vec, 3> axes{out(held({1, 0, 0})), out(held({0, 1, 0})), out(held({0, 0, 1}))};
        Transform t{};
        for (std::size_t k = 0; k < 3; ++k) t.r[0][k] = axes[k].x, t.r[1][k] = axes[k].y, t.r[2][k] = axes[k].z;
        t.scale = Size;
        t.p = eye.at + eye.ahead * away - scene::rotate(t, Middle) * Size;
        return t;
    }
};

struct Shown {
    Place place;
    Box box;
    Transform lies;                                                 // in the pack
};

// The nearest thing under the pointer, or -1. A wall that looks away hides what is on it.
inline int under(const std::vector<Shown>& things, const Transform& world, const Eye& eye, float x, float y) {
    int found = -1;
    float nearest = 1e9f;
    for (std::size_t k = 0; k < things.size(); ++k) {
        const Shown& one = things[k];
        const auto toWorld = [&](Vec v) { return world.p + scene::rotate(world, v) * world.scale; };
        const Vec middle = toWorld(one.place.middle), away = scene::rotate(world, outward(one.place.side));
        const Vec to = eye.at - middle;
        if (Eye::dot(away, to) < .12f * scene::distance(eye.at, middle)) continue;
        Vec low{1e9f, 1e9f, 1e9f}, high{-1e9f, -1e9f, -1e9f};
        for (int corner = 0; corner < 8; ++corner) {
            const Vec at{corner & 1 ? one.box.high.x : one.box.low.x, corner & 2 ? one.box.high.y : one.box.low.y, corner & 4 ? one.box.high.z : one.box.low.z};
            const Vec on = eye.seen(toWorld(one.lies.p + scene::rotate(one.lies, at) * one.lies.scale));
            low = {std::min(low.x, on.x), std::min(low.y, on.y), std::min(low.z, on.z)}, high = {std::max(high.x, on.x), std::max(high.y, on.y), std::max(high.z, on.z)};
        }
        constexpr float Kind = .006f;                               // thin things are hard to hit
        if (x < low.x - Kind || x > high.x + Kind || y < low.y - Kind || y > high.y + Kind || low.z >= nearest) continue;
        found = int(k), nearest = low.z;
    }
    return found;
}
}
