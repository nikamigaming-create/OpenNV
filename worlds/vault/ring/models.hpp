// Our own models in the room, and how things are turned.
#pragma once
#include "fight.hpp"
#include "../map-world/stage/native.hpp"
#include <map>
#include <string>

namespace ring {
namespace native = stage::native;
using scene::Transform;
using scene::Vec;

inline Transform still(float scale = 1) {
    Transform t{};
    t.r[0][0] = t.r[1][1] = t.r[2][2] = 1;
    t.scale = scale;
    return t;
}
constexpr float Pi = 3.14159265f;
// A turn about any axis of length one.
inline void turn(Transform& t, Vec axis, float angle) {
    const float c = std::cos(angle), s = std::sin(angle), d = 1 - c, a[3] = {axis.x, axis.y, axis.z};
    const float cross[3][3] = {{0, -axis.z, axis.y}, {axis.z, 0, -axis.x}, {-axis.y, axis.x, 0}};
    for (int row = 0; row < 3; ++row) {
        for (int column = 0; column < 3; ++column) t.r[row][column] = (row == column ? c : 0) + s * cross[row][column] + d * a[row] * a[column];
    }
}

// Our own models in the room, each read from its file once.
class Models {
    std::map<std::string, void*> read;

    // Our things come when the lamps have already chosen whom they light, so whatever is not bright anyway gives a little light of its own.
    static void shine(void* model) {
        constexpr unsigned WithLamps = 0x10AE0D0;       // the game's shader for things that lamps light
        constexpr float Strength = .55f;
        native::everything(model, [](void* node) {
            if (!native::isShape(node)) return;
            void* const shader = scene::field<void*>(node, 0xA8);
            if (shader && scene::field<unsigned>(shader, 0) == WithLamps) native::glow(node, Strength);
        });
    }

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
        read.clear();
        scene::release(above);
        above = nullptr;
    }
    void* hang(const std::string& path) {
        auto found = read.find(path);
        if (found == read.end()) {
            void* const model = native::model(path.c_str());
            scene::retain(model);
            found = read.emplace(path, model).first;
            if (!model) script::log("missing: %s", path.c_str());
        }
        void* const copy = found->second && above ? native::copyOf(found->second) : nullptr;
        if (!copy) return nullptr;
        scene::retain(copy);
        void* plain = reinterpret_cast<void*(__cdecl*)()>(0xA5F030)();      // a model that keeps its own root fades away and gets no light
        scene::retain(plain);
        scene::local(plain) = still();
        scene::moveParent(plain, above);
        native::moveChildren(copy, plain);
        scene::release(copy);
        native::meetTheLamps(plain);
        shine(plain);
        return plain;
    }
    static void drop(void*& thing) {
        if (thing && scene::parent(thing)) scene::moveParent(thing, nullptr);
        scene::release(thing);
        thing = nullptr;
    }
};
}
