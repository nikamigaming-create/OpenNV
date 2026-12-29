// The picture from the side. The player's own body, unseen in first person, is carried behind the long window and looks through it.
// How everything was before is written on the player, so that a save made in the middle of a fight can be put right as well.
#pragma once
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

class View {
    static constexpr float Wide = 48, Closest = 300, Farthest = 520, Room = 85, Eyes = 102, Down = 0, Follows = 7;
    Script *keep = nullptr, *giveBack = nullptr, *look = nullptr;
    bool on = false, fresh = false;
    float middle = 0, away = Farthest, high = Eyes, down = Down;

    // Puts the eyes of the player's body at a place in the room.
    void stand(scene::Vec eyes, float lookDown, float turn) {
        const float feet = scene::field<scene::Vec>(player(), 0x30).z, tall = std::clamp(scene::world(camera()).p.z - feet, 60.f, 140.f);
        script::number(look, bits(eyes.x), bits(eyes.y), bits(eyes.z - tall), bits(lookDown), bits(turn), bits(Wide));
    }
    void drift(float toMiddle, float toAway, float toHigh, float toDown, float passed) {
        const float share = fresh ? 1.f : 1 - std::exp(-passed * Follows);
        middle += (toMiddle - middle) * share, away += (toAway - away) * share, high += (toHigh - high) * share, down += (toDown - down) * share, fresh = false;
        stand({middle, -away, high}, down, 0);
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
        return on = fresh = true;
    }
    // Keeps both in the picture: it goes with their middle, and further back when they are far apart.
    void follow(float a, float b, float passed) {
        void* const eye = camera();
        if (!on || !eye) return;
        const float right = scene::field<float>(eye, 0xDC + 4);                  // how much of a unit's width is seen, one unit away
        const float half = std::abs(a - b) / 2 + Room, wanted = std::clamp(half / std::max(right, .2f), Closest, Farthest);
        drift((a + b) / 2, wanted, Eyes, Down, passed);
    }
    // Goes up close to something on the line, and looks down on it by so many degrees.
    void closeOn(float where, float distance, float eyes, float passed, float lookDown = Down) { if (on && camera()) drift(where, distance, eyes, lookDown, passed); }
    void end(bool samePlace) {
        script::number(giveBack, int(samePlace));
        on = false;
    }
};
}
