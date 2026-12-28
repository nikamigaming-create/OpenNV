// The small stage on the map in the vault. A script writes the name of a story into the player's *FCPlay; the story is then
// played with New Vegas's own people, very small, and *FCPlaying is 1 until it is over. Nothing of it is ever saved.
#include "doll.hpp"
#include "play.hpp"
#include <array>
#include <memory>

namespace {
using namespace stage;
using script::log;

constexpr int Places = 64, Bombs = 8;
constexpr unsigned StageNumber = 0x932;         // the stage's own number in OpenNV.esp
const char* const PictureNames[Picture::KindCount] = {"Fire", "Smoke", "Dust", "Flash", "Tracer"};

std::string folder;
Ground ground;
std::unique_ptr<War> war;
std::unique_ptr<Play> play;
bool ready = false, worn = false, playing = false;

struct Calls { Script *menu, *inWorld, *asked, *over, *stage, *sit, *look, *stand; } calls{};

void compileCalls() {
    using script::compile;
    calls.menu = script::scripts->expression("MenuMode");
    calls.inWorld = compile("in the world", "begin function {}\nif MenuMode 1013 || MenuMode 1007\nreturn\nendif\nif eval player.GetParentCell\nSetFunctionValue 1\nendif\nend");
    calls.asked = compile("asked", "begin function {}\nSetFunctionValue (player.AuxVarGetStr \"*FCPlay\")\nplayer.AuxVarErase \"*FCPlay\"\nend");
    calls.over = compile("over", "int on\nbegin function {on}\nplayer.AuxVarSetFlt \"*FCPlaying\" on\nend");
    calls.stage = compile("stage", "int number\nbegin function {number}\nif IsModLoaded \"OpenNV.esp\"\nSetFunctionValue (BuildRef (GetModIndex \"OpenNV.esp\") number)\nendif\nend");
    calls.sit = compile("sit", "begin function {}\nplayer.SetWeaponOut 0\nif IsPC1stPerson == 0\nToggleFirstPerson 1\nendif\nDisablePlayerControls 1 1 1 1 1 1 1\nend");
    calls.look = compile("look", "float x\nfloat y\nfloat z\nfloat down\nfloat turn\nfloat wide\nbegin function {x, y, z, down, turn, wide}\nplayer.SetPosEx x y z\nplayer.SetAngle X down\nplayer.SetAngle Z turn\nSetCameraFOV wide\nend");
    calls.stand = compile("stand", "float x\nfloat y\nfloat z\nfloat down\nfloat turn\nfloat wide\nbegin function {x, y, z, down, turn, wide}\nplayer.SetPosEx x y z\nplayer.SetAngle X down\nplayer.SetAngle Z turn\nSetCameraFOV wide\nEnablePlayerControls 1 1 1 1 1 1 1\nend");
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
        scene::release(root);
        root = nullptr;
    }
    void empty() {
        if (!root) return;
        for (void* const p : places) native::hide(p, true);
        for (void* const s : shades) native::hide(s, true);
        for (void* const b : bombs) native::hide(b, true);
        for (auto& all : pictures) for (void* const p : all) native::hide(p, true);
    }

    // One piece of clothing or one person a frame, so that nothing stutters. Says whether everybody is dressed.
    bool dress(const std::vector<std::pair<int, Kind>>& cast) {
        for (const auto& [number, kind] : cast) {
            const Clothes& clothes = clothesOf(kind);
            for (const char* const path : {clothes.suit, clothes.head, clothes.hat, clothes.gun, Doll::LeftHand, Doll::RightHand})
                if (!wardrobe.has(path)) { wardrobe.model(path); return false; }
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

void finish() {
    if (!playing) return;
    playing = false;
    film.end();
    script::number(calls.over, 0);
    log("The story is over after %.1f seconds. Side 1 has %d left, side 2 has %d.", play->time(), war->living(1), war->living(2));
    for (const auto& fault : play->faults) log("  %s", fault.c_str());
    stand.empty();
}
std::vector<std::pair<int, Kind>> cast;
bool dressed = false;
double worst = 0;

void begin(const std::string& name) {
    finish();
    if (name.find_first_of("\\/:") != name.npos || !play->read(folder + "plays\\" + name + ".txt", *war)) { log("No story called %s.", name.c_str()); return; }
    cast = play->cast(), dressed = false, playing = true, worst = 0;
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
        if (!stand.dress(cast)) return;
        dressed = true;
        for (const auto& path : stand.wardrobe.missing) log("  missing: %s", path.c_str());
        log("Everybody is dressed.");
        return;
    }
    worst = std::max(worst, double(whole));
    play->tick(passed, *war);
    war->sounds.clear();
    if (play->hasView()) film.show(play->view(), war->clouds.quake, passed);
    stand.show(*war, eye());
    if (play->over()) log("Longest frame %.1f ms, our own share of the last one %.2f ms.", worst * 1000, (seconds() - now) * 1000), finish();
}

void __cdecl heard(Message* message) {
    switch (message->type) {
    case DeferredInit:
        worn = GetModuleHandleW(L"TTWVR.dll") != nullptr;
        compileCalls();
        ready = ground.read(folder + "Ground.bin");
        war = std::make_unique<War>(ground), play = std::make_unique<Play>(ground);
        log("%s %s", ready ? "Ready." : "Ground.bin cannot be read.", worn ? "In a headset." : "Flat.");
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
