// The big comic words. A word jumps into the room behind the two, stands and trembles for a moment, cracks into the pieces its letters are made
// of, and falls to the floor.
#pragma once
#include "fight.hpp"
#include "../map-world/stage/native.hpp"
#include <map>
#include <random>
#include <string>
#include <vector>

namespace ring {
namespace native = stage::native;
using scene::Transform;
using scene::Vec;

inline Transform still(float scale = 1) {
    Transform t{};
    t.r[0][0] = t.r[1][1] = t.r[2][2] = 1, t.scale = scale;
    return t;
}
// A turn about any axis of length one.
inline void turn(Transform& t, Vec axis, float angle) {
    const float c = std::cos(angle), s = std::sin(angle), d = 1 - c, a[3] = {axis.x, axis.y, axis.z};
    const float cross[3][3] = {{0, -axis.z, axis.y}, {axis.z, 0, -axis.x}, {-axis.y, axis.x, 0}};
    for (int row = 0; row < 3; ++row) for (int column = 0; column < 3; ++column) t.r[row][column] = (row == column ? c : 0) + s * cross[row][column] + d * a[row] * a[column];
}

// Our own models in the room, each read from its file once.
class Models {
    std::map<std::string, void*> read;

public:
    void* above = nullptr;                              // the room's own part of the scene

    bool enter(Form* somebody) {
        void* const body = scene::root(somebody);
        above = body ? scene::parent(body) : nullptr;
        scene::retain(above);
        return above != nullptr;
    }
    void leave() {
        for (auto& [path, model] : read) scene::release(model);
        read.clear(), scene::release(above), above = nullptr;
    }
    void* hang(const std::string& path) {
        auto found = read.find(path);
        if (found == read.end()) {
            void* const model = native::model(path.c_str());
            scene::retain(model), found = read.emplace(path, model).first;
            if (!model) script::log("missing: %s", path.c_str());
        }
        void* const copy = found->second && above ? native::copyOf(found->second) : nullptr;
        if (!copy) return nullptr;
        scene::retain(copy);
        void* plain = reinterpret_cast<void*(__cdecl*)()>(0xA5F030)();      // a model that keeps its own root fades away and gets no light
        scene::retain(plain), scene::local(plain) = still(), scene::moveParent(plain, above);
        native::moveChildren(copy, plain), scene::release(copy), native::meetTheLamps(plain);
        return plain;
    }
    static void drop(void*& thing) {
        if (thing && scene::parent(thing)) scene::moveParent(thing, nullptr);
        scene::release(thing), thing = nullptr;
    }
};

class Words {
    static constexpr float Pops = .09f, Stands = .62f, Cracks = .78f, Lies = 2.3f, Gone = 2.7f;       // seconds
    static constexpr float Size = 3.6f, Heavy = 760, Behind = 34, High = 146;
    struct Shard { void* node; Vec middle, at, speed, axis; float angle = 0, spin = 0; };
    struct Word { void* node; Vec at; float clock = 0; std::vector<Shard> shards; };
    std::vector<Word> all;
    std::mt19937 chance{77};

    float between(float a, float b) { return std::uniform_real_distribution<float>(a, b)(chance); }
    void crack(Word& word) {
        for (Shard& s : word.shards) {
            s.speed = {s.middle.x * between(1.2f, 2.6f), between(-46, 6), between(-10, 90)};
            Vec axis{between(-1, 1), between(-1, 1), between(-1, 1)};
            s.axis = axis * (1 / std::max(.1f, scene::distance(axis, {}))), s.spin = between(2, 7);
        }
    }
    // In the word's own measure: its floor lies this far under it.
    static void fall(Shard& s, float floor, float passed) {
        s.speed.z -= Heavy / Size * passed, s.at = s.at + s.speed * (passed / 1), s.angle += s.spin * passed;
        const float bottom = floor + 1.5f;
        if (s.at.z + s.middle.z >= bottom) return;
        s.at.z = bottom - s.middle.z;
        s.speed = {s.speed.x * .45f, s.speed.y * .45f, std::abs(s.speed.z) > 18 ? -s.speed.z * .28f : 0};
        s.spin *= .35f;
    }

public:
    void say(Models& models, const char* word, float where) {
        Word made{models.hang(std::string("FCRing\\Word") + word + ".nif"), {where, Behind, High}, 0, {}};
        if (!made.node) return;
        native::everything(made.node, [&](void* node) {
            if (!native::isShape(node)) return;
            std::vector<scene::Box> box;
            scene::boxes(node, box);
            if (!box.empty()) made.shards.push_back({node, (box[0].lo + box[0].hi) * .5f, {}, {}, {0, 0, 1}});
        });
        script::log("%s in %d pieces", word, int(made.shards.size()));
        all.push_back(std::move(made));
    }
    void pass(float passed) {
        for (Word& w : all) {
            const float before = w.clock;
            w.clock += passed;
            if (before < Cracks && w.clock >= Cracks) crack(w);
            const float pop = w.clock < Pops ? 1.3f * w.clock / Pops : 1 + .3f * std::max(0.f, 1 - (w.clock - Pops) / .07f);
            const float sinks = std::clamp((w.clock - Lies) / (Gone - Lies), 0.f, 1.f), shakes = w.clock > Stands && w.clock < Cracks ? .35f : 0;
            Transform whole = still(Size * std::max(pop, .02f));
            whole.p = {w.at.x, w.at.y, w.at.z - sinks * 14};
            for (Shard& s : w.shards) {
                if (w.clock >= Cracks) fall(s, (2 - w.at.z) / Size, passed);
                Transform t = still();
                turn(t, s.axis, shakes ? between(-.05f, .05f) : s.angle);
                t.p = s.at + s.middle - scene::rotate(t, s.middle) + Vec{between(-shakes, shakes), 0, between(-shakes, shakes)};
                scene::local(s.node) = t;
            }
            scene::setWorld(w.node, whole);
            if (w.clock >= Gone) Models::drop(w.node);
        }
        all.erase(std::remove_if(all.begin(), all.end(), [](const Word& w) { return !w.node; }), all.end());
    }
    void leave() {
        for (Word& w : all) Models::drop(w.node);
        all.clear();
    }
};
}
