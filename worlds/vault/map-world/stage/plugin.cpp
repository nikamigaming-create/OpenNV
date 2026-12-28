// The small stage on the map in the vault. A script writes the name of a story into the player's *FCPlay; the story is then
// played with New Vegas's own people, very small, and *FCPlaying is 1 until it is over. Nothing of it is ever saved.
#include "doll.hpp"
#include "play.hpp"
#include <array>
#include <memory>

namespace {
using namespace stage;
using script::log;

constexpr int Places = 96, Bombs = 8;
constexpr unsigned FirstMusic = 0x950;          // in the order of Scenery::Music
constexpr unsigned FirstSound = 0x940;          // in the order of War::Sound
constexpr unsigned StageNumber = 0x932;         // the stage's own number in OpenNV.esp
const char* const PictureNames[Picture::KindCount] = {"Fire", "Smoke", "Dust", "Flash", "Tracer"};

std::string folder;
Ground ground;
std::unique_ptr<War> war;
std::unique_ptr<Play> play;
bool ready = false, worn = false, playing = false;

struct Calls { Script *lamp, *sound, *music, *menu, *inWorld, *asked, *over, *stage, *sit, *look, *stand; } calls{};

void compileCalls() {
    using script::compile;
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
        for (const unsigned number : lamps) script::number(calls.lamp, int(number), int(!dark));
    }
} room;

void finish() {
    if (!playing) return;
    playing = false;
    film.end(), room.set(false);
    script::number(calls.over, 0);
    log("The story is over after %.1f seconds. Side 1 has %d left, side 2 has %d.", play->time(), war->living(1), war->living(2));
    for (const auto& fault : play->faults) log("  %s", fault.c_str());
    stand.empty();
}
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
    script::number(calls.over, 1);
    log("%s: %u people.", name.c_str(), unsigned(cast.size()));
}

void frame() {
    static double last = seconds();
    const double now = seconds();
    const float whole = float(now - last), passed = std::min(whole, .05f);
    last = now;
    if (!script::number(calls.inWorld)) { stand.leave(), film.forget(), playing = false; return; }
    Form* const ref = script::form(calls.stage, int(StageNumber));
    stand.attach(ref ? scene::root(ref) : nullptr);
    if (!stand.here()) { if (playing) film.forget(), playing = false; return; }
    if (script::number(calls.menu)) return;
    const std::string asked = script::text(calls.asked);
    if (!asked.empty()) begin(asked);
    if (!playing) return;
    if (!dressed) {
        if (!stand.dress(cast, models)) return;
        dressed = true, stand.show(*war, eye()), room.set(true);
        for (const auto& path : stand.wardrobe.missing) log("  missing: %s", path.c_str());
        log("Everybody is dressed.");
        return;
    }
    worst = std::max(worst, double(whole));
    play->tick(passed, *war);
    hear();
    if (play->hasView()) film.show(play->view(), war->clouds.quake, passed);
    stand.show(*war, eye()), stand.show(play->scenery.things), room.show(play->scenery);
    if (play->over()) log("Longest frame %.1f ms, our own share of the last one %.2f ms.", worst * 1000, (seconds() - now) * 1000), finish();
}

void __cdecl heard(Message* message) {
    switch (message->type) {
    case DeferredInit:
        worn = GetModuleHandleW(L"TTWVR.dll") != nullptr;
        compileCalls();
        ready = ground.read(folder + "Ground.bin") && room.read(folder + "room.txt");
        war = std::make_unique<War>(ground), play = std::make_unique<Play>(ground);
        log("%s %s", ready ? "Ready." : "Ground.bin or room.txt cannot be read.", worn ? "In a headset." : "Flat.");
        break;
    case PreLoadGame: case ExitMenu: case ExitGame: case ExitGameConsole: stand.leave(), film.forget(), playing = false; break;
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
