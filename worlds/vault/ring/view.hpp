// The picture from the side. The player's own body, unseen in first person, is carried behind the long window and looks through it.
// How everything was before is written on the player, so that a save made in the middle of a fight can be put right as well.
#pragma once
#include "models.hpp"
#include "../map-world/stage/script.hpp"
#include "../map-world/stage/scene_adapter.hpp"
#undef near
#undef far
#include <algorithm>
#include <cmath>

namespace ring {
using script::bits;

inline Form* player() { return *reinterpret_cast<Form**>(0x11DEA3C); }
inline void* camera() {
    const auto graph = *reinterpret_cast<void**>(0x11DEB7C);
    return graph ? scene::field<void*>(graph, 0xAC) : nullptr;
}

// Where the eyes are, how they are turned, and how much they see of one unit's width and height one unit away.
struct Lens {
    Vec eyes{};
    Transform turned = still();                         // x to the right, y ahead, z up, as the eyes see it
    float wide = .6f, tall = .33f;

    // Something that hangs before the eyes and goes with them.
    Transform before(Vec at, float scale) const {
        Transform t = turned;
        t.scale = scale;
        t.p = eyes + scene::rotate(turned, at);
        return t;
    }
};

class View {
    static constexpr float Wide = 48, Closest = 325, Farthest = 520, Room = 85, Eyes = 92, Down = 0, Follows = 7, Learns = 25, Calm = 1.5f, Nearer = 45, Frame = 262, Pane = 62;
    Script *keep = nullptr, *putBack = nullptr, *giveBack = nullptr, *look = nullptr;
    bool on = false, fresh = false;
    float middle = 0, away = Farthest, high = Eyes, down = Down;
    float room = Farthest, unused = 0;                  // the distance kept for a fight, and for how long it was more than needed
    float shaken = 0, trembled = 0;                     // how hard, and for how long already
    Vec stood{}, off{};                                 // where the eyes were put, and how far beside that the game really has them
    Lens lens_;

    // Puts the eyes of the player's body at a place in the room.
    void stand(scene::Vec eyes, float lookDown, float turn) {
        const float feet = scene::field<scene::Vec>(player(), 0x30).z, tall = std::clamp(scene::world(camera()).p.z - feet, 60.f, 140.f);
        script::number(look, bits(eyes.x), bits(eyes.y), bits(eyes.z - tall), bits(lookDown), bits(turn), bits(Wide));
    }
    // How much of a unit's width and height is seen, one unit away, as the game's camera has it now.
    static float widthNow() { return std::max(scene::field<float>(camera(), 0xDC + 4), .2f); }
    static float heightNow() { return std::max(scene::field<float>(camera(), 0xDC + 8), .1f); }
    // The same during a fight. The camera itself only learns of it when the picture is drawn; the game measures an angle on a screen of four to three.
    static float heightens() { return std::tan(Wide / 2 / 57.29578f) * .75f; }
    static float widens() { return heightens() * widthNow() / heightNow(); }
    // The window's frame stays out of the picture: nobody sees past the end of the room.
    static float inside(float where, float distance) {
        const float play = std::max(0.f, Frame - (distance - Pane) * widens());
        return std::clamp(where, -play, play);
    }
    void drift(float toMiddle, float toAway, float toHigh, float toDown, float passed) {
        toMiddle = inside(toMiddle, toAway);
        off = fresh ? Vec{} : off + (scene::world(camera()).p - stood - off) * (1 - std::exp(-passed * Learns));
        const float share = fresh ? 1.f : 1 - std::exp(-passed * Follows);
        middle += (toMiddle - middle) * share;
        away += (toAway - away) * share;
        high += (toHigh - high) * share;
        down += (toDown - down) * share;
        fresh = false;
        shaken *= std::exp(-passed * 9);
        trembled += passed;
        const Vec eyes{middle + shaken * std::sin(trembled * 71), -away, high + shaken * std::sin(trembled * 93 + 1)};
        lens_ = {eyes + off, still(), widens(), heightens()};
        turn(lens_.turned, {1, 0, 0}, -down / 57.29578f);
        stand(eyes, down, 0);
        stood = eyes;
    }

public:
    void compile() {
        keep = script::compile("keep", R"(float fWide
begin function {fWide}
if player.AuxVarGetFlt "_FCRingAway"
return
endif
player.AuxVarSetFlt "_FCRingX" (player.GetPos X)
player.AuxVarSetFlt "_FCRingY" (player.GetPos Y)
player.AuxVarSetFlt "_FCRingZ" (player.GetPos Z)
player.AuxVarSetFlt "_FCRingDown" (player.GetAngle X)
player.AuxVarSetFlt "_FCRingTurn" (player.GetAngle Z)
player.AuxVarSetFlt "_FCRingWide" fWide
player.AuxVarSetFlt "_FCRingFirst" (IsPC1stPerson)
player.AuxVarSetFlt "_FCRingArmed" (player.IsWeaponOut)
player.AuxVarSetFlt "_FCRingIdles" (GetNumericINISetting "bDisableAutoVanityMode:General")
player.AuxVarSetFlt "_FCRingNo0" (GetPlayerControlsDisabled 1 0 0 0 0 0 0)
player.AuxVarSetFlt "_FCRingNo1" (GetPlayerControlsDisabled 0 1 0 0 0 0 0)
player.AuxVarSetFlt "_FCRingNo2" (GetPlayerControlsDisabled 0 0 1 0 0 0 0)
player.AuxVarSetFlt "_FCRingNo3" (GetPlayerControlsDisabled 0 0 0 1 0 0 0)
player.AuxVarSetFlt "_FCRingNo4" (GetPlayerControlsDisabled 0 0 0 0 1 0 0)
player.AuxVarSetFlt "_FCRingNo5" (GetPlayerControlsDisabled 0 0 0 0 0 1 0)
player.AuxVarSetFlt "_FCRingNo6" (GetPlayerControlsDisabled 0 0 0 0 0 0 1)
player.AuxVarSetFlt "_FCRingAway" 1
player.SetWeaponOut 0
if IsPC1stPerson == 0
ToggleFirstPerson 1
endif
SetNumericINISetting "bDisableAutoVanityMode:General" 1
DisablePlayerControls 1 1 1 1 1 1 1
end)");
        putBack = script::compile("put back", R"(begin function {}
player.SetPosEx (player.AuxVarGetFlt "_FCRingX") (player.AuxVarGetFlt "_FCRingY") (player.AuxVarGetFlt "_FCRingZ")
player.SetAngle X (player.AuxVarGetFlt "_FCRingDown")
player.SetAngle Z (player.AuxVarGetFlt "_FCRingTurn")
SetCameraFOV (player.AuxVarGetFlt "_FCRingWide")
end)");
        // Whoever has left the room meanwhile stays where they are now.
        giveBack = script::compile("give back", R"(int iPlace
int i0
int i1
int i2
int i3
int i4
int i5
int i6
begin function {iPlace}
if player.AuxVarGetFlt "_FCRingAway" == 0
return
endif
if iPlace
player.SetPosEx (player.AuxVarGetFlt "_FCRingX") (player.AuxVarGetFlt "_FCRingY") (player.AuxVarGetFlt "_FCRingZ")
player.SetAngle X (player.AuxVarGetFlt "_FCRingDown")
player.SetAngle Z (player.AuxVarGetFlt "_FCRingTurn")
endif
SetCameraFOV (player.AuxVarGetFlt "_FCRingWide")
SetNumericINISetting "bDisableAutoVanityMode:General" (player.AuxVarGetFlt "_FCRingIdles")
EnablePlayerControls 1 1 1 1 1 1 1
let i0 := player.AuxVarGetFlt "_FCRingNo0"
let i1 := player.AuxVarGetFlt "_FCRingNo1"
let i2 := player.AuxVarGetFlt "_FCRingNo2"
let i3 := player.AuxVarGetFlt "_FCRingNo3"
let i4 := player.AuxVarGetFlt "_FCRingNo4"
let i5 := player.AuxVarGetFlt "_FCRingNo5"
let i6 := player.AuxVarGetFlt "_FCRingNo6"
if i0 + i1 + i2 + i3 + i4 + i5 + i6
DisablePlayerControls i0 i1 i2 i3 i4 i5 i6
endif
if player.AuxVarGetFlt "_FCRingFirst" == 0
ToggleFirstPerson 0
endif
if player.AuxVarGetFlt "_FCRingArmed"
player.SetWeaponOut 1
endif
player.AuxVarSetFlt "_FCRingAway" 0
end)");
        look = script::compile("look", R"(float fX
float fY
float fZ
float fDown
float fTurn
float fWide
begin function {fX, fY, fZ, fDown, fTurn, fWide}
player.SetPosEx fX fY fZ
player.SetAngle X fDown
player.SetAngle Z fTurn
SetCameraFOV fWide
end)");
    }

    bool begin() {
        Form* const body = player();
        if (!body || !camera()) return false;
        script::number(keep, bits(scene::field<float>(body, 0x65C)));
        shaken = unused = 0;
        room = Closest;
        return on = fresh = true;
    }
    const Lens& lens() const { return lens_; }
    // As the game shows it now, for something that is asked while nobody fights.
    static Lens asItIs() {
        const Transform now = scene::world(camera());
        Lens lens{now.p, still(), widthNow(), heightNow()};
        // a camera looks along its own x
        for (int row = 0; row < 3; ++row) {
            lens.turned.r[row][0] = now.r[row][2];
            lens.turned.r[row][1] = now.r[row][0];
            lens.turned.r[row][2] = now.r[row][1];
        }
        return lens;
    }
    void shake(float strength) { shaken = std::max(shaken, strength), trembled = 0; }
    // Keeps both in the picture: it goes with their middle, and at once further back when they part. It only comes closer slowly, and only when they
    // have stayed together for a while, so that it does not pump with every step.
    void follow(float a, float b, float passed) {
        if (!on || !camera()) return;
        const float half = std::abs(a - b) / 2 + Room, wanted = std::clamp(half / widens(), Closest, Farthest);
        unused = wanted < room - 1 ? unused + passed : 0;
        if (wanted > room) room = wanted;
        else if (unused > Calm) room = std::max(wanted, room - Nearer * passed);
        drift((a + b) / 2, room, Eyes, Down, passed);
    }
    // Goes up close to something on the line, and looks down on it by so many degrees.
    void closeOn(float where, float distance, float eyes, float passed, float lookDown = Down) { if (on && camera()) drift(where, distance, eyes, lookDown, passed); }
    // Whoever is asked something stands still meanwhile, and looks through their own eyes.
    void hold() const { script::number(keep, bits(scene::field<float>(player(), 0x65C))); }
    // After the fight, back to where the player stood, but still held: there is something to read before they may go.
    void stepBack() {
        script::number(putBack);
        on = false;
    }
    void end(bool samePlace) {
        script::number(giveBack, int(samePlace));
        on = false;
    }
};
}
