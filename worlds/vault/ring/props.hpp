// Our own models whose parts move, such as the baby and the shower.
#pragma once
#include "props_parts.hpp"
#include "models.hpp"
#include <span>
#include <string_view>

namespace ring {

class Prop {
    struct Moving { std::string_view name; void* shape; Vec pivot; };
    void* node = nullptr;
    std::vector<Moving> moving;

    Moving* find(std::string_view name) {
        for (Moving& m : moving) if (m.name == name) return &m;
        return nullptr;
    }

public:
    void* root() const { return node; }
    explicit operator bool() const { return node != nullptr; }
    bool hang(Models& models, const char* file, std::span<const Part> parts) {
        node = models.hang(std::string("FCRing\\") + file + ".nif");
        std::vector<void*> shapes;
        native::everything(node, [&](void* thing) { if (native::isShape(thing)) shapes.push_back(thing); });
        if (shapes.size() != parts.size()) { script::log("%s has %d shapes instead of %d", file, int(shapes.size()), int(parts.size())); drop(); return false; }
        for (std::size_t k = 0; k < shapes.size(); ++k) {
            moving.push_back({parts[k].name, shapes[k], {parts[k].x, parts[k].y, parts[k].z}});
            move(parts[k].name, still());
        }
        return true;
    }
    void drop() { Models::drop(node), moving.clear(); }
    void hangAt(const Transform& where) { if (node) scene::setWorld(node, where); }
    void put(Vec where, float turned = 0, float scale = 1) {
        if (!node) return;
        Transform t = still(scale);
        turn(t, {0, 0, 1}, turned);
        t.p = where;
        scene::setWorld(node, t);
    }
    // Turns a part around its own point, and shifts it by t.p.
    void move(std::string_view name, Transform t) {
        Moving* const m = find(name);
        if (m) {
            t.p = t.p + m->pivot;
            scene::local(m->shape) = t;
        }
    }
    void hide(std::string_view name, bool hidden) { if (Moving* const m = find(name)) native::hide(m->shape, hidden); }
    Vec pivot(std::string_view name) { Moving* const m = find(name); return m ? m->pivot : Vec{}; }
};

inline Transform turned(Vec axis, float angle, Vec shift = {}) {
    const float length = std::sqrt(axis.x * axis.x + axis.y * axis.y + axis.z * axis.z);
    Transform t = still();
    turn(t, axis * (1 / length), angle);
    t.p = shift;
    return t;
}
// 0 before a moment, 1 after another, and soft in between.
inline float ease(float clock, float from, float to) {
    const float share = std::clamp((clock - from) / (to - from), 0.f, 1.f);
    return share * share * (3 - 2 * share);
}
}
