// How a small person stands, walks, runs, aims, strikes, falls and cheers. Pure geometry: where each bone of New Vegas's own body goes.
// A person faces +y, x is to the right, z up, in the units of the game's own bodies (128 tall).
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>

namespace figure {

struct V {
    float x = 0, y = 0, z = 0;
};
inline V operator+(V a, V b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
inline V operator-(V a, V b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
inline V operator*(V a, float s) { return {a.x * s, a.y * s, a.z * s}; }
inline float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline V cross(V a, V b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
inline float size(V a) { return std::sqrt(dot(a, a)); }
inline V unit(V a) { const float s = size(a); return s > 1e-6f ? a * (1 / s) : V{0, 0, 1}; }
inline V blend(V a, V b, float share) { return a + (b - a) * share; }

// A turn and a shift, without any change of size.
struct Rigid {
    V x{1, 0, 0}, y{0, 1, 0}, z{0, 0, 1};     // where the three axes go
    V at;

    V turned(V p) const { return x * p.x + y * p.y + z * p.z; }
    V operator()(V p) const { return turned(p) + at; }
    Rigid operator*(const Rigid& inner) const { return {turned(inner.x), turned(inner.y), turned(inner.z), (*this)(inner.at)}; }
};
inline Rigid around(V axis, float angle) {
    axis = unit(axis);
    const float c = std::cos(angle), s = std::sin(angle);
    const auto turn = [&](V p) { return p * c + cross(axis, p) * s + axis * (dot(axis, p) * (1 - c)); };
    return {turn({1, 0, 0}), turn({0, 1, 0}), turn({0, 0, 1}), {}};
}
// The same turn, but around a place that stays where it is.
inline Rigid about(V place, Rigid turn) {
    turn.at = place - turn.turned(place);
    return turn;
}
inline Rigid shift(V by) {
    Rigid all;
    all.at = by;
    return all;
}
// The turn that brings one direction and its side to another direction and side.
inline Rigid aligned(V from, V fromSide, V to, V toSide) {
    const V a = unit(from), c = unit(cross(a, fromSide)), b = cross(c, a), p = unit(to), r = unit(cross(p, toSide)), q = cross(r, p);
    const auto turn = [&](V v) { return p * dot(a, v) + q * dot(b, v) + r * dot(c, v); };
    return {turn({1, 0, 0}), turn({0, 1, 0}), turn({0, 0, 1}), {}};
}

// The joints of the game's human body as its outfits have them. Left ones are the mirror of these.
namespace joint {
constexpr V Pelvis{0, .7f, 67.8f}, Spine{0, 2.2f, 74}, Spine1{0, 2.3f, 81.5f}, Spine2{0, 2, 90.5f}, Neck{0, -1.1f, 107.4f};
constexpr V Shoulder{13.7f, -3.1f, 102.6f}, Elbow{29, -3.8f, 94.4f}, Wrist{44.3f, -.3f, 85.3f};
constexpr V Hip{7, .7f, 67.8f}, Knee{6.8f, 2.1f, 35.8f}, Ankle{6.6f, -2, 7.1f};
}
inline V sided(V right, int side) { return side ? right : V{-right.x, right.y, right.z}; }

enum Bone { PelvisBone, SpineBone, Spine1Bone, ChestBone, HeadBone, UpperArmL, UpperArmR, ForearmL, ForearmR, HandL, HandR, ThighL, ThighR, CalfL, CalfR, FootL, FootR, BoneCount };

// Which part a bone of an outfit belongs to, by its name in the game.
inline Bone boneOf(const char* name) {
    if (std::strncmp(name, "Bip01 ", 6)) return PelvisBone;
    name += 6;
    if (!std::strcmp(name, "Spine")) return SpineBone;
    if (!std::strcmp(name, "Spine1")) return Spine1Bone;
    if (!std::strcmp(name, "Head") || !std::strncmp(name, "Neck1", 5)) return HeadBone;
    if (!std::strncmp(name, "Spine2", 6) || !std::strncmp(name, "Neck", 4) || std::strstr(name, "Clavicle") || std::strstr(name, "Pauldron")) return ChestBone;
    const int right = name[0] == 'R';
    const auto either = [right](Bone left) { return Bone(left + right); };
    if (std::strstr(name, "UpArm") || std::strstr(name, "UpperArm")) return either(UpperArmL);
    if (std::strstr(name, "Fore")) return either(ForearmL);
    if (std::strstr(name, "Hand") || std::strstr(name, "Finger") || std::strstr(name, "Thumb")) return either(HandL);
    if (std::strstr(name, "Thigh")) return either(ThighL);
    if (std::strstr(name, "Calf")) return either(CalfL);
    if (std::strstr(name, "Foot") || std::strstr(name, "Toe")) return either(FootL);
    return PelvisBone;
}

struct Body {
    std::array<Rigid, BoneCount> bones;
    Rigid gun;                                 // the gun's own axes: x along the barrel, y up, z to the right
};

// What a person does with the limbs. Places are in the person's own space.
struct Stance {
    V hips;                                    // moved from their usual place
    float turn = 0, lean = 0, tilt = 0;        // of the chest: to the left, forward, to the right, in radians
    float look = 0, nod = 0;
    V foot[2] = {{-9, -2, 7.1f}, {9, -2, 7.1f}};
    float toes[2] = {.15f, -.15f};             // feet turned to the left
    float heel[2] = {0, 0};                    // lifted heels
    V hand[2] = {{-17, 4, 62}, {17, 4, 62}};
    V gunAt{17, 6, 60}, gunWay{0, .5f, -.8f}, gunUp{0, .8f, .5f};
    bool twoHanded = false, holdsGun = true;
};

namespace detail {
// A limb of two bones that reaches for a place and bends towards ``bend``. Gives the joint in the middle and the end.
inline void reach(V from, V to, float upper, float lower, V bend, V& middle, V& end) {
    const V way = to - from;
    const float far_ = std::clamp(size(way), std::abs(upper - lower) + .5f, upper + lower - .05f);
    const V ahead = unit(way), side = unit(bend - ahead * dot(bend, ahead));
    const float along = (upper * upper - lower * lower + far_ * far_) / (2 * far_);
    middle = from + ahead * along + side * std::sqrt(std::max(0.f, upper * upper - along * along));
    end = from + ahead * far_;
}
// The bone that led from a to b now leads from p to q, with its bend to ``side``.
inline Rigid bone(V a, V b, V oldSide, V p, V q, V side) {
    Rigid all = aligned(b - a, oldSide, q - p, side);
    all.at = p - all.turned(a);
    return all;
}
}

inline Body pose(const Stance& s) {
    Body body;
    auto& bones = body.bones;
    const Rigid third = around({0, 0, 1}, s.turn / 3) * around({1, 0, 0}, -s.lean / 3) * around({0, 1, 0}, s.tilt / 3);
    bones[PelvisBone] = shift(s.hips) * about(joint::Pelvis, around({0, 0, 1}, s.turn * .35f));
    bones[SpineBone] = bones[PelvisBone] * about(joint::Spine, third);
    bones[Spine1Bone] = bones[SpineBone] * about(joint::Spine1, third);
    bones[ChestBone] = bones[Spine1Bone] * about(joint::Spine2, third);
    // The head keeps looking ahead, whatever the chest does.
    const Rigid gaze = around({0, 0, 1}, s.look) * around({1, 0, 0}, -s.nod);
    const V neck = bones[ChestBone](joint::Neck);
    bones[HeadBone] = gaze;
    bones[HeadBone].at = neck - gaze.turned(joint::Neck);

    V hand[2] = {s.hand[0], s.hand[1]};
    if (s.holdsGun) {
        const V way = unit(s.gunWay), right = unit(cross(way, s.gunUp)), up = cross(right, way);
        body.gun = {way, up, right, s.gunAt};
        hand[1] = body.gun({-5, -3, 1});
        if (s.twoHanded) hand[0] = body.gun({17, 0, -2});
    }
    for (int side = 0; side < 2; ++side) {
        const V shoulderWas = sided(joint::Shoulder, side), elbowWas = sided(joint::Elbow, side), wristWas = sided(joint::Wrist, side);
        const V shoulder = bones[ChestBone](shoulderWas), out = {side ? 1.f : -1.f, 0, 0};
        V elbow, wrist;
        detail::reach(shoulder, hand[side], size(elbowWas - shoulderWas), size(wristWas - elbowWas), out * .5f + V{0, -.35f, -1}, elbow, wrist);
        const V bent = elbow - (shoulder + wrist) * .5f, bentWas = V{0, -1, 0};
        bones[UpperArmL + side] = detail::bone(shoulderWas, elbowWas, bentWas, shoulder, elbow, bent);
        bones[ForearmL + side] = detail::bone(elbowWas, wristWas, bentWas, elbow, wrist, bent);
        bones[HandL + side] = bones[ForearmL + side];

        const V hipWas = sided(joint::Hip, side), kneeWas = sided(joint::Knee, side), ankleWas = sided(joint::Ankle, side);
        const V hip = bones[PelvisBone](hipWas);
        V knee, ankle;
        const V toes = {-std::sin(s.toes[side]), std::cos(s.toes[side]), 0};
        detail::reach(hip, s.foot[side], size(kneeWas - hipWas), size(ankleWas - kneeWas), toes + out * .12f, knee, ankle);
        const V ahead = {0, 1, 0};
        bones[ThighL + side] = detail::bone(hipWas, kneeWas, ahead, hip, knee, toes);
        bones[CalfL + side] = detail::bone(kneeWas, ankleWas, ahead, knee, ankle, toes);
        const Rigid foot = around({0, 0, 1}, s.toes[side]) * around({1, 0, 0}, -s.heel[side]);
        bones[FootL + side] = foot;
        bones[FootL + side].at = ankle - foot.turned(ankleWas);
    }
    return body;
}

// ---------------------------------------------------------------- what people do

inline Stance mixed(const Stance& a, const Stance& b, float share) {
    Stance m = share < .5f ? a : b;
    m.hips = blend(a.hips, b.hips, share);
    const auto mix = [share](float p, float q) { return p + (q - p) * share; };
    m.turn = mix(a.turn, b.turn), m.lean = mix(a.lean, b.lean), m.tilt = mix(a.tilt, b.tilt), m.look = mix(a.look, b.look), m.nod = mix(a.nod, b.nod);
    for (int k = 0; k < 2; ++k) {
        m.foot[k] = blend(a.foot[k], b.foot[k], share), m.hand[k] = blend(a.hand[k], b.hand[k], share);
        m.toes[k] = mix(a.toes[k], b.toes[k]), m.heel[k] = mix(a.heel[k], b.heel[k]);
    }
    m.gunAt = blend(a.gunAt, b.gunAt, share), m.gunWay = blend(a.gunWay, b.gunWay, share), m.gunUp = blend(a.gunUp, b.gunUp, share);
    return m;
}

// Gun at the shoulder, feet apart. ``kick``: 1 just after a shot, then back to 0. ``down``: the barrel's fall, as a share.
inline Stance aiming(bool rifle, float kick, float down = 0, float breath = 0) {
    Stance s;
    s.hips = {0, -1.5f, -3.5f + .3f * breath};
    s.foot[0] = {-7, 10, 7.1f}, s.foot[1] = {10, -13, 7.1f};
    s.toes[0] = -.05f, s.toes[1] = -.9f;
    s.turn = rifle ? -.75f : -.25f, s.lean = .16f - .10f * kick;
    s.nod = rifle ? .10f : 0, s.look = 0;
    s.twoHanded = true;
    s.gunWay = {0, 1, -down + .16f * kick}, s.gunUp = {0, 0, 1};
    s.gunAt = rifle ? V{7, 12 - 3 * kick, 100.f + .4f * breath + kick} : V{3, 27 - 4 * kick, 101 + 3 * kick};
    return s;
}

// ``step`` counts whole strides; a stride is two steps.
constexpr float Stride = 62;                  // units forward in one
inline Stance walking(float step, bool rifle) {
    Stance s;
    for (int side = 0; side < 2; ++side) {
        const float t = step + .5f * float(side) - std::floor(step + .5f * float(side));
        const bool swings = t > .6f;
        const float share = swings ? (t - .6f) / .4f : t / .6f;
        const float y = swings ? -18 + 36 * share : 18 - 36 * share;
        s.foot[side] = {side ? 6.f : -6.f, y - 2, 7.1f + (swings ? 8 * std::sin(3.1416f * share) : 0)};
        s.heel[side] = swings ? .5f * (1 - share) : .35f * std::max(0.f, share - .7f) / .3f;
        s.toes[side] = side ? -.1f : .1f;
    }
    const float sway = std::sin(6.2832f * step);
    s.hips = {0, 0, -2.5f + 1.2f * std::cos(12.566f * step)};
    s.lean = .14f, s.turn = -.25f + .1f * sway;
    s.twoHanded = rifle;
    s.gunAt = rifle ? V{12, 13, 82 + sway} : V{15, 16, 80 + sway};
    s.gunWay = rifle ? V{-.62f, .62f, -.18f} : V{0, .9f, -.42f};
    s.gunUp = {0, 0, 1};
    s.hand[0] = {-17, 6 + 10 * sway, 66};
    return s;
}

// Down on the right knee, gun at the shoulder.
inline Stance kneeling(bool rifle, float kick, float down = 0, float breath = 0) {
    constexpr float Lower = 31;
    Stance s = aiming(rifle, kick, down, breath);
    s.hips = s.hips + V{0, -3, -Lower}, s.gunAt = s.gunAt + V{0, 1, -Lower};
    s.foot[0] = {-8, 21, 7.1f}, s.foot[1] = {9, -25, 11};
    s.toes[0] = .1f, s.toes[1] = -.2f, s.heel[1] = 1.1f;
    return s;
}

// Running flat out, bent forward. ``step`` counts strides as in walking, but each is longer.
constexpr float Bound = 118;
inline Stance running(float step, bool rifle) {
    Stance s;
    for (int side = 0; side < 2; ++side) {
        const float t = step + .5f * float(side) - std::floor(step + .5f * float(side));
        const bool swings = t > .38f;
        const float share = swings ? (t - .38f) / .62f : t / .38f;
        const float y = swings ? -30 + 58 * share : 28 - 58 * share;
        s.foot[side] = {side ? 5.f : -5.f, y, 7.1f + (swings ? 27 * std::sin(3.1416f * std::pow(share, .7f)) : 0)};
        s.heel[side] = swings ? 1.1f * (1 - share) : .6f * share;
        s.toes[side] = 0;
    }
    const float sway = std::sin(6.2832f * step);
    s.hips = {0, 0, -6 + 3 * std::abs(std::cos(6.2832f * step))};
    s.lean = .34f, s.turn = -.2f + .2f * sway, s.nod = -.05f;
    s.twoHanded = rifle;
    s.gunAt = rifle ? V{13, 15, 80 + 2 * sway} : V{17, 14 - 12 * sway, 78};
    s.gunWay = rifle ? V{-.7f, .55f, .05f} : V{0, .8f, .2f};
    s.gunUp = {0, 0, 1};
    s.hand[0] = {-17, 8 + 16 * sway, 76};
    return s;
}

// A blade from over the shoulder down to the front. ``share`` runs from 0 to 1 in one blow.
inline Stance striking(float share) {
    Stance s = aiming(false, 0);
    s.twoHanded = false;
    const float blow = share < .45f ? 0 : std::min(1.f, (share - .45f) / .25f), back = share < .45f ? share / .45f : 1 - blow;
    s.gunAt = {16 - 14 * blow, 6 + 24 * blow, 88 + 30 * back - 12 * blow};
    s.gunWay = {-.2f - .5f * blow, .25f + .75f * blow, .9f * back - .5f * blow}, s.gunUp = {0, -1 + blow, .4f + blow};
    s.hand[0] = {-22, 16 - 10 * blow, 82};
    s.turn = -.6f * back + .55f * blow, s.lean = .1f + .35f * blow;
    return s;
}

inline Stance cheering(float time, bool rifle) {
    Stance s;
    const float up = std::abs(std::sin(time * 6));
    s.hips = {0, 0, -5 + 9 * up};
    for (auto& foot : s.foot) foot.z += std::max(0.f, 9 * up - 4);
    s.gunAt = {17, 4, 128 + 8 * up}, s.gunWay = {rifle ? -.75f : -.2f, .1f, .75f}, s.gunUp = {.7f, 0, .7f};
    s.hand[0] = {-24, 6, 126 + 8 * up};
    s.nod = -.25f;
    return s;
}

inline Stance throwing(float share) {
    Stance s = aiming(false, 0);
    s.twoHanded = false;
    const float swing = share < .55f ? -1 + .2f * share : -1 + 2.2f * (share - .55f) / .45f;
    s.gunAt = {20, 22 * swing, 112 + 12 * (1 - std::abs(swing))}, s.gunWay = {0, .3f, .9f}, s.gunUp = {0, -.9f, .3f};
    s.hand[0] = {-20, 24, 92};
    s.turn = -.5f * -swing, s.lean = .2f * swing;
    return s;
}

// Limp: what is left of a stance when its owner falls. The whole body is turned over by whoever places it.
inline Stance limp(float share, float whim) {
    Stance s;
    s.hips = {0, 0, -5 * share};
    s.lean = -.35f * share, s.tilt = .3f * whim * share, s.nod = -.5f * share, s.look = .7f * whim * share;
    s.hand[0] = {-34, 8, 80 + 26 * share}, s.hand[1] = {36, 2, 84 + 14 * share};
    s.foot[0] = {-13, 4 + 10 * share * whim, 10}, s.foot[1] = {14, -4 - 9 * share * whim, 9};
    s.holdsGun = false;
    return s;
}
}
