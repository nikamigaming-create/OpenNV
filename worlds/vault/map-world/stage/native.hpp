// What every plugin of ours that shows models needs of the game: read one, copy it, light it, hide it.
#pragma once
#include "script.hpp"
#include "scene_adapter.hpp"
#undef near
#undef far
#include <cctype>
#include <string>
#include <vector>

namespace stage {
using scene::Transform;

// Calls into Fallout New Vegas 1.4.0.525 itself.
namespace native {
inline void* model(const char* path) {
    const auto loader = *reinterpret_cast<void**>(0x11C3B3C);
    return loader ? reinterpret_cast<void*(__thiscall*)(void*, const char*, unsigned, bool, unsigned, bool, bool)>(0x447080)(loader, path, 0, true, 0, false, true) : nullptr;
}
inline void* copyOf(void* model) { return reinterpret_cast<void*(__fastcall*)(void*, int)>(0xA5D680)(model, 0); }
inline void* asNode(void* thing) { return reinterpret_cast<void*(__thiscall*)(void*)>(scene::field<void**>(thing, 0)[3])(thing); }
inline bool isShape(void* thing) { return reinterpret_cast<void*(__thiscall*)(void*)>(scene::field<void**>(thing, 0)[6])(thing) != nullptr; }
template <typename Visit> void everything(void* node, const Visit& visit) {
    if (!node) return;
    visit(node);
    if (!asNode(node)) return;
    void** const children = scene::field<void**>(node, 0xA0);
    for (unsigned k = 0; children && k < scene::field<unsigned short>(node, 0xA6); ++k) everything(children[k], visit);
}
// Things that can be carried have a body in the world of physics, which would pull them away.
inline void withoutBody(void* node) {
    auto& body = scene::field<void*>(node, 0x1C);
    scene::release(body);
    body = nullptr;
}
// What the game does for a model it loads itself: hands its properties down, then lets its shapes look for their lamps.
inline void meetTheLamps(void* node) {
    reinterpret_cast<void(__thiscall*)(void*)>(0xA5A040)(node);
    reinterpret_cast<void(__cdecl*)(void*, int, int, int)>(0xB57BD0)(node, 0, 0, 0);
}
// Gives a shape a material of its own that shines a little. Copies of a model share theirs with everything else in the game.
inline void glow(void* shape, float strength) {
    constexpr unsigned Specular = 0x1C, Emissive = 0x28, Shine = 0x38, Strength = 0x40;
    if (!isShape(shape)) return;
    void* const own = reinterpret_cast<void*(__cdecl*)()>(0xA756D0)();
    if (!own) return;
    auto& material = scene::field<void*>(shape, 0xA4);
    if (material) std::memcpy(static_cast<char*>(own) + Specular, static_cast<char*>(material) + Specular, Emissive - Specular), std::memcpy(static_cast<char*>(own) + Shine, static_cast<char*>(material) + Shine, 8);
    scene::field<scene::Vec>(own, Emissive) = {strength, strength, strength};
    scene::field<float>(own, Strength) = 1;
    scene::retain(own), scene::release(material);
    material = own;
}
// Skin brings a picture of how light goes through it where others have one of what glows. Its ordinary picture takes that place, or
// the skin would stay black in the shade. Every copy of a model has lists of its own, and the game frees them with it.
inline void glowAsPainted(void* shader) {
    constexpr unsigned Count = 0xA8, Painted = 0xAC, Glowing = 0xB4;
    void** const painted = scene::field<void**>(shader, Painted);
    void** const glowing = scene::field<void**>(shader, Glowing);
    if (!painted || !glowing || !painted[0] || !glowing[0]) return;
    for (unsigned k = 0; k < scene::field<unsigned short>(shader, Count); ++k) scene::retain(painted[k]), scene::release(glowing[k]), glowing[k] = painted[k];
}
// The game's lamps do not shine into a model that keeps its own root. So what is under the root moves into a plain node.
inline void moveChildren(void* from, void* to) {
    std::vector<void*> all;
    void** const children = scene::field<void**>(from, 0xA0);
    for (unsigned k = 0; children && k < scene::field<unsigned short>(from, 0xA6); ++k) if (children[k]) all.push_back(children[k]);
    for (void* const child : all) scene::moveParent(child, to);
}
// Skin is drawn with pictures of one person's face and race, which only somebody alive brings along. Without this mark it
// is drawn like everything else, and not violet. Tells whether this shape is skin.
inline bool plainSkin(void* shape) {
    if (!isShape(shape)) return false;
    constexpr unsigned WithLamps = 0x10AE0D0, Kind = 0x1C, Marks = 0x20, Skinned = 0x2, OfAFace = 0x400, Tested = 0x80000000, Expected = Skinned | OfAFace | Tested;
    constexpr int Ordinary = 1, Skin = 14;
    void* const shader = scene::field<void*>(shape, 0xA8);
    if (!shader || scene::field<unsigned>(shader, 0) != WithLamps) return false;
    auto& marks = scene::field<unsigned>(shader, Marks);
    if ((marks & Expected) != Expected) return false;
    marks &= ~OfAFace;
    if (scene::field<int>(shader, Kind) == Skin) scene::field<int>(shader, Kind) = Ordinary;
    glowAsPainted(shader);
    return true;
}
// A shape shines only where it has a picture of what glows, and few have one, so its ordinary picture serves as that too. The game
// brings the pictures a while after the model, and then puts them where it likes. Tells whether there was something to do.
inline bool glowLikeItself(void* shape) {
    constexpr unsigned WithLamps = 0x10AE0D0, Count = 0xA8, Painted = 0xAC, Glowing = 0xB4;
    if (!isShape(shape)) return false;
    void* const shader = scene::field<void*>(shape, 0xA8);
    if (!shader || scene::field<unsigned>(shader, 0) != WithLamps) return false;
    void** const painted = scene::field<void**>(shader, Painted);
    void** const glowing = scene::field<void**>(shader, Glowing);
    bool changed = false;
    for (unsigned k = 0; painted && glowing && k < scene::field<unsigned short>(shader, Count); ++k) {
        if (!painted[k] || glowing[k] == painted[k]) continue;
        scene::retain(painted[k]);
        if (glowing[k]) scene::release(glowing[k]);
        glowing[k] = painted[k], changed = true;
    }
    return changed;
}
// Some models bring along what only their film needs: sparks, steam, an arm. Takes away every shape whose name begins otherwise.
inline void keepOnly(void* node, const std::string& name) {
    std::vector<void*> others;
    everything(node, [&](void* shape) { if (isShape(shape) && std::string(scene::name(shape)).rfind(name, 0) != 0) others.push_back(shape); });
    for (void* const shape : others) scene::moveParent(shape, nullptr);
}
inline void hide(void* node, bool hidden) {
    if (!node) return;
    auto& flags = scene::field<unsigned>(node, 0x30);
    flags = hidden ? flags | 1u : flags & ~1u;
}
// Wounds only show where a limb was lost. Some are pieces of the skin with a switch, others shapes with a name.
inline void hideWounds(void* node) {
    if (!isShape(node)) return;
    std::string name = scene::name(node);
    for (char& letter : name) letter = char(std::tolower(static_cast<unsigned char>(letter)));
    for (const char* const wound : {"meat", "gorecap", "limbcap", "bodycap"}) if (name.find(wound) != name.npos) hide(node, true);
    void* const skin = scene::field<void*>(node, 0xBC);
    void* const batches = skin ? scene::field<void*>(skin, 0xC) : nullptr;
    if (!batches || scene::field<unsigned>(batches, 0) != 0x109E47C) return;
    struct Piece { bool shown, starts; unsigned short number; };
    const unsigned count = scene::field<unsigned>(skin, 0x34);
    const auto pieces = scene::field<Piece*>(skin, 0x38);
    if (!count || count > 64 || count != scene::field<unsigned>(batches, 8) || !pieces) return;
    for (unsigned k = 0; k < count; ++k) if (pieces[k].number >= 100 && pieces[k].number < 1000) pieces[k].shown = false;
}
}
}
