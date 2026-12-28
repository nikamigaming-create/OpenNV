// One small person in the game: New Vegas's own clothes, head, hat and gun, hung together very small, with bones that we move.
// The game reads all of it from the player's own files. Tried out first on the pinball table of Filthy Casuals.
#pragma once
#include "script.hpp"
#include "scene_adapter.hpp"
#undef near
#undef far
#include "war.hpp"
#include <unordered_map>

namespace stage {
using scene::Transform;

struct Clothes { const char *suit, *head, *hat, *gun; };
inline const Clothes& clothesOf(Kind kind) {
    static constexpr const char* Man = "Characters\\Head\\HeadHuman.NIF";
    static constexpr const char *Service = "weapons\\2handautomatic\\ServiceRifle.NIF", *Marksman = "weapons\\2handautomatic\\marksman.nif", *AntiMateriel = "weapons\\2handrifle\\antimaterialRifle.NIF",
                                *Laser = "weapons\\2handrifle\\laserrifle.nif", *Hunting = "weapons\\2handrifle\\huntingrifle.nif", *Cowboy = "weapons\\2handrifle\\CowboyRepeater.NIF",
                                *Machete = "weapons\\1handmelee\\machete.nif", *Gladius = "weapons\\1handmelee\\gladiusmachete.NIF", *NineMm = "weapons\\1handpistol\\9mm.NIF", *Magnum = "weapons\\1handpistol\\357revolver.NIF";
    static constexpr Clothes wardrobe[int(Kind::Count)] = {
        {"armor\\troupers\\ArmorNVNCRTrooper.NIF", Man, "armor\\headgear\\TrooperHelmet\\TrooperHelm.NIF", Service},
        {"armor\\combatranger\\combatranger.NIF", nullptr, "armor\\headgear\\combatrangerhelmet\\combatrangerhelmet.NIF", AntiMateriel},
        {"armor\\combatarmor\\m\\outfitm.nif", Man, "armor\\headgear\\combatarmorhelmet\\m\\combatarmorhelmetm.nif", Marksman},
        {"armor\\advancedpowerarmor\\adpowerarmor.nif", nullptr, "armor\\headgear\\advancedpowerarmorhelm\\adpowerarmorhelm.nif", Laser},
        {"armor\\legion\\legionRecruit.NIF", Man, "armor\\headgear\\legionhelmets\\legionBandana.NIF", Machete},
        {"armor\\legion\\legionPrime.NIF", Man, "armor\\headgear\\legionhelmets\\legionFeatherhead01.NIF", NineMm},
        {"armor\\centurion\\centurion_m.nif", Man, "armor\\headgear\\centurionhelm\\centurionhelmet.nif", Gladius},
        {"Armor\\RaiderArmor01\\M\\Outfit.NIF", Man, "Characters\\Hair\\HairRaiderSpike.NIF", Magnum},
        {"Armor\\RaiderArmor02\\outfitM.NIF", Man, "armor\\headgear\\fiendhelmet\\fiendhelmet02.NIF", Hunting},
        {"Armor\\WastelandSettler01\\M\\Outfit.NIF", Man, "armor\\headgear\\cowboyhat\\CowboyHat.nif", Cowboy},
        {"armor\\powdergang\\powdergang01.NIF", Man, "Characters\\Hair\\HairMessy01.NIF", Magnum},
        {"Armor\\1950StyleCasual01\\M\\Outfit.NIF", Man, "Armor\\HeadGear\\1950StyleHat\\M\\SuitHat.NIF", nullptr},
        {"Armor\\1950StyleSuit\\M\\Outfit.NIF", Man, "Armor\\HeadGear\\1950StyleHat\\M\\SuitHat.NIF", nullptr},
        {"Armor\\1950StyleCasual02\\OutfitM.NIF", Man, "Characters\\Hair\\HairMessy01.NIF", nullptr},
        {"armor\\PetroChico\\petrochico_outfit.NIF", Man, "Armor\\HeadGear\\Hat1950sCap\\Hat1950sAdultCap.NIF", nullptr},
        {"Armor\\LeatherArmor\\M\\OutfitM.NIF", Man, "Armor\\HeadGear\\Hat1950sCap\\Hat1950sAdultCap.NIF", nullptr}};
    return wardrobe[int(kind)];
}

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
inline bool takesLight(void* shape) {
    constexpr unsigned WithLamps = 0x10AE0D0;
    void* const shader = isShape(shape) ? scene::field<void*>(shape, 0xA8) : nullptr;
    return shader && scene::field<unsigned>(shader, 0) == WithLamps;
}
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
// is drawn like everything else, and not violet.
inline void plainSkin(void* shape) {
    if (!isShape(shape)) return;
    constexpr unsigned WithLamps = 0x10AE0D0, Kind = 0x1C, Marks = 0x20, Skinned = 0x2, OfAFace = 0x400, Tested = 0x80000000, Expected = Skinned | OfAFace | Tested;
    constexpr int Ordinary = 1, Skin = 14;
    void* const shader = scene::field<void*>(shape, 0xA8);
    if (!shader || scene::field<unsigned>(shader, 0) != WithLamps) return;
    auto& marks = scene::field<unsigned>(shader, Marks);
    if ((marks & Expected) != Expected) return;
    marks &= ~OfAFace;
    if (scene::field<int>(shader, Kind) == Skin) scene::field<int>(shader, Kind) = Ordinary;
    glowAsPainted(shader);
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

// One read of each file; everybody wears copies of it.
class Wardrobe {
    std::unordered_map<std::string, void*> models;

public:
    std::vector<std::string> missing;
    void* plain = nullptr;                     // an empty node, to be copied
    ~Wardrobe() { clear(); }
    void clear() {
        for (auto& [path, model] : models) scene::release(model);
        models.clear(), missing.clear();
    }
    bool has(const char* path) const { return !path || models.count(path); }
    void* model(const char* path) {
        const auto found = models.find(path);
        if (found != models.end()) return found->second;
        void* const made = native::model(path);
        if (made) scene::retain(made);
        else missing.push_back(path);
        return models[path] = made;
    }
};

class Doll {
    struct Joint { void* node; int bone; Transform home; };
    void* place = nullptr;                     // an empty place of our own model, which carries all the rest
    std::vector<void*> models;                 // plain nodes, one for each piece of clothing
    std::vector<void*> roots;                  // where the pieces came from: the game still measures skin from there
    std::vector<Joint> joints;
    void *hat = nullptr, *gun = nullptr;

    static Transform transform(const figure::Rigid& r, float scale = 1) {
        Transform t{};
        const V axes[3] = {r.x, r.y, r.z};
        for (int c = 0; c < 3; ++c) t.r[0][c] = axes[c].x, t.r[1][c] = axes[c].y, t.r[2][c] = axes[c].z;
        t.p = {r.at.x, r.at.y, r.at.z}, t.scale = scale;
        return t;
    }
    static figure::Rigid rigid(const Transform& t) { return {{t.r[0][0], t.r[1][0], t.r[2][0]}, {t.r[0][1], t.r[1][1], t.r[2][1]}, {t.r[0][2], t.r[1][2], t.r[2][2]}, {t.p.x, t.p.y, t.p.z}}; }

    void gather(void* node, bool top) {
        if (!node) return;
        native::hideWounds(node);
        if (!native::asNode(node)) return;
        if (!top && !std::strncmp(scene::name(node), "Bip01", 5)) joints.push_back({node, figure::boneOf(scene::name(node)), scene::local(node)});
        void** const children = scene::field<void**>(node, 0xA0);
        for (unsigned k = 0; children && k < scene::field<unsigned short>(node, 0xA6); ++k) gather(children[k], false);
    }
    void* wear(Wardrobe& wardrobe, const char* path) {
        void* const original = path ? wardrobe.model(path) : nullptr;
        void* const model = original ? native::copyOf(original) : nullptr;
        if (!model) return nullptr;
        scene::retain(model);
        native::everything(model, native::withoutBody);
        void* const plain = native::copyOf(wardrobe.plain);
        scene::moveParent(plain, place);
        scene::local(plain) = transform({});
        native::moveChildren(model, plain);
        roots.push_back(model);
        native::everything(plain, native::plainSkin);
        native::meetTheLamps(plain);
        native::everything(plain, [this](void* shape) { native::glow(shape, shine); });
        models.push_back(plain);
        return plain;
    }

public:
    static constexpr float Glow = .34f;        // so that nobody is ever quite black
    float shine = Glow;
    static constexpr float White = .06f;       // the clothes from before the war are bright enough
    static constexpr const char *LeftHand = "characters\\_Male\\LeftHand.nif", *RightHand = "characters\\_Male\\RightHand.nif";
    Kind kind = Kind::Count;

    void dress(Wardrobe& wardrobe, void* where, Kind wanted) {
        undress();
        kind = wanted, place = where, shine = wanted >= Kind::Citizen && wanted < Kind::Driver ? White : Glow;
        const Clothes& clothes = clothesOf(wanted);
        for (const char* const path : {clothes.suit, clothes.head, clothes.head ? LeftHand : nullptr, clothes.head ? RightHand : nullptr}) if (void* const model = wear(wardrobe, path)) gather(model, true);
        if (void* const model = wear(wardrobe, clothes.hat)) {
            const auto before = joints.size();
            gather(model, true);
            if (joints.size() == before) hat = model;          // most hats have no bones and sit on the head's place
        }
        gun = wear(wardrobe, clothes.gun);
    }
    void undress() {
        for (void* const model : models) scene::moveParent(model, nullptr);
        forget();
    }
    // The room is gone, and everything that hung in it.
    void forget() {
        for (void* const root : roots) scene::release(root);
        roots.clear(), models.clear(), joints.clear(), hat = gun = place = nullptr, kind = Kind::Count;
    }

    void show(const Person& p) {
        const bool seen = p.doing != Person::Doing::Away;
        native::hide(place, !seen);
        if (!seen) return;
        auto standing = War::standing(p);
        standing.at = standing.at * Size + p.at;
        scene::local(place) = transform(standing, Size);
        const figure::Body body = figure::pose(War::stance(p));
        for (const auto& joint : joints) scene::local(joint.node) = transform(body.bones[std::size_t(joint.bone)] * rigid(joint.home), joint.home.scale);
        if (hat) scene::local(hat) = transform(body.bones[figure::HeadBone] * figure::shift({0, .4f, 112.8f}));
        if (gun) native::hide(gun, !p.alive()), scene::local(gun) = transform(body.gun);
        scene::update(place);
        for (void* const root : roots) scene::field<Transform>(root, 0x68) = scene::world(place);
    }
};
}
