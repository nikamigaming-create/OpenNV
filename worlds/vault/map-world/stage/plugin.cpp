// The small stage on the map in the vault. A script writes the name of a story into the player's *FCPlay; the story is then
// played with New Vegas's own people, very small, and *FCPlaying is 1 until it is over. Nothing of it is ever saved.
#include "doll.hpp"
#include "play.hpp"
#include "tale.hpp"
#include "projector.hpp"
#include <array>
#include <memory>
#include <unordered_map>

namespace {
using namespace stage;
using script::log;

constexpr int Places = 96, Bombs = 8;
constexpr unsigned FirstMusic = 0x950;          // in the order of Scenery::Music
constexpr unsigned FirstSound = 0x940;          // in the order of War::Sound, and then these two
constexpr unsigned Winding = 0x947, Clicking = 0x948;
constexpr unsigned StageNumber = 0x932;         // the stage's own number in OpenNV.esp
const char* const PictureNames[Picture::KindCount] = {"Fire", "Smoke", "Dust", "Flash", "Tracer"};

std::string folder;
Ground ground;
std::unique_ptr<War> war;
std::unique_ptr<Play> play;
bool ready = false, worn = false, playing = false;
bool opening = false, armed = false, offered = false;
Projector projector;

struct Calls { Script *lamp, *sound, *music, *menu, *inWorld, *asked, *over, *stage, *sit, *look, *stand, *intro, *introTick, *introEnd; } calls{};

void compileCalls() {
    using script::compile;
    calls.intro = compile("opening", R"(begin function {}
if player.AuxVarGetFlt "*FCMapState" == 2 && player.AuxVarGetFlt "_FCMapOpening"
    player.AuxVarSetFlt "*FCMapState" 3
    SetFunctionValue 1
endif
end)");
    calls.introTick = compile("opening clock", R"(float fClock
int iOffer
int iScore
int iEngine
begin function {fClock, iOffer, iScore, iEngine}
if player.AuxVarGetFlt "*FCMapState" != 3
    SetFunctionValue -1
    return
endif
player.AuxVarSetFlt "*FCMapWait" 0
player.AuxVarSetFlt "*FCMapTime" fClock
if iOffer
    MessageExAlt 3 "Any key skips"
endif
if iScore
    player.AuxVarSetFlt "*FCScoreCue" iScore
endif
if iEngine
    player.AuxVarSetFlt "*FCRoadPitch" 1.08
    player.AuxVarSetFlt "*FCRoadLoop" 1
endif
SetFunctionValue (GetNumKeysPressed || GetNumMouseButtonsPressed || (IsButtonPressed 4096) || (IsButtonPressed 8192) || (IsButtonPressed 16384) || (IsButtonPressed 32768) || (IsButtonPressed 16))
end)");
    calls.introEnd = compile("opening end", R"(int iState
begin function {iState}
if player.AuxVarGetFlt "*FCMapState" == 3
    player.AuxVarSetFlt "*FCMapState" iState
    player.AuxVarSetFlt "*FCRoadLoop" 0
    DisablePlayerControls 1 1 1 0 0 0 1
endif
end)");
    calls.menu = script::scripts->expression("MenuMode");
    calls.inWorld = compile("in the world", "begin function {}\nif MenuMode 1013 || MenuMode 1007\nreturn\nendif\nif eval player.GetParentCell\nSetFunctionValue 1\nendif\nend");
    calls.lamp = compile("lamp", "int number\nint on\nref rLamp\nbegin function {number, on}\nlet rLamp := BuildRef (GetModIndex \"OpenNV.esp\") number\nif on\nrLamp.Enable\nelse\nrLamp.Disable\nendif\nend");
    calls.sound = compile("sound", "int number\nref rStage\nref rSound\nbegin function {number}\nlet rStage := GetFormFromMod \"OpenNV.esp\" \"000932\"\nlet rSound := BuildRef (GetModIndex \"OpenNV.esp\") number\nrStage.PlaySound3D rSound\nend");
    calls.music = compile("music", "int number\nref rMusic\nbegin function {number}\nlet rMusic := BuildRef (GetModIndex \"OpenNV.esp\") number\nPlayMusic rMusic\nend");
    calls.asked = compile("asked", "begin function {}\nSetFunctionValue (player.AuxVarGetStr \"*FCPlay\")\nplayer.AuxVarErase \"*FCPlay\"\nend");
    calls.over = compile("over", "int on\nbegin function {on}\nplayer.AuxVarSetFlt \"*FCPlaying\" on\nend");
    calls.stage = compile("stage", "int number\nbegin function {number}\nif IsModLoaded \"OpenNV.esp\"\nSetFunctionValue (BuildRef (GetModIndex \"OpenNV.esp\") number)\nendif\nend");
    calls.sit = compile("sit", "begin function {}\nplayer.SetWeaponOut 0\nif IsPC1stPerson == 0\nToggleFirstPerson 1\nendif\nDisablePlayerControls 1 1 1 1 1 1 1\nend");
    calls.look = compile("look", "float fX\nfloat fY\nfloat fZ\nfloat fDown\nfloat fTurn\nfloat fWide\nbegin function {fX, fY, fZ, fDown, fTurn, fWide}\nplayer.SetPosEx fX fY fZ\nplayer.SetAngle X fDown\nplayer.SetAngle Z fTurn\nSetCameraFOV fWide\nend");
    calls.stand = compile("stand", "float fX\nfloat fY\nfloat fZ\nfloat fDown\nfloat fTurn\nfloat fWide\nbegin function {fX, fY, fZ, fDown, fTurn, fWide}\nplayer.SetPosEx fX fY fZ\nplayer.SetAngle X fDown\nplayer.SetAngle Z fTurn\nSetCameraFOV fWide\nEnablePlayerControls 1 1 1 1 1 1 1\nend");
}

double seconds() {
    static const LARGE_INTEGER every = [] { LARGE_INTEGER f; QueryPerformanceFrequency(&f); return f; }();
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    return double(now.QuadPart) / double(every.QuadPart);
}

Form* player() { return *reinterpret_cast<Form**>(0x11DEA3C); }
void* camera() {
    const auto graph = *reinterpret_cast<void**>(0x11DEB7C);
    return graph ? scene::field<void*>(graph, 0xAC) : nullptr;
}

// ---------------------------------------------------------------- the stage's own model

class Stand {
    void* root = nullptr;
    std::array<void*, Places> places{}, shades{};
    std::array<void*, Bombs> bombs{};
    std::array<void*, Thing::Most> spots{};
    std::array<std::string, Thing::Most> standing;          // which model hangs in each spot
    std::array<std::vector<void*>, Picture::KindCount> pictures;
    std::array<Doll, Places> dolls;

    static Transform facing(V at, V ahead, V up, float scale) {        // y away from whoever looks, z up
        const V right = figure::unit(figure::cross(ahead, up)), over = figure::cross(right, ahead);
        Transform t{};
        const V axes[3] = {right, ahead, over};
        for (int c = 0; c < 3; ++c) t.r[0][c] = axes[c].x, t.r[1][c] = axes[c].y, t.r[2][c] = axes[c].z;
        t.p = {at.x, at.y, at.z}, t.scale = scale;
        return t;
    }
    static void put(void* node, const Transform& to) { native::hide(node, false), scene::local(node) = to, scene::update(node); }

public:
    Wardrobe wardrobe;

    bool here() const { return root != nullptr; }
    void* node() const { return root; }
    scene::Vec origin() const { return scene::world(root).p; }

    // The game builds the room when somebody comes in and drops it when they go.
    void attach(void* model) {
        if (model == root) return;
        leave();
        if (!model) return;
        scene::retain(model), root = model;
        const auto named = [&](const char* name, int number, const char* form) { char text[32]; snprintf(text, sizeof text, form, name, number); return scene::find(root, text); };
        for (int k = 0; k < Places; ++k) places[std::size_t(k)] = named("Person", k, "%s%02d"), native::hide(shades[std::size_t(k)] = named("Shade", k, "%s%02d"), true);
        for (int k = 0; k < Bombs; ++k) native::hide(bombs[std::size_t(k)] = named("Bomb", k, "%s%d"), true);
        for (int k = 0; k < Thing::Most; ++k) native::hide(spots[std::size_t(k)] = named("Thing", k, "%s%02d"), true);
        standing = {};
        wardrobe.plain = places[0] ? native::copyOf(places[0]) : nullptr, scene::retain(wardrobe.plain), native::hide(wardrobe.plain, false);
        int found = 0;
        for (int kind = 0; kind < Picture::KindCount; ++kind) {
            auto& all = pictures[std::size_t(kind)];
            all.clear();
            for (int k = 0; k < MostPictures[kind]; ++k) all.push_back(named(PictureNames[kind], k, "%s%02d")), native::hide(all.back(), true), found += all.back() != nullptr;
        }
        log("The stage is here: %d pictures, person's place %s.", found, places[0] ? "found" : "MISSING");
    }
    void leave() {
        for (auto& doll : dolls) doll.undress();
        wardrobe.clear();
        scene::release(wardrobe.plain), wardrobe.plain = nullptr;
        scene::release(root);
        root = nullptr;
    }
    void empty() {
        if (!root) return;
        for (void* const p : places) native::hide(p, true);
        for (void* const s : shades) native::hide(s, true);
        for (void* const b : bombs) native::hide(b, true);
        for (void* const t : spots) native::hide(t, true);
        for (auto& all : pictures) for (void* const p : all) native::hide(p, true);
        // The game takes the lamps away from them when somebody leaves the room, so the next story dresses everybody anew.
        for (auto& doll : dolls) doll.undress();
        standing = {};
    }

    void hang(std::size_t spot, const std::string& path) {
        void* const node = spots[spot];
        if (!node || standing[spot] == path) return;
        standing[spot] = path;
        native::moveChildren(node, nullptr);
        void* const original = wardrobe.model(path.c_str());
        void* const model = original ? native::copyOf(original) : nullptr;
        if (!model) return;
        scene::retain(model);
        native::everything(model, native::withoutBody);
        native::moveChildren(model, node);
        scene::release(model);
        native::meetTheLamps(node);
        if (path.find("OpenNV") == path.npos) native::everything(node, [](void* shape) { native::glow(shape, Doll::Glow); });
    }
    void show(const std::vector<Thing>& things) {
        for (std::size_t k = 0; k < spots.size(); ++k) {
            // A lamp that goes on passes over what is hidden. So a thing whose turn has not come is there all the time, as small as a grain.
            constexpr float Grain = .001f;
            if (k >= things.size()) {
                if (standing[k].empty()) native::hide(spots[k], true);
                else put(spots[k], facing({0, -60, 39}, {0, 1, 0}, {0, 0, 1}, Grain));
                continue;
            }
            const Thing& t = things[k];
            hang(k, t.model);
            const V ahead{-std::sin(t.facing), std::cos(t.facing), 0};
            V up{0, 0, 1};
            if (t.grounded) {                                       // wheels stand on the slope of the land
                const V across{2, 0, ground.high(t.at.x + 1, t.at.y) - ground.high(t.at.x - 1, t.at.y)}, along{0, 2, ground.high(t.at.x, t.at.y + 1) - ground.high(t.at.x, t.at.y - 1)};
                up = figure::unit(figure::cross(across, along));
            }
            const V right = figure::unit(figure::cross(ahead, up));
            put(spots[k], facing(t.at, figure::cross(up, right), up, t.seen ? t.size : Grain));
        }
    }

    // One piece of clothing or one person a frame, so that nothing stutters. Says whether everybody is dressed.
    bool dress(const std::vector<std::pair<int, Kind>>& cast, const std::vector<std::string>& models) {
        for (const auto& path : models) if (!wardrobe.has(path.c_str())) { wardrobe.model(path.c_str()); return false; }
        // The things hang in their places before the lamp is switched on: it lights only what it finds there.
        for (std::size_t k = 0; k < std::min(models.size(), spots.size()); ++k)
            if (standing[k] != models[k]) { hang(k, models[k]), native::hide(spots[k], true); return false; }
        for (const auto& [number, kind] : cast) {
            const Clothes& clothes = clothesOf(kind);
            for (const char* const path : {clothes.suit, clothes.head, clothes.hat, clothes.gun, Doll::LeftHand, Doll::RightHand})
                if (path && !wardrobe.has(path)) { wardrobe.model(path); return false; }
        }
        for (const auto& [number, kind] : cast) {
            Doll& doll = dolls[std::size_t(number)];
            if (number >= Places || !places[std::size_t(number)] || doll.kind == kind) continue;
            doll.dress(wardrobe, places[std::size_t(number)], kind);
            native::hide(places[std::size_t(number)], true);
            return false;
        }
        return true;
    }

    void show(const War& now, V eye) {
        const int people = std::min(Places, int(now.people.size()));
        for (int k = 0; k < Places; ++k) {
            void* const shade = shades[std::size_t(k)];
            const bool here = k < people && now.people[std::size_t(k)].doing != Person::Doing::Away;
            if (k < people && dolls[std::size_t(k)].kind != Kind::Count) dolls[std::size_t(k)].show(now.people[std::size_t(k)]);
            else native::hide(places[std::size_t(k)], true);
            native::hide(shade, !here);
            if (!here || !shade) continue;
            // The soft shadow under everybody lies on the slope of the land.
            const Person& p = now.people[std::size_t(k)];
            constexpr float Reach = 1.2f;
            const V across{2 * Reach, 0, ground.high(p.at.x + Reach, p.at.y) - ground.high(p.at.x - Reach, p.at.y)}, along{0, 2 * Reach, ground.high(p.at.x, p.at.y + Reach) - ground.high(p.at.x, p.at.y - Reach)};
            const V up = figure::unit(figure::cross(across, along)), way = figure::unit(along);
            const float lies = p.doing == Person::Doing::Lies ? 1.7f : 1;
            put(shade, facing({p.at.x, p.at.y, ground.high(p.at.x, p.at.y) + .09f}, way, up, 2.7f * lies));
        }
        for (int k = 0; k < Bombs; ++k) {
            void* const bomb = bombs[std::size_t(k)];
            if (k >= int(now.bombs.size())) { native::hide(bomb, true); continue; }
            const auto& b = now.bombs[std::size_t(k)];
            put(bomb, facing(b.at, {0, 1, 0}, {0, 0, 1}, b.great ? 3.2f : 1.4f));
        }
        std::array<int, Picture::KindCount> used{};
        for (const auto& p : now.clouds.pictures()) {
            auto& number = used[std::size_t(p.kind)];
            const auto& all = pictures[std::size_t(p.kind)];
            if (number >= int(all.size())) continue;
            const V ahead = figure::unit(p.at - eye);
            V up{0, 0, 1};
            if (p.kind == Picture::Tracer) up = figure::cross(p.along, ahead);        // its length lies along its way
            else {
                const V right = figure::unit(figure::cross(ahead, up)), over = figure::cross(right, ahead);
                up = over * std::cos(p.roll) + right * std::sin(p.roll);
            }
            if (figure::size(up) < .05f) continue;
            put(all[std::size_t(number++)], facing(p.at, ahead, figure::unit(up), p.width));
        }
        for (int kind = 0; kind < Picture::KindCount; ++kind)
            for (int k = used[std::size_t(kind)]; k < int(pictures[std::size_t(kind)].size()); ++k) native::hide(pictures[std::size_t(kind)][std::size_t(k)], true);
    }
} stand;

// ---------------------------------------------------------------- the camera of the flat game

// The camera is the player, who is carried along. In a headset nobody's head is ever moved.
class Film {
    bool on = false;
    float usual = 75, clock = 0;
    scene::Vec stood, faced;

public:
    void show(const View& view, float shake, float passed) {
        const auto body = player();
        void* const eye = camera();
        if (worn || !body || !eye) return;
        auto& at = scene::field<scene::Vec>(body, 0x30);
        if (!on) {
            on = true, stood = at, faced = scene::field<scene::Vec>(body, 0x24), usual = scene::field<float>(body, 0x65C);
            script::number(calls.sit);
        }
        clock += passed;
        const auto origin = stand.origin();
        const float high = std::clamp(scene::world(eye).p.z - at.z, 60.f, 140.f);          // from the feet to the eyes
        const V trembles = V{std::sin(clock * 51), std::sin(clock * 43 + 1), std::sin(clock * 59 + 2)} * (shake * .55f), way = view.to - view.at;
        const float turn = std::atan2(way.x, way.y) * 57.29578f, down = -std::atan2(way.z, std::hypot(way.x, way.y)) * 57.29578f;
        using script::bits;
        script::number(calls.look, bits(origin.x + view.at.x + trembles.x), bits(origin.y + view.at.y + trembles.y), bits(origin.z + view.at.z + trembles.z - high), bits(down + trembles.z * .5f), bits(turn + trembles.x * .5f), bits(view.wide));
    }
    void end() {
        if (!on) return;
        on = false;
        using script::bits;
        script::number(calls.stand, bits(stood.x), bits(stood.y), bits(stood.z), bits(faced.x * 57.29578f), bits(faced.z * 57.29578f), bits(usual));
    }
    void forget() { on = false; }
} film;

V eye() {
    void* const seen = camera();
    if (!seen) return {0, -300, 150};
    const auto at = scene::world(seen).p - stand.origin();
    return {at.x, at.y, at.z};
}

// ---------------------------------------------------------------- a story

// What stands in the room, by the numbers that the mod's builder wrote down: "name", "traffic", "map" or "lamp", and the number.
class Room {
    std::vector<unsigned> names, traffic, lamps;
    unsigned map = 0;
    std::array<void*, Towns::Count> towns{};
    bool dark = false, on = false, ruined = false;
    Scenery::Music music = Scenery::TheRooms;
    static constexpr int Clean = 0x935, Ruined = 0x938;                // the stage's own two lamps

    static void* root(unsigned number) {
        Form* const thing = script::form(calls.stage, int(number));
        return thing ? scene::root(thing) : nullptr;
    }

public:
    bool read(const std::string& path) {
        std::ifstream file(path);
        std::string what;
        unsigned number;
        while (file >> what >> std::hex >> number)
            if (what == "name") names.push_back(number);
            else if (what == "traffic") traffic.push_back(number);
            else if (what == "lamp") lamps.push_back(number);
            else if (what == "map") map = number;
        return map && !names.empty() && !traffic.empty() && !lamps.empty();
    }
    void lampsOf(bool shine) { for (const unsigned number : lamps) script::number(calls.lamp, int(number), int(shine)); }
    // A lamp looks for the shapes it shines on when it is switched on, so it waits until everybody is dressed.
    void set(bool begins) {
        on = begins, ruined = false;
        script::number(calls.lamp, Clean, int(begins)), script::number(calls.lamp, Ruined, 0);
        for (const unsigned number : names) native::hide(root(number), begins);
        void* const land = root(map);
        for (int k = 0; k < Towns::Count; ++k) {
            char text[16];
            snprintf(text, sizeof text, "Town%02d", k);
            towns[std::size_t(k)] = land ? scene::find(land, text) : nullptr;
        }
        if (!begins) show({});
    }
    void show(const Scenery& now) {
        for (int k = 0; k < Towns::Count; ++k) native::hide(towns[std::size_t(k)], now.towns.dark[std::size_t(k)]);
        for (const unsigned number : traffic) native::hide(root(number), now.still);
        if (on && now.ruined != ruined) ruined = now.ruined, script::number(calls.lamp, Clean, int(!ruined)), script::number(calls.lamp, Ruined, int(ruined));
        if (now.music != music) music = now.music, script::number(calls.music, int(FirstMusic) + int(music));
        if (now.roomDark == dark) return;
        dark = now.roomDark;
        lampsOf(!dark);
    }
} room;

void finish(int result = 5) {
    if (!playing) return;
    playing = false;
    film.end(), room.set(false);
    if (opening) script::number(calls.introEnd, result);
    projector.close();
    opening = false;
    script::number(calls.over, 0);
    log("The story is over after %.1f seconds. Side 1 has %d left, side 2 has %d.", play->time(), war->living(1), war->living(2));
    for (const auto& fault : play->faults) log("  %s", fault.c_str());
    stand.empty();
}
// ---------------------------------------------------------------- how far the stories of the lands have come

// tales/<land>.txt says what is to be seen and when. What the player saw last is kept in the save, an ending in endings.txt beside
// it: the game goes back to before the last battle once its film is over, and the ending would be forgotten with it.
class Lands {
    struct Land { std::string name; Tale tale; std::vector<Script*> when, lost, seen, keep; std::vector<void*> spots; };
    struct Wish { std::size_t land, beat, model; };
    std::vector<Land> lands;
    std::vector<Wish> wishes;                                       // still to be hung up, one in every frame
    std::vector<std::string> endings;                               // "<life> <land> <ending>"
    Script *life{}, *inTheRoom{};
    void* table = nullptr;
    float waits = 0, asks = 0, looks = 0;                          // until the next piece moves, an ending is looked for, the story is asked
    std::size_t moving = std::size_t(-1);
    int beat = -1;

    std::string ending(const std::string& who, const std::string& land) const {
        for (auto line = endings.rbegin(); line != endings.rend(); ++line) {
            std::istringstream in(*line);
            std::string whose, where, what;
            if (in >> whose >> where >> what && whose == who && where == land) return what;
        }
        return {};
    }
    std::string whose() const { return std::to_string(int(script::number(life))); }
    void ask() {
        const std::string who = whose();
        for (Land& land : lands) {
            std::vector<int> now;
            for (std::size_t k = 0; k < land.tale.beats.size(); ++k)
                now.push_back(land.lost[k] && script::number(land.lost[k]) ? 2 : land.when[k] && script::number(land.when[k]) ? 1 : 0);
            land.tale.know(now, ending(who, land.name));
        }
    }
    static Transform upright(const Beat& b, float high) {
        const float turn = -b.facing * .0174533f, tilt = b.tilt * .0174533f, c = std::cos(turn), s = std::sin(turn), cc = std::cos(tilt), ss = std::sin(tilt);
        Transform t{};
        t.r[0][0] = c, t.r[0][1] = -s * cc, t.r[0][2] = s * ss, t.r[1][0] = s, t.r[1][1] = c * cc, t.r[1][2] = -c * ss, t.r[2][1] = ss, t.r[2][2] = cc;
        t.p = {b.at.x, b.at.y, high}, t.scale = b.size;
        return t;
    }
    void place(Land& land, std::size_t k) {
        const Beat& b = land.tale.beats[k];
        void* const node = land.spots[k];
        const float out = lamps == Shine ? b.risen() : 1, ground_ = ground.high(b.at.x, b.at.y);
        constexpr float Deep = 40, Around = 100;                    // the Lucky 38 is the tallest; everything turns while it is wound up
        Beat now = b;
        now.facing -= (1 - out) * Around;
        const float tall = b.tilt || b.ending ? 24 : heights[std::make_pair(&land - lands.data(), k)];
        scene::local(node) = upright(now, ground_ - (1 - out) * (tall > 0 ? tall + 2 : Deep));
        // What is hidden would never be lit, so a place that is still in the table is there as a grain. The lamps pass over a grain
        // too, so everything stands on the table for a moment while they look for what they shine on.
        if (out <= 0 && lamps == Shine) scene::local(node).scale = .001f;
        scene::update(node), native::hide(node, false);
    }
    void placeAll() { for (Land& land : lands) for (std::size_t k = 0; k < land.spots.size(); ++k) place(land, k); }
    // The room's lamps shine on what was there when they went on. So they go off and on once, while the picture is still coming up.
    void lightAgain(float passed) {
        constexpr float Looking = .25f;
        switch (lamps) {
        case Off: placeAll(), room.lampsOf(false), lamps = On; break;
        case On: room.lampsOf(true), lamps = Look, looking = Looking; break;
        case Look: if ((looking -= passed) <= 0) lamps = Shine, placeAll(); break;
        case Shine: break;
        }
    }
    struct Pair { std::size_t operator()(const std::pair<std::ptrdiff_t, std::size_t>& p) const { return std::size_t(p.first) * 64 + p.second; } };
    std::unordered_map<std::pair<std::ptrdiff_t, std::size_t>, float, Pair> heights;

    void hang(const Wish& wish) {
        Land& land = lands[wish.land];
        const Beat& b = land.tale.beats[wish.beat];
        void* const spot = land.spots[wish.beat];
        void* const original = stand.wardrobe.model(b.models[wish.model].path.c_str());
        void* const model = original ? native::copyOf(original) : nullptr;
        if (!model) { log("  missing: %s", b.models[wish.model].path.c_str()); return; }
        scene::retain(model), native::everything(model, native::withoutBody);
        void* const plain = reinterpret_cast<void*(__cdecl*)()>(0xA5F030)();
        Transform at{};
        const float turn = b.models[wish.model].turn * -.0174533f;
        at.r[0][0] = at.r[1][1] = std::cos(turn), at.r[1][0] = std::sin(turn), at.r[0][1] = -at.r[1][0], at.r[2][2] = at.scale = 1;
        const V from = b.models[wish.model].at;
        at.p = {from.x, from.y, from.z};
        scene::local(plain) = at, scene::moveParent(plain, spot);
        native::moveChildren(model, plain);
        scene::release(model);
        if (const std::string& only = b.models[wish.model].only; !only.empty()) native::keepOnly(plain, only);
        native::meetTheLamps(plain);
        // The lamps hang above, and one looks at the fronts, so every piece of the game shines a little. Ours are painted for this room.
        if (b.models[wish.model].path.find("OpenNV") == std::string::npos) native::everything(plain, [&](void* shape) { native::glow(shape, b.light); });
        // How tall it is, so that it comes out of the ground from the first moment on.
        scene::update(spot);
        std::vector<scene::Box> shapes;
        scene::boxes(plain, shapes);
        const auto world = scene::world(spot);
        float& tall = heights[std::make_pair(std::ptrdiff_t(wish.land), wish.beat)];
        for (const auto& shape : shapes) for (int k = 0; k < 8; ++k) {
            const auto t = scene::world(shape.node);
            const scene::Vec v = t.p + scene::rotate(t, {k & 1 ? shape.hi.x : shape.lo.x, k & 2 ? shape.hi.y : shape.lo.y, k & 4 ? shape.hi.z : shape.lo.z}) * t.scale;
            tall = std::max(tall, v.z - world.p.z);
        }
        place(land, wish.beat);
    }

    // The pictures of a model come later than the model, so it is asked again and again whether something has come.
    void letShine() {
        for (const Land& land : lands) for (void* const spot : land.spots) native::everything(spot, native::glowLikeItself);
    }
    // The game keeps the room for a while after somebody has left it. When they come back it takes the lamps and the shine away from
    // whatever it has not put there itself, so with every coming everything is hung up anew.
    void hangAll(void* root) {
        if (root == table) for (const Land& land : lands) for (void* const node : land.spots) scene::moveParent(node, nullptr);
        leave(), table = root;
        if (!root) return;
        ask();
        for (std::size_t l = 0; l < lands.size(); ++l) {
            Land& land = lands[l];
            for (std::size_t k = 0; k < land.tale.beats.size(); ++k) {
                land.tale.beats[k].out = std::clamp(float(script::number(land.seen[k])), 0.f, 1.f);        // as it was when the player last looked
                void* const node = reinterpret_cast<void*(__cdecl*)()>(0xA5F030)();
                scene::retain(node), scene::moveParent(node, root), land.spots.push_back(node), place(land, k);
                for (std::size_t m = 0; m < land.tale.beats[k].models.size(); ++m) wishes.push_back({l, k, m});
            }
        }
        waits = 2.5f, looks = 0, beat = -1;
    }

public:
    void read() {
        WIN32_FIND_DATAA one{};
        const HANDLE all = FindFirstFileA((folder + "tales\\*.txt").c_str(), &one);
        if (all != INVALID_HANDLE_VALUE) {
            do {
                Land land;
                land.name = one.cFileName, land.name.resize(land.name.size() - 4);
                if (!land.tale.read(folder + "tales\\" + one.cFileName)) { log("%s", land.tale.fault.c_str()); continue; }
                if (!script::number(script::scripts->expression(("IsModLoaded \"" + land.tale.from + "\"").c_str()))) continue;        // that game is not here
                for (const Beat& b : land.tale.beats) {
                    for (const auto& [words, to] : {std::pair{&b.when, &land.when}, std::pair{&b.lost, &land.lost}}) to->push_back(words->empty() ? nullptr : script::compile(words->c_str(), land.tale.asked(*words).c_str()));
                    const std::string kept = "player.AuxVar%s \"*FCTale_" + land.name + "_" + b.name + "\"";
                    char text[200];
                    snprintf(text, sizeof text, kept.c_str(), "GetFlt"), land.seen.push_back(script::scripts->expression(text));
                    snprintf(text, sizeof text, ("float fOut\nbegin function {fOut}\n" + kept + " fOut\nend").c_str(), "SetFlt"), land.keep.push_back(script::compile("keep", text));
                }
                lands.push_back(std::move(land));
            } while (FindNextFileA(all, &one));
            FindClose(all);
        }
        std::ifstream file(folder + "endings.txt");
        for (std::string line; std::getline(file, line);) endings.push_back(line);
        life = script::compile("life", "float fLife\nbegin function {}\nlet fLife := player.AuxVarGetFlt \"*FCLife\"\nif fLife == 0\nlet fLife := 1 + (Rand 0 1000000)\nlet fLife := Floor fLife\nplayer.AuxVarSetFlt \"*FCLife\" fLife\nendif\nSetFunctionValue fLife\nend");
        inTheRoom = script::compile("in the room", "int number\nref rStage\nbegin function {number}\nlet rStage := BuildRef (GetModIndex \"OpenNV.esp\") number\nif eval player.GetParentCell == rStage.GetParentCell\nSetFunctionValue 1\nendif\nend");
        log("%u lands have a story.", unsigned(lands.size()));
    }
    // Wherever the player is: an ending is written down in the moment it comes.
    void watch(float passed) {
        if ((asks -= passed) > 0) return;
        asks = 2;
        const std::string who = whose();
        for (const Land& land : lands) for (std::size_t k = 0; k < land.tale.beats.size(); ++k) {
            const Beat& b = land.tale.beats[k];
            if (!b.ending || !land.when[k] || !script::number(land.when[k]) || ending(who, land.name) == b.name) continue;
            endings.push_back(who + " " + land.name + " " + b.name);
            std::ofstream(folder + "endings.txt", std::ios::app) << endings.back() << "\n";
            log("The story of %s is over: %s.", land.name.c_str(), b.name.c_str());
            waits = 0;
        }
    }
    void leave() {
        for (Land& land : lands) { for (void* const node : land.spots) scene::release(node); land.spots.clear(); }
        table = nullptr, wishes.clear();
    }
    // ``root``: the stage's own model, there while the player is in the room.
    void show(void* root, bool warOnIt, float passed) {
        const bool here = root && script::number(inTheRoom, int(StageNumber)) != 0, came = here && !there;
        there = here;
        if (root != table || came) hangAll(root);
        if (!root) return;
        if (!wishes.empty()) {
            hang(wishes.front()), wishes.erase(wishes.begin());
            if (wishes.empty()) letShine(), lamps = Off;
            return;
        }
        if (lamps != Shine) { lightAgain(passed); return; }
        if (warOnIt) { for (Land& land : lands) for (void* const node : land.spots) native::hide(node, true); hidden = true; return; }
        if (hidden) { hidden = false, placeAll(); }
        if (there && (looks -= passed) <= 0) looks = 1, ask(), letShine();
        if (!there || (waits -= passed) > 0) return;
        for (std::size_t l = 0; l < lands.size(); ++l) {
            Land& land = lands[l];
            const int now = land.tale.tick(passed);
            if (now < 0) continue;
            if (now != beat || l != moving) beat = now, moving = l, script::number(calls.sound, int(Winding));
            const Beat& b = land.tale.beats[std::size_t(now)];
            place(land, std::size_t(now));
            if (b.out == b.to) {
                script::number(calls.sound, int(Clicking)), beat = -1, waits = .4f;
                script::number(land.keep[std::size_t(now)], script::bits(b.to)), log("%s: %s stands at %.1f.", land.name.c_str(), b.name.c_str(), b.to);
            }
            return;
        }
    }

private:
    enum { Off, On, Look, Shine } lamps = Shine;                    // what they have to do next
    float looking = 0;                                              // how long they still look for what they shine on
    bool hidden = false, there = false;
} lands;

std::vector<std::pair<int, Kind>> cast;
std::vector<std::string> models;
bool dressed = false;
double worst = 0;

// Of many shots in one moment a few are enough.
std::array<float, War::Sound::Count> quietUntil{};
void hear() {
    constexpr float Between[War::Sound::Count] = {.05f, .12f, .08f, .07f, .10f, 1, 8};
    for (const auto& sound : war->sounds) {
        auto& until = quietUntil[std::size_t(sound.what)];
        if (play->time() < until) continue;
        script::number(calls.sound, int(FirstSound) + int(sound.what)), until = float(play->time()) + Between[sound.what];
    }
    war->sounds.clear();
}

void begin(const std::string& name) {
    finish();
    quietUntil = {};
    if (name.find_first_of("\\/:") != name.npos || !play->read(folder + "plays\\" + name + ".txt", *war)) { log("No story called %s.", name.c_str()); return; }
    cast = play->cast(), models = play->models(), dressed = false, playing = true, worst = 0;
    opening = name == "opening";
    armed = false, offered = false;
    script::number(calls.over, 1);
    log("%s: %u people.", name.c_str(), unsigned(cast.size()));
}

void frame() {
    static double last = seconds();
    const double now = seconds();
    const float whole = float(now - last), passed = std::min(whole, .05f);
    last = now;
    if (!script::number(calls.inWorld)) { lands.leave(), stand.leave(), film.forget(), projector.close(), playing = opening = false; return; }
    lands.watch(passed);
    Form* const ref = script::form(calls.stage, int(StageNumber));
    void* const model = ref ? scene::root(ref) : nullptr;
    if (model != stand.node()) lands.leave();
    stand.attach(model);
    if (!stand.here()) { if (playing) film.forget(), projector.close(), playing = opening = false; return; }
    if (script::number(calls.menu)) return;
    lands.show(stand.node(), playing, passed);
    const std::string asked = script::text(calls.asked);
    if (!asked.empty()) begin(asked);
    if (!playing) return;
    if (!dressed) {
        if (!stand.dress(cast, models)) return;
        dressed = true, stand.show(*war, eye()), room.set(true);
        for (const auto& path : stand.wardrobe.missing) log("  missing: %s", path.c_str());
        if (opening) {
            // A manual play is still available without moving to the real cab.
            opening = script::number(calls.intro) == 1;
            if (opening && worn) projector.open();
        }
        log("Everybody is dressed.");
        return;
    }
    worst = std::max(worst, double(whole));
    play->tick(passed, *war);
    if (opening) {
        const float at = float(play->time());
        const bool offer = !offered && at >= 2;
        offered = offered || offer;
        const double down = script::number(calls.introTick, script::bits(at), int(offer), std::exchange(play->scenery.score, 0), int(play->scenery.engine));
        // Whatever is still held from the menu is not a wish. The next press is, from the first second on.
        if (down < 0 || (down > 0 && armed)) { finish(); return; }
        armed = armed || down == 0;
        if (play->hasView()) projector.show(play->view(), at, war->clouds.quake);
    }
    hear();
    if (play->hasView()) film.show(play->view(), war->clouds.quake, passed);
    stand.show(*war, eye()), stand.show(play->scenery.things), room.show(play->scenery);
    if (play->over()) log("Longest frame %.1f ms, our own share of the last one %.2f ms.", worst * 1000, (seconds() - now) * 1000), finish(play->faults.empty() ? 4 : 6);
}

void __cdecl heard(Message* message) {
    switch (message->type) {
    case DeferredInit:
        worn = GetModuleHandleW(L"TTWVR.dll") != nullptr;
        compileCalls(), lands.read();
        ready = ground.read(folder + "Ground.bin") && room.read(folder + "room.txt");
        war = std::make_unique<War>(ground), play = std::make_unique<Play>(ground);
        log("%s %s", ready ? "Ready." : "Ground.bin or room.txt cannot be read.", worn ? "In a headset." : "Flat.");
        break;
    case PreLoadGame: case ExitMenu: case ExitGame: case ExitGameConsole: lands.leave(), stand.leave(), film.forget(), projector.close(), playing = opening = false; break;
    case MainLoop: if (ready) frame(); break;
    default: break;
    }
}
}

extern "C" bool __cdecl NVSEPlugin_Query(const NVSE* nvse, PluginInfo* info) {
    info->infoVersion = 1, info->name = "OpenNVStage", info->version = 1;
    return !nvse->isEditor && nvse->runtime == 0x040020D0 && nvse->version >= 6;
}
extern "C" bool __cdecl NVSEPlugin_Load(const NVSE* nvse) {
    const std::string game = nvse->runtimeDirectory();
    folder = game + "Data\\NVSE\\Plugins\\OpenNVStage\\";
    script::logfile = _fsopen((game + "OpenNVStage.log").c_str(), "w", _SH_DENYNO);
    script::scripts = static_cast<Scripts*>(nvse->queryInterface(6));
    const auto messages = static_cast<Messaging*>(nvse->queryInterface(2));
    return script::scripts && messages && messages->listen(nvse->getPluginHandle(), "NVSE", heard);
}
