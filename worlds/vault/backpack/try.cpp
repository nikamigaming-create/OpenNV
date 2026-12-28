// Tries the layout without the game: nothing overlaps or sticks out, the open side looks at the player, and the pointer finds each thing.
#include <cstdio>
#define NOMINMAX
#include <windows.h>
#undef near
#undef far
#include "layout.hpp"
using namespace pack;
int faults = 0;
void check(bool right, const char* what) { if (!right) ++faults, std::printf("WRONG: %s\n", what); }
bool close(float a, float b) { return std::abs(a - b) < .01f; }

int main() {
    const Eye eye{{100, 200, 300}, {1, 0, 0}, {0, 1, 0}, {0, 0, 1}};
    Pose pose;
    pose.tip = 0;
    const auto open = scene::rotate(pose.world(eye), outward(Side::Inside));
    check(close(open.y, -1), "unturned, the open side looks at the player");
    check(close(scene::rotate(pose.world(eye), {0, 0, 1}).z, 1), "the pack stands upright");
    const auto middle = pose.world(eye).p + scene::rotate(pose.world(eye), Middle) * Pose::Size;
    check(close(eye.seen(middle).x, .5f) && close(eye.seen(middle).y, .5f), "it is in the middle of the picture");
    pose.turned(3.14159265f, 0);
    check(close(scene::rotate(pose.world(eye), outward(Side::Inside)).y, 1), "half a turn later one sees its back");
    pose.turned(0, 9), pose.nearer(999);
    check(pose.tip == Pose::Steepest && pose.away == Pose::Nearest, "tipping and coming closer end somewhere");

    std::vector<Shown> things;
    const Box shapes[] = {{{-2, -1, 0}, {2, 1, 9}}, {{-1, -30, -4}, {1, 32, 5}}, {{-14, -20, -3}, {14, 21, 6}}, {{-.3f, -.3f, -.3f}, {.3f, .3f, .3f}}};
    for (int k = 0; k < Cells + Hooks; ++k) {
        const Place place = k < Cells ? cell(k) : hook(k - Cells);
        for (const Box& box : shapes) {
            const Transform t = fitted(place, box);
            Vec low{1e9f, 1e9f, 1e9f}, high{-1e9f, -1e9f, -1e9f};
            for (int c = 0; c < 8; ++c) {
                const Vec v = t.p + scene::rotate(t, {c & 1 ? box.high.x : box.low.x, c & 2 ? box.high.y : box.low.y, c & 4 ? box.high.z : box.low.z}) * t.scale;
                low = {std::min(low.x, v.x), std::min(low.y, v.y), std::min(low.z, v.z)}, high = {std::max(high.x, v.x), std::max(high.y, v.y), std::max(high.z, v.z)};
            }
            const bool sideways = place.side == Side::Left || place.side == Side::Right;
            const Vec room = sideways ? Vec{place.room.y + 6, place.room.x, place.room.z} : Vec{place.room.x, place.room.y + (place.side == Side::Inside ? 0 : 6), place.room.z};
            const Vec from = place.middle - room * .5f, to = place.middle + room * .5f;
            check(low.x > from.x - .02f && low.y > from.y - .02f && low.z > from.z - .02f && high.x < to.x + .02f && high.y < to.y + .02f && high.z < to.z + .02f, "a thing stays in its room");
            const Vec a = scene::rotate(t, {1, 0, 0}), b = scene::rotate(t, {0, 1, 0}), c = scene::rotate(t, {0, 0, 1});
            check(close(Eye::dot(scene::cross(a, b), c), 1), "nothing is mirrored");
        }
        things.push_back({place, shapes[0], fitted(place, shapes[0])});
    }
    for (const float turn : {0.f, 1.5707963f, -1.5707963f, 3.1415926f}) {
        Pose p;
        p.tip = 0, p.turn = turn;
        const Transform world = p.world(eye);
        int seen = 0;
        for (std::size_t k = 0; k < things.size(); ++k) {
            const Vec at = things[k].lies.p + scene::rotate(things[k].lies, things[k].box.middle()) * things[k].lies.scale;
            const Vec on = eye.seen(world.p + scene::rotate(world, at) * world.scale);
            const Vec away = scene::rotate(world, outward(things[k].place.side));
            if (away.y > -.9f) continue;
            ++seen, check(under(things, world, eye, on.x, on.y) == int(k), "the pointer finds the thing it is on");
        }
        std::printf("turned %.0f degrees: %d things to be picked\n", turn * 57.29578f, seen);
    }
    check(under(things, Pose{}.world(eye), eye, .01f, .01f) < 0, "beside the pack there is nothing");
    std::printf(faults ? "%d faults\n" : "all right\n", faults);
    return faults != 0;
}
