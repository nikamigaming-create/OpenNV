// The big comic words. A word jumps into the room behind the two, stands and trembles for a moment, cracks into the pieces its letters are made
// of, and falls to the floor. The committee's own signs only come down for a moment, and are pulled up again whole.
#pragma once
#include "models.hpp"
#include "view.hpp"
#include <random>
#include <vector>

namespace ring {
class Words {
    static constexpr float Pops = .09f, Stands = .62f, Cracks = .78f, Lies = 2.3f, Gone = 2.7f;       // seconds
    static constexpr float Size = 3.6f, Heavy = 760, Behind = 34, High = 100;
    struct Shard { void* node; Vec middle, at, speed, axis; float angle = 0, spin = 0; };
    struct Word { void* node; Vec at; float clock = 0; std::vector<Shard> shards; };
    std::vector<Word> all;
    static constexpr float Ahead = 90, Comes = .22f, Leaves = .2f, Fills = .66f, Largest = 1.05f, Under = .45f;       // a sign: how far before the eyes, and under which part of the picture
    struct Sign { void* node = nullptr; float clock = 0, stays = 0, wide = 1; } sign;
    std::mt19937 chance{77};

    float between(float a, float b) { return std::uniform_real_distribution<float>(a, b)(chance); }
    void crack(Word& word) {
        for (Shard& s : word.shards) {
            s.speed = {s.middle.x * between(1.2f, 2.6f), between(-46, 6), between(-10, 90)};
            Vec axis{between(-1, 1), between(-1, 1), between(-1, 1)};
            s.axis = axis * (1 / std::max(.1f, scene::distance(axis, {})));
            s.spin = between(2, 7);
        }
    }
    // In the word's own measure: its floor lies this far under it.
    static void fall(Shard& s, float floor, float passed) {
        s.speed.z -= Heavy / Size * passed;
        s.at = s.at + s.speed * (passed / 1);
        s.angle += s.spin * passed;
        const float bottom = floor + 1.5f;
        if (s.at.z + s.middle.z >= bottom) return;
        s.at.z = bottom - s.middle.z;
        s.speed = {s.speed.x * .45f, s.speed.y * .45f, std::abs(s.speed.z) > 18 ? -s.speed.z * .28f : 0};
        s.spin *= .35f;
    }

    static std::string file(std::string word) {
        std::replace(word.begin(), word.end(), ' ', '_');
        return "FCRing\\Word" + word + ".nif";
    }

public:
    // A sign of the committee, for so many seconds.
    void show(Models& models, const std::string& word, float stays) {
        Models::drop(sign.node);
        sign = {models.hang(file(word)), 0, stays};
        std::vector<scene::Box> boxes;
        native::everything(sign.node, [&](void* node) { if (native::isShape(node)) scene::boxes(node, boxes); });
        for (const scene::Box& box : boxes) sign.wide = std::max(sign.wide, 2 * box.hi.x);
    }
    void passSign(const Lens& lens, float passed) {
        if (!sign.node) return;
        sign.clock += passed;
        const float size = std::min(Fills * 2 * lens.wide * Ahead / sign.wide, Largest), left = sign.stays - sign.clock;
        const float falls = std::min(sign.clock / Comes, 1.f), swings = sign.clock > Comes ? std::exp(-(sign.clock - Comes) * 7) * std::sin((sign.clock - Comes) * 26) : 0;
        const float up = 1 - falls * falls + std::clamp(1 - left / Leaves, 0.f, 1.f);
        if (left <= 0) { Models::drop(sign.node); return; }
        scene::setWorld(sign.node, lens.before({0, Ahead, lens.tall * Ahead * (Under + 1.4f * up) - 14 * size - swings * 1.2f}, size));
    }
    void say(Models& models, const std::string& word, float where) {
        Word made{models.hang(file(word)), {where, Behind, High}, 0, {}};
        if (!made.node) return;
        native::everything(made.node, [&](void* node) {
            if (!native::isShape(node)) return;
            std::vector<scene::Box> box;
            scene::boxes(node, box);
            if (!box.empty()) made.shards.push_back({node, (box[0].lo + box[0].hi) * .5f, {}, {}, {0, 0, 1}});
        });
        script::log("%s in %d pieces", word.c_str(), int(made.shards.size()));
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
        Models::drop(sign.node);
    }
};
}
