// The backpack of Kupo's headset mod, in the flat game. A key holds it in front of the player: hold the left button and move to turn
// it, the wheel brings it closer. What is carried lies inside, guns hang outside. Without that mod on the PC nothing of this exists.
// A script can do all of it too, through the player's "*FCPackAsk": open, close, turn <degrees> <degrees>, nearer <units>,
// point <0..1> <0..1>, click, drop, page <1 or -1>. "*FCPack" is 1 while it is open.
#include "contents.hpp"
#include "finder.hpp"
#include "layout.hpp"
#include "../map-world/stage/native.hpp"
#include <memory>
#include <sstream>
#include <unordered_map>

namespace {
using namespace pack;
using script::bits;
using script::log;
namespace native = stage::native;

std::string data, model;                    // the game's Data folder; the pack's path under Meshes, empty when there is none
struct Settings { int open = 48; float turning = 1, pointer = 1; } settings;
struct Calls { Script *menu, *inWorld, *keys, *hold, *free, *asked, *say, *label, *has, *add, *width, *height; } calls{};
Contents contents;

Form* player() { return *reinterpret_cast<Form**>(0x11DEA3C); }
double seconds() {
    static const LARGE_INTEGER every = [] { LARGE_INTEGER f; QueryPerformanceFrequency(&f); return f; }();
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    return double(now.QuadPart) / double(every.QuadPart);
}

// ---------------------------------------------------------------- hands

enum Keys { Open = 1, Left = 2, Right = 4, Up = 8, Down = 16, Before = 32, After = 64 };

void compileCalls() {
    using script::compile;
    calls.menu = script::scripts->expression("MenuMode");
    calls.inWorld = compile("in the world", "begin function {}\nif MenuMode 1013 || MenuMode 1007\nreturn\nendif\nif eval player.GetParentCell\nSetFunctionValue 1\nendif\nend");
    char text[700];
    snprintf(text, sizeof text, "int iAll\nbegin function {}\nlet iAll := (IsKeyPressed %d) != 0\nif IsKeyPressed 30\nlet iAll += 2\nendif\nif IsKeyPressed 32\nlet iAll += 4\nendif\nif IsKeyPressed 17\nlet iAll += 8\nendif\nif IsKeyPressed 31\nlet iAll += 16\nendif\nif IsKeyPressed 16\nlet iAll += 32\nendif\nif IsKeyPressed 18\nlet iAll += 64\nendif\nSetFunctionValue iAll\nend", settings.open);
    calls.keys = compile("keys", text);
    calls.hold = compile("hold still", "begin function {}\nplayer.SetWeaponOut 0\nDisablePlayerControls 1 1 1 1 1 1 1\nplayer.AuxVarSetFlt \"*FCPack\" 1\nend");
    calls.free = compile("let go", "begin function {}\nEnablePlayerControls 1 1 1 1 1 1 1\nplayer.AuxVarSetFlt \"*FCPack\" 0\nend");
    calls.asked = compile("asked", "begin function {}\nSetFunctionValue (player.AuxVarGetStr \"*FCPackAsk\")\nplayer.AuxVarErase \"*FCPackAsk\"\nend");
    calls.has = script::scripts->expression("IsComponentLoaded \"HUDMainMenu/FCBackpack\"");
    calls.add = script::scripts->expression("InjectUIXML \"HUDMainMenu\" \"Data\\Menus\\prefabs\\FCBackpack\\hud.xml\"");
    calls.width = script::scripts->expression("GetUIFloat \"HUDMainMenu/FCBackpack/width\"");
    calls.height = script::scripts->expression("GetUIFloat \"HUDMainMenu/FCBackpack/height\"");
    calls.say = compile("pointer", "int iOn\nfloat fX\nfloat fY\nbegin function {iOn, fX, fY}\nSetUIFloat \"HUDMainMenu/FCBackpack/visible\" iOn\nSetUIFloat \"HUDMainMenu/FCBackpack/Pointer/x\" fX\nSetUIFloat \"HUDMainMenu/FCBackpack/Pointer/y\" fY\nend");
    calls.label = compile("label", "string_var sThing\nstring_var sHint\nbegin function {sThing, sHint}\nSetUIStringEx \"HUDMainMenu/FCBackpack/Thing/string\" \"%z\" sThing\nSetUIStringEx \"HUDMainMenu/FCBackpack/Hint/string\" \"%z\" sHint\nend");
    contents.compile();
}

// What the mouse did since the last frame, as the game itself has read it.
struct Mouse {
    int x = 0, y = 0, wheel = 0;
    bool left = false, right = false;
    static Mouse read() {
        char* const input = *reinterpret_cast<char**>(0x11F35CC);
        if (!input) return {};
        const auto number = [&](int at) { return *reinterpret_cast<int*>(input + at); };
        return {number(0x1B24), number(0x1B28), number(0x1B2C), (input[0x1B30] & 0x80) != 0, (input[0x1B31] & 0x80) != 0};
    }
};

// ---------------------------------------------------------------- the pack in the world

class Pack {
    struct Hung { void* node; Shown shown; std::size_t thing; };
    void *root = nullptr, *above = nullptr;
    std::unordered_map<std::string, void*> models;
    std::vector<Hung> hung;
    std::vector<Shown> places;
    std::vector<Thing> things;
    struct Wish { std::size_t thing; Place place; };
    std::vector<Wish> wishes;                                       // still to be hung up, a few in every frame

    static Transform still() {
        Transform t{};
        t.r[0][0] = t.r[1][1] = t.r[2][2] = t.scale = 1;
        return t;
    }
    static void* empty() { return reinterpret_cast<void*(__cdecl*)()>(0xA5F030)(); }
    static void* parentOfPlayer() { void* const body = scene::root(player()); return body ? scene::parent(body) : nullptr; }

    // The lamps of the world do not shine into a model that keeps its own root, so its shapes move into a plain node.
    void* hang(const std::string& path) {
        auto found = models.find(path);
        if (found == models.end()) {
            void* const read = native::model(path.c_str());
            scene::retain(read), found = models.emplace(path, read).first;
            if (!read) log("  missing: %s", path.c_str());
        }
        void* const copy = found->second ? native::copyOf(found->second) : nullptr;
        if (!copy) return nullptr;
        scene::retain(copy);
        native::everything(copy, native::withoutBody);
        void* const plain = empty();
        scene::local(plain) = still();
        scene::moveParent(plain, root);
        native::moveChildren(copy, plain);
        scene::release(copy);
        native::meetTheLamps(plain);
        native::everything(plain, [](void* shape) { native::glow(shape, .22f); });
        return plain;
    }
    static Box measure(void* node, const Transform& from) {
        std::vector<scene::Box> shapes;
        scene::boxes(node, shapes);
        Box all{{1e9f, 1e9f, 1e9f}, {-1e9f, -1e9f, -1e9f}};
        for (const auto& shape : shapes) for (int k = 0; k < 8; ++k) {
            const auto world = scene::world(shape.node);
            const Vec v = world.p + scene::rotate(world, {k & 1 ? shape.hi.x : shape.lo.x, k & 2 ? shape.hi.y : shape.lo.y, k & 4 ? shape.hi.z : shape.lo.z}) * world.scale;
            const Vec at = scene::inverseRotate(from, v - from.p) * (1 / from.scale);
            all.low = {std::min(all.low.x, at.x), std::min(all.low.y, at.y), std::min(all.low.z, at.z)}, all.high = {std::max(all.high.x, at.x), std::max(all.high.y, at.y), std::max(all.high.z, at.z)};
        }
        return all;
    }

public:
    int page = 0, pages = 1;

    bool open() const { return root != nullptr; }
    bool lost() const { return root && (parentOfPlayer() != above || scene::parent(root) != above); }     // another room
    bool show() {
        above = parentOfPlayer();
        if (!above) return false;
        root = empty();
        if (!root) return false;
        scene::retain(root), scene::retain(above);
        scene::local(root) = still(), scene::moveParent(root, above);
        if (!hang(model)) { hide(); return false; }
        return true;
    }
    void hide() {
        if (!root) return;
        if (scene::parent(root)) scene::moveParent(root, nullptr);
        scene::release(root), scene::release(above), root = above = nullptr;
        for (auto& [path, read] : models) scene::release(read);
        models.clear(), hung.clear(), places.clear(), things.clear(), wishes.clear(), page = 0;
    }
    // Puts everything where it belongs. What is still where it was is not touched.
    void fill(std::vector<Thing> now, bool again = false) {
        if (!again && now == things) return;
        for (const Hung& one : hung) scene::moveParent(one.node, nullptr);
        hung.clear(), places.clear(), wishes.clear(), things = std::move(now);
        std::vector<std::size_t> inside;
        int hooks = 0;
        for (const bool first : {true, false}) for (std::size_t k = 0; k < things.size(); ++k) {       // what is worn comes first
            if (things[k].form->type != Weapon || things[k].worn != first) continue;
            if (hooks < Hooks) wishes.push_back({k, hook(hooks++)});
            else inside.push_back(k);
        }
        for (std::size_t k = 0; k < things.size(); ++k) if (things[k].form->type != Weapon) inside.push_back(k);
        pages = std::max(1, (int(inside.size()) + Cells - 1) / Cells), page = std::clamp(page, 0, pages - 1);
        for (int k = 0; k < Cells && page * Cells + k < int(inside.size()); ++k) wishes.push_back({inside[std::size_t(page * Cells + k)], cell(k)});
    }
    void turnPage(int by) {
        const int wanted = std::clamp(page + by, 0, pages - 1);
        if (wanted == page) return;
        page = wanted;
        fill(std::vector<Thing>(things), true);
    }
    // Reading a model takes a moment, so only a few come in one frame.
    void hangSome() {
        for (int k = 0; k < 2 && !wishes.empty(); ++k) {
            const Wish wish = wishes.front();
            wishes.erase(wishes.begin());
            void* const node = hang(things[wish.thing].model);
            if (!node) continue;
            scene::update(node);
            Shown shown{wish.place, measure(node, scene::world(node)), {}};
            if (shown.box.low.x > shown.box.high.x) { scene::moveParent(node, nullptr); continue; }      // nothing to be seen
            shown.lies = fitted(shown.place, shown.box);
            scene::local(node) = shown.lies;
            hung.push_back({node, shown, wish.thing}), places.push_back(shown);
        }
    }
    bool ready() const { return wishes.empty(); }
    std::size_t shown() const { return hung.size(); }
    const Thing* thing(int number) const { return number >= 0 && number < int(hung.size()) ? &things[hung[std::size_t(number)].thing] : nullptr; }
    int under(const Transform& world, const Eye& eye, float x, float y) const { return pack::under(places, world, eye, x, y); }
    void hold(const Transform& world, int pointed) {
        for (std::size_t k = 0; k < hung.size(); ++k) {
            Transform lies = hung[k].shown.lies;
            if (int(k) == pointed) {                                 // it comes forward a little
                constexpr float Bigger = 1.12f;
                const Vec middle = lies.p + scene::rotate(lies, hung[k].shown.box.middle()) * lies.scale;
                lies.p = middle + (lies.p - middle) * Bigger + outward(hung[k].shown.place.side) * 3, lies.scale *= Bigger;
            }
            scene::local(hung[k].node) = lies;
        }
        scene::setWorld(root, world);
    }
} held;

bool eye(Eye& out) {
    const auto graph = *reinterpret_cast<void**>(0x11DEB7C);
    void* const camera = graph ? scene::field<void*>(graph, 0xAC) : nullptr;
    if (!camera) return false;
    const auto world = scene::world(camera);
    const auto column = [&](int k) { return Vec{world.r[0][k], world.r[1][k], world.r[2][k]}; };
    out = {world.p, column(2), column(0), column(1), scene::field<float>(camera, 0xDC + 4), 0};      // it looks along its own x
    // Its own height is not the one that is drawn; the screen's shape gives the right one.
    const float width = float(script::number(calls.width)), height = float(script::number(calls.height));
    out.high = width > 1 ? out.wide * height / width : 0;
    return out.wide > .01f && out.high > .01f;
}

// ---------------------------------------------------------------- from frame to frame

struct Session {
    Pose pose;
    float x = .5f, y = .5f, moved = 0;                               // the pointer; how far the mouse went while the button was down
    bool left = false, right = false, key = false, before = false, after = false;
    int pointed = -1;
    double look = 0;
    std::string label;
} now;

void close(bool gone = false) {
    if (!held.open()) return;
    held.hide();
    script::number(calls.say, 0, bits(0), bits(0));
    if (!gone) script::number(calls.free);
}
void open() {
    if (held.open() || model.empty()) return;
    now = {};
    now.key = true;
    if (!held.show()) { log("It cannot be shown here."); return; }
    if (!script::number(calls.has)) script::number(calls.add);
    script::number(calls.hold);
    held.fill(contents.all());
}
void click() { if (const Thing* const t = held.thing(now.pointed)) contents.click(*t), now.look = 0; }
void drop() { if (const Thing* const t = held.thing(now.pointed)) contents.leave(*t), now.look = 0; }

void obey(const std::string& wish) {
    std::istringstream words(wish);
    std::string what;
    float a = 0, b = 0;
    words >> what >> a >> b;
    if (what == "open") open();
    else if (what == "close") close();
    else if (what == "turn") now.pose.turned(a / 57.29578f, b / 57.29578f);
    else if (what == "nearer") now.pose.nearer(a);
    else if (what == "point") now.x = a, now.y = b;
    else if (what == "click") click();
    else if (what == "drop") drop();
    else if (what == "page") held.turnPage(int(a));
}

void hands(float passed) {
    constexpr float Click = 6, PerCount = .0058f, KeyTurn = 2.2f;     // counts of the mouse; radians for each; radians in a second
    const Mouse mouse = Mouse::read();
    const int keys = int(script::number(calls.keys));
    if (mouse.left) {
        now.moved += std::abs(float(mouse.x)) + std::abs(float(mouse.y));
        if (now.moved > Click) now.pose.turned(float(mouse.x) * PerCount * settings.turning, float(mouse.y) * PerCount * settings.turning);
    } else {
        if (now.left && now.moved <= Click) click();
        now.moved = 0;
        now.x = std::clamp(now.x + float(mouse.x) * .0009f * settings.pointer, 0.f, 1.f), now.y = std::clamp(now.y + float(mouse.y) * .0016f * settings.pointer, 0.f, 1.f);
    }
    if (mouse.right && !now.right) drop();
    now.left = mouse.left, now.right = mouse.right;
    now.pose.nearer(float(mouse.wheel) * .03f);
    now.pose.turned(float((keys & Right) / Right - (keys & Left) / Left) * KeyTurn * passed, float((keys & Up) / Up - (keys & Down) / Down) * KeyTurn * passed);
    if ((keys & Before) && !now.before) held.turnPage(-1);
    if ((keys & After) && !now.after) held.turnPage(1);
    now.before = keys & Before, now.after = keys & After;
}

void say() {
    const Thing* const t = held.thing(now.pointed);
    std::string thing, hint;
    if (t) {
        thing = t->count > 1 ? t->name + " (" + std::to_string(t->count) + ")" : t->name;
        hint = Contents::offer(*t);
        hint += (hint.empty() ? "" : "     ") + std::string("Right click: drop");
    } else hint = "Hold the button and move to turn it     Wheel: closer";
    if (held.pages > 1) hint += "     Q, E: page " + std::to_string(held.page + 1) + " of " + std::to_string(held.pages);
    script::number(calls.say, 1, bits(now.x * float(script::number(calls.width))), bits(now.y * float(script::number(calls.height))));
    if (thing + hint == now.label) return;
    now.label = thing + hint;
    script::number(calls.label, thing.c_str(), hint.c_str());
}

void frame() {
    static double last = seconds();
    static bool down = false;
    const double time = seconds();
    const float passed = std::min(float(time - last), .1f);
    last = time;
    if (!script::number(calls.inWorld)) { close(true); return; }
    if (script::number(calls.menu)) { close(); return; }
    if (held.lost()) { close(); return; }
    const std::string wish = script::text(calls.asked);
    if (!wish.empty()) obey(wish);
    const bool pressed = int(script::number(calls.keys)) & Open;
    if (pressed && !down) held.open() ? close() : open();
    down = pressed;
    Eye from;
    if (!held.open() || !eye(from)) return;
    hands(passed);
    held.hangSome();
    if (time - now.look > .4 && held.ready()) now.look = time, held.fill(contents.all());
    const Transform world = now.pose.world(from);
    now.pointed = now.left && now.moved > 6 ? -1 : held.under(world, from, now.x, now.y);
    held.hold(world, now.pointed);
    say();
}

void readSettings() {
    const std::string file = data + "NVSE\\Plugins\\FCBackpack.ini";
    settings.open = int(GetPrivateProfileIntA("Keys", "Open", 48, file.c_str()));
    settings.turning = float(GetPrivateProfileIntA("Mouse", "Turning", 100, file.c_str())) / 100;
    settings.pointer = float(GetPrivateProfileIntA("Mouse", "Pointer", 100, file.c_str())) / 100;
}

HMODULE self = nullptr;
void __cdecl heard(Message* message) {
    switch (message->type) {
    case DeferredInit:
        if (GetModuleHandleW(L"TTWVR.dll")) { log("In a headset: the pack there is Kupo's own."); break; }
        readSettings();
        model = finder::pack(self, data);
        log(model.empty() ? "Kupo's headset mod is not on this PC, so there is no backpack." : "The backpack is %s.", model.c_str());
        if (!model.empty()) compileCalls();
        break;
    case PreLoadGame: case ExitMenu: case ExitGame: case ExitGameConsole: if (!model.empty()) close(true); break;
    case MainLoop: if (!model.empty()) frame(); break;
    default: break;
    }
}
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD, void*) { return self = instance, TRUE; }
extern "C" bool __cdecl NVSEPlugin_Query(const NVSE* nvse, PluginInfo* info) {
    info->infoVersion = 1, info->name = "FCBackpack", info->version = 1;
    return !nvse->isEditor && nvse->runtime == 0x040020D0 && nvse->version >= 6;
}
extern "C" bool __cdecl NVSEPlugin_Load(const NVSE* nvse) {
    const std::string game = nvse->runtimeDirectory();
    data = game + "Data\\";
    script::logfile = _fsopen((game + "FCBackpack.log").c_str(), "w", _SH_DENYNO);
    script::scripts = static_cast<Scripts*>(nvse->queryInterface(6));
    const auto messages = static_cast<Messaging*>(nvse->queryInterface(2));
    return script::scripts && messages && messages->listen(nvse->getPluginHandle(), "NVSE", heard);
}
