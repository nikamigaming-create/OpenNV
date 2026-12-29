// Dust, steam, cold and the flash of a blow, as little films that hang in the room for a moment, and the crumbs that fly from it.
#pragma once
#include "models.hpp"
#include <random>
#include <vector>

namespace ring {
enum class Puff { Steam, Cold, Dust, Smoke, Star, Guarded, Muzzle };
enum class Crumb { Sweat, Blood, Spark, Chip };

class Puffs {
    static constexpr int Pictures = 16;
    static constexpr float Heavy = 620, Floor = 2, Lies = .5f;
    struct Film { void* node; std::vector<void*> pictures; Vec at, drifts; float size, seconds, tilt, clock; int shown; };
    struct Flying { void* node; Vec at, speed; float size, left; };
    std::vector<Film> films;
    std::vector<Flying> flying;
    std::mt19937 chance{29};

    float between(float a, float b) { return std::uniform_real_distribution<float>(a, b)(chance); }

public:
    // size is half as wide as the picture.
    void burst(Models& models, Puff what, Vec at, float size, float seconds, float tilt = 0, Vec drifts = {}) {
        static const char* const Files[] = {"Steam", "Cold", "Dust", "Puff", "Star", "Guarded", "Muzzle"};
        Film film{models.hang(std::string("FCRing\\") + Files[int(what)] + ".nif"), {}, at, drifts, size, seconds, tilt, 0, -1};
        native::everything(film.node, [&](void* node) { if (native::isShape(node)) native::hide(node, true), film.pictures.push_back(node); });
        if (int(film.pictures.size()) == Pictures) films.push_back(std::move(film));
        else Models::drop(film.node);
    }
    // Somewhere between two ways, so many of them.
    void fling(Models& models, Crumb what, Vec at, int many, Vec low, Vec high, float size) {
        static const char* const Files[] = {"Sweat", "Blood", "Spark", "Chip"};
        for (int k = 0; k < many; ++k)
            if (void* const node = models.hang(std::string("FCRing\\") + Files[int(what)] + ".nif"))
                flying.push_back({node, at, {between(low.x, high.x), between(low.y, high.y), between(low.z, high.z)}, size * between(.5f, 1.3f), between(.8f, 1.2f)});
    }
    void pass(float passed) {
        for (Film& f : films) {
            f.clock += passed;
            f.at = f.at + f.drifts * passed;
            const int picture = int(f.clock / f.seconds * Pictures);
            if (picture >= Pictures) { Models::drop(f.node); continue; }
            if (picture != f.shown) {
                if (f.shown >= 0) native::hide(f.pictures[std::size_t(f.shown)], true);
                native::hide(f.pictures[std::size_t(picture)], false);
                f.shown = picture;
            }
            Transform t = still(f.size);
            turn(t, {0, 1, 0}, f.tilt);
            t.p = f.at;
            scene::setWorld(f.node, t);
        }
        for (Flying& f : flying) {
            const bool lies = f.at.z <= Floor;
            if (!lies) {
                f.speed.z -= Heavy * passed;
                f.at = f.at + f.speed * passed;
            }
            else {
                f.at.z = Floor;
                f.left = std::min(f.left, Lies);
            }
            if ((f.left -= passed) <= 0) { Models::drop(f.node); continue; }
            // Longer than wide, along its way.
            Transform t = still(f.size * std::min(1.f, f.left * 6));
            turn(t, {0, 1, 0}, lies ? 0 : -std::atan2(f.speed.z, f.speed.x));
            t.p = f.at;
            scene::setWorld(f.node, t);
        }
        std::erase_if(films, [](const Film& f) { return !f.node; });
        std::erase_if(flying, [](const Flying& f) { return !f.node; });
    }
    void leave() {
        for (Film& f : films) Models::drop(f.node);
        for (Flying& f : flying) Models::drop(f.node);
        films.clear();
        flying.clear();
    }
};
}
