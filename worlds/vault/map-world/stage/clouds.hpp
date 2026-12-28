// Fire, cotton smoke, flashes and tracers over the map: small pictures that always look at whoever watches.
#pragma once
#include "chance.hpp"
#include "figure.hpp"
#include <vector>

namespace stage {
using figure::V;

struct Picture {
    enum Kind { Fire, Smoke, Dust, Flash, Tracer, KindCount } kind = Fire;
    V at;
    float width = 1, roll = 0;
    V along;                                   // a tracer's way
};
constexpr int MostPictures[Picture::KindCount] = {72, 260, 110, 24, 32};

class Clouds {
    struct Puff {
        Picture::Kind kind;
        V at, speed;
        float width, growth, life, age, slowing, falling, roll, spin;
    };
    struct Shot { V from, way; float far_, gone; };
    struct Blaze { V at; float width, left, next; };
    struct Mushroom { V at; float high, age; };
    std::vector<Puff> puffs;
    std::vector<Shot> shots;
    std::vector<Blaze> blazes;
    std::vector<Mushroom> mushrooms;
    Chance& chance;

    Puff& add(Picture::Kind kind, V at, V speed, float width, float growth, float life, float age = 0) {
        puffs.push_back({kind, at, speed, width, growth, life, age, 1.5f, 0, chance.between(0, 6.28f), chance.between(-.5f, .5f)});
        return puffs.back();
    }
    // A cloud of cotton wool that comes up on its stem and rolls outwards, all of it a matter of its age.
    static void draw(const Mushroom& m, std::vector<Picture>& out) {
        const auto ease = [](float t) { t = std::clamp(t, 0.f, 1.f); return 1 - (1 - t) * (1 - t) * (1 - t); };
        const float t = m.age, rise = ease(t / 5.5f), leaves = std::clamp((Lasts - t) / 3.5f, 0.f, 1.f), size = m.high;
        const float capHigh = size * (.10f + .72f * rise), capWide = size * (.10f + .30f * ease(t / 7)), hot = std::clamp(1 - t / 3.2f, 0.f, 1.f);
        const auto put = [&](Picture::Kind kind, V at, float width, float roll) { if (width > .02f * size) out.push_back({kind, m.at + at, width * leaves, roll}); };
        if (t < .5f) put(Picture::Flash, {0, 0, size * .12f}, size * 1.7f * (1 - t * 2), 0);
        constexpr int Around = 11, Stem = 7, Low = 12;
        for (int ring = 0; ring < 2; ++ring)
            for (int k = 0; k < Around; ++k) {
                const float turn = 6.2832f * (float(k) + .5f * float(ring)) / Around, rolls = t * 1.1f + float(k);
                const float out_ = capWide * (ring ? .52f : 1.f), up = capHigh + size * (ring ? .10f : 0.f) + size * .018f * std::sin(rolls);
                put(Picture::Smoke, {std::cos(turn) * out_, std::sin(turn) * out_, up}, size * (.13f + .13f * rise), rolls * .5f);
                if (hot > 0 && ring) put(Picture::Fire, {std::cos(turn) * out_ * 1.05f, std::sin(turn) * out_ * 1.05f, up - size * .04f}, size * .24f * hot, rolls);
            }
        put(Picture::Smoke, {0, 0, capHigh + size * .13f}, size * .34f * rise, t * .2f);
        for (int k = 0; k < Stem; ++k) {
            const float share = (float(k) + .5f) / Stem, sway = size * .012f * std::sin(t * 1.3f + float(k) * 2);
            put(Picture::Smoke, {sway, -sway, capHigh * share}, size * (.13f + .05f * std::abs(share - .5f)) * ease(t / 2), float(k) * 1.7f + t * .3f);
            if (hot > 0) put(Picture::Fire, {sway, sway, capHigh * share}, size * .15f * hot, float(k) + t);
        }
        for (int k = 0; k < Low; ++k) {
            const float turn = 6.2832f * float(k) / Low + .2f, out_ = size * (.08f + .55f * ease(t / 3));
            put(Picture::Dust, {std::cos(turn) * out_, std::sin(turn) * out_, size * .035f}, size * .15f * (1 - .5f * ease(t / 8)), float(k) + t * .4f);
        }
    }

public:
    static constexpr float Lasts = 16;         // seconds of a mushroom cloud
    float quake = 0;                           // how much everything shakes, 1 to 0

    explicit Clouds(Chance& chance) : chance(chance) {}
    void clear() { puffs.clear(), shots.clear(), blazes.clear(), mushrooms.clear(), quake = 0; }

    void shot(V from, V to) {
        add(Picture::Flash, from, {}, chance.between(1.3f, 1.9f), 0, .06f);
        const V way = to - from;
        const float far_ = figure::size(way);
        shots.push_back({from, figure::unit(way), far_, 0});
    }
    void strike(V at) { add(Picture::Dust, at, {0, 0, 1.5f}, .5f, 1.2f, .5f); }
    void footfall(V at) { add(Picture::Dust, at, {chance.between(-.4f, .4f), chance.between(-.4f, .4f), .5f}, .45f, .8f, .55f); }
    void burst(V at, float wide) {
        add(Picture::Flash, at + V{0, 0, wide * .3f}, {}, wide * 2.6f, 0, .11f);
        for (int k = 0; k < 5; ++k) add(Picture::Fire, at + V{chance.between(-.25f, .25f) * wide, chance.between(-.25f, .25f) * wide, wide * .2f},
                                        {chance.between(-1.2f, 1.2f) * wide, chance.between(-1.2f, 1.2f) * wide, chance.between(.8f, 2.2f) * wide}, wide * chance.between(.6f, 1.f), wide * .6f, chance.between(.3f, .6f));
        for (int k = 0; k < 7; ++k) {              // earth thrown up in clods
            auto& clod = add(Picture::Dust, at, {chance.between(-2.2f, 2.2f) * wide, chance.between(-2.2f, 2.2f) * wide, chance.between(2.5f, 5.f) * wide}, wide * chance.between(.12f, .3f), wide * .1f, chance.between(.8f, 1.3f));
            clod.falling = 9 * wide, clod.slowing = .4f;
        }
        for (int k = 0; k < 4; ++k) add(Picture::Smoke, at + V{chance.between(-.3f, .3f) * wide, chance.between(-.3f, .3f) * wide, wide * .3f},
                                        {chance.between(-.3f, .3f) * wide, chance.between(-.3f, .3f) * wide, chance.between(.5f, 1.2f) * wide}, wide * .5f, wide * .35f, chance.between(2.5f, 4.f), -.12f * float(k));
        quake = std::min(1.f, quake + .05f * wide);
    }
    void burn(V at, float width, float seconds) { blazes.push_back({at, width, seconds, 0}); }
    void nuke(V at, float high) { mushrooms.push_back({at, high, 0}), quake = 1; }

    void tick(float seconds) {
        for (auto& b : blazes) {
            b.left -= seconds, b.next -= seconds;
            if (b.next > 0) continue;
            b.next = .16f;
            add(Picture::Fire, b.at + V{chance.between(-.3f, .3f) * b.width, chance.between(-.3f, .3f) * b.width, .2f * b.width}, {0, 0, 1.3f * b.width}, b.width * chance.between(.5f, .8f), -.4f * b.width, .7f);
            if (chance.between(0, 1) < .35f) add(Picture::Smoke, b.at + V{0, 0, b.width}, {.35f * b.width, .15f * b.width, 1.5f * b.width}, b.width * .5f, b.width * .4f, 3.f).slowing = .15f;
        }
        for (auto& p : puffs) {
            p.age += seconds;
            if (p.age < 0) continue;
            p.speed.z -= p.falling * seconds;
            p.at = p.at + p.speed * seconds, p.speed = p.speed * std::exp(-p.slowing * seconds);
            p.width += p.growth * seconds, p.roll += p.spin * seconds;
        }
        for (auto& s : shots) s.gone += 260 * seconds;
        for (auto& m : mushrooms) m.age += seconds;
        const auto drop = [](auto& all, auto done) { all.erase(std::remove_if(all.begin(), all.end(), done), all.end()); };
        drop(puffs, [](const Puff& p) { return p.age >= p.life; });
        drop(shots, [](const Shot& s) { return s.gone >= s.far_; });
        drop(blazes, [](const Blaze& b) { return b.left <= 0; });
        drop(mushrooms, [](const Mushroom& m) { return m.age >= Lasts; });
        quake = std::max(0.f, quake - .45f * seconds);
    }

    std::vector<Picture> pictures() const {
        std::vector<Picture> out;
        for (const auto& m : mushrooms) draw(m, out);
        for (const auto& p : puffs) if (p.age >= 0) {
            const float left = 1 - p.age / p.life;
            out.push_back({p.kind, p.at, p.width * std::min(1.f, left * 3) * std::min(1.f, .4f + p.age * 10), p.roll});
        }
        for (const auto& s : shots) out.push_back({Picture::Tracer, s.from + s.way * s.gone, std::min(5.f, s.far_ - s.gone + 1), 0, s.way});
        return out;
    }
};
}
