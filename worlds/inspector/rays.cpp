// Rays against triangles, many at a time: what they meet first, from which side, and how far away.
//
// Built by rays.py when it is missing or older than this file. Only rays.py calls it.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numeric>
#include <thread>
#include <vector>

namespace {
constexpr int LEAF = 4;
constexpr int DEEP = 64;

struct Point {
    float x, y, z;
    float operator[](int axis) const { return axis == 0 ? x : axis == 1 ? y : z; }
};
Point operator-(Point a, Point b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
Point cross(Point a, Point b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
float dot(Point a, Point b) { return a.x * b.x + a.y * b.y + a.z * b.z; }

struct Box {
    Point low{1e30f, 1e30f, 1e30f};
    Point high{-1e30f, -1e30f, -1e30f};
    void add(Point p) {
        low = {std::min(low.x, p.x), std::min(low.y, p.y), std::min(low.z, p.z)};
        high = {std::max(high.x, p.x), std::max(high.y, p.y), std::max(high.z, p.z)};
    }
};

struct Triangle {
    Point a, ab, ac;
    int32_t number;
    int32_t thing;
    uint8_t kind;
};

// A node holds either two children, the first of them right after it, or a few triangles.
struct Node {
    Box box;
    int32_t second;
    int32_t first;
    int32_t count;
};

struct Scene {
    std::vector<Triangle> triangles;
    std::vector<Node> nodes;
};

Point corner(const Triangle& t, int which) {
    if (which == 0) return t.a;
    const Point side = which == 1 ? t.ab : t.ac;
    return {t.a.x + side.x, t.a.y + side.y, t.a.z + side.z};
}

float middle(const Triangle& t, int axis) { return t.a[axis] + (t.ab[axis] + t.ac[axis]) / 3; }

int build(Scene& scene, int first, int count) {
    const int here = int(scene.nodes.size());
    scene.nodes.push_back({});
    Box box, middles;
    for (int k = first; k < first + count; ++k) {
        const Triangle& t = scene.triangles[k];
        for (int which = 0; which < 3; ++which) box.add(corner(t, which));
        middles.add({middle(t, 0), middle(t, 1), middle(t, 2)});
    }
    const Point wide = middles.high - middles.low;
    const int axis = wide.x >= wide.y && wide.x >= wide.z ? 0 : wide.y >= wide.z ? 1 : 2;
    int32_t second = -1;
    if (count > LEAF) {
        const int half = count / 2;
        const auto start = scene.triangles.begin() + first;
        std::nth_element(start, start + half, start + count, [axis](const Triangle& a, const Triangle& b) { return middle(a, axis) < middle(b, axis); });
        build(scene, first, half);
        second = build(scene, first + half, count - half);
    }
    scene.nodes[here] = {box, second, first, count};
    return here;
}

bool enters(const Box& box, Point from, Point inverse, float far) {
    float near = 0;
    for (int axis = 0; axis < 3; ++axis) {
        const float one = (box.low[axis] - from[axis]) * inverse[axis];
        const float two = (box.high[axis] - from[axis]) * inverse[axis];
        near = std::max(near, std::min(one, two));
        far = std::min(far, std::max(one, two));
    }
    return near <= far * 1.00001f;
}

struct Rules {
    uint8_t wanted;                    // only triangles with one of these marks, or all if it is 0
    uint8_t passed;                    // never triangles with one of these marks
    uint8_t both;                      // the mark of a triangle that is drawn from both sides
    bool drawn;                        // only sides that the game draws
};

struct Hit {
    float far;
    int32_t number = -1;
    uint8_t back = 0;
};

Hit cast(const Scene& scene, Point from, Point way, float far, int32_t without, Rules rules) {
    Hit hit{far};
    const Point inverse = {1 / (way.x ? way.x : 1e-20f), 1 / (way.y ? way.y : 1e-20f), 1 / (way.z ? way.z : 1e-20f)};
    int stack[DEEP];
    int size = 0;
    stack[size++] = 0;
    while (size) {
        const int here = stack[--size];
        const Node& node = scene.nodes[here];
        if (!enters(node.box, from, inverse, hit.far)) continue;
        if (node.second >= 0) {
            stack[size++] = node.second;
            stack[size++] = here + 1;
            continue;
        }
        for (int k = node.first; k < node.first + node.count; ++k) {
            const Triangle& t = scene.triangles[k];
            if (t.thing == without || (t.kind & rules.passed) || (rules.wanted && !(t.kind & rules.wanted))) continue;
            const Point p = cross(way, t.ac);
            const float turn = dot(t.ab, p);
            if (std::fabs(turn) < 1e-9f) continue;
            const bool back = turn < 0;
            if (rules.drawn && back && !(t.kind & rules.both)) continue;
            const Point s = from - t.a;
            const float u = dot(s, p) / turn;
            if (u < -1e-5f || u > 1.00001f) continue;
            const Point q = cross(s, t.ab);
            const float v = dot(way, q) / turn;
            if (v < -1e-5f || u + v > 1.00001f) continue;
            const float reach = dot(t.ac, q) / turn;
            if (reach > 0 && reach < hit.far) hit = {reach, t.number, uint8_t(back)};
        }
    }
    return hit;
}
}

extern "C" {
__declspec(dllexport) void* rays_scene(const float* corners, const int32_t* things, const uint8_t* kinds, int count) {
    auto* scene = new Scene;
    scene->triangles.resize(count);
    const auto* p = reinterpret_cast<const Point*>(corners);
    for (int k = 0; k < count; ++k) scene->triangles[k] = {p[3 * k], p[3 * k + 1] - p[3 * k], p[3 * k + 2] - p[3 * k], k, things[k], kinds[k]};
    scene->nodes.reserve(size_t(count) + 1);
    if (count) build(*scene, 0, count);
    return scene;
}

__declspec(dllexport) void rays_forget(void* scene) { delete static_cast<Scene*>(scene); }

// ``far``, ``without``: one for each ray. ``without`` is a thing the ray goes through, or a number that none has.
__declspec(dllexport) void rays_cast(const void* held, const float* from, const float* ways, const float* far, const int32_t* without, int count, int wanted, int passed, int both, int drawn,
                                     float* reach, int32_t* number, uint8_t* back) {
    const auto& scene = *static_cast<const Scene*>(held);
    const auto* starts = reinterpret_cast<const Point*>(from);
    const auto* turns = reinterpret_cast<const Point*>(ways);
    const Rules rules{uint8_t(wanted), uint8_t(passed), uint8_t(both), drawn != 0};
    auto work = [&](int first, int last) {
        for (int k = first; k < last; ++k) {
            Hit hit{far[k]};
            if (!scene.nodes.empty()) hit = cast(scene, starts[k], turns[k], far[k], without[k], rules);
            reach[k] = hit.far;
            number[k] = hit.number;
            back[k] = hit.back;
        }
    };
    const int threads = std::clamp(count / 1000, 1, 12);
    std::vector<std::thread> running;
    for (int k = 0; k < threads; ++k) running.emplace_back(work, int(int64_t(count) * k / threads), int(int64_t(count) * (k + 1) / threads));
    for (auto& one : running) one.join();
}
}
