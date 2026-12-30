// One small person in the game: New Vegas's own clothes, head, hat and gun, hung together very small, with bones that we move.
// The game reads all of it from the player's own files. Tried out first on the pinball table of Filthy Casuals.
#pragma once
#include "native.hpp"
#include "war.hpp"
#include <unordered_map>

namespace stage {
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
    std::vector<void*> skins;                  // faces and hands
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
        native::everything(plain, [this](void* shape) { if (native::plainSkin(shape)) skins.push_back(shape); });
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
        kind = wanted, place = where, shine = (wanted >= Kind::Citizen && wanted < Kind::Driver) || wanted == Kind::Raider || wanted == Kind::Fiend ? White : Glow;      // white cloth and bare skin catch enough light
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
        roots.clear(), models.clear(), joints.clear(), skins.clear(), hat = gun = place = nullptr, kind = Kind::Count;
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
        // The game brings a face's own pictures late, and marks it as somebody's face again when they come.
        for (void* const skin : skins) native::plainSkin(skin), native::glowLikeItself(skin);
        scene::update(place);
        for (void* const root : roots) scene::field<Transform>(root, 0x68) = scene::world(place);
    }
};
}
