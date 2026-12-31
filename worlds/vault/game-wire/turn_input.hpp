#pragma once
// Only in the disposable turning-test wire, inside privateKeys. The ordinary
// wire and the single-Use-key build cannot receive driving commands.
namespace turns {
course::Mouse mouse;
course::Input input;
unsigned keyPolls = 0, mousePolls = 0, unknownPolls = 0;
unsigned bindings[course::neutral + 1]{};
bool armed = false, failed = false, done = false;
double clock = 0;
bool loop = false;
corner::Guide guide;
bool transit = false;
doorway::Guide door;
Script* focus = nullptr;
unsigned useBinding = 0;
Script* cell = nullptr;
Script* world = nullptr;
Script* controls[course::neutral]{};
struct Reading {
    double t, angle, x, y, z, flags, material, air, pitch;
    unsigned leg, keys, moves;
    int received;
    unsigned parent, space;
    double arc;
};
std::vector<Reading> rows;

constexpr const char* expressions[] = {
    "player.GetAngle Z", "player.GetPos X", "player.GetPos Y", "player.GetPos Z",
    "player.GetActorMovementFlags", "player.GetGroundMaterial", "player.IsInAir", "player.GetAngle X",
    "MenuMode", "player.GetDead", "IsPC1stPerson"
};
Script* queries[std::size(expressions)]{};

bool enabled() {
    wchar_t value[2]{};
    return GetEnvironmentVariableW(L"FC_TURN_TEST", value, 2) == 1 && value[0] == L'1'
        && mode() == probe::Mode::Activate;
}

Script* expression(const char* source) {
    const auto body = std::string("begin function {}\nSetFunctionValue (") + source + ")\nend";
    return flat::compile("private movement", body.c_str());
}

Script* arm(const corner::Site* site = nullptr, const doorway::Link* link = nullptr) {
    if ((armed && !done && !failed) || !installed || !notified || !enabled() || !mayNotify() || !worker()) return nullptr;
    wchar_t value[2]{};
    const bool corners = GetEnvironmentVariableW(L"FC_CORNER_TEST", value, 2) == 1 && value[0] == L'1';
    const bool doors = GetEnvironmentVariableW(L"FC_DOOR_TEST", value, 2) == 1 && value[0] == L'1';
    if (corners != bool(site) || doors != bool(link) || (doors && corners) || (armed && !corners && !doors))
        return nullptr;
    // Reassert the game's own active flag after the save reload.
    SendMessageA(window, WM_ACTIVATEAPP, TRUE, 0);
    if (!mayNotify()) return nullptr;
    SendMessageA(window, WM_ACTIVATE, WA_ACTIVE, 0);
    if (!mayNotify()) return nullptr;
    for (unsigned i = 0; i < course::neutral; ++i) {
        auto*& query = controls[i];
        if (!query) query = expression(("GetControl " + std::to_string(i)).c_str());
        if (!query) return nullptr;
        const auto code = flat::number(query);
        if (!(code >= 1. && code < 255.) || code != std::floor(code)) return nullptr;
        for (unsigned n = 0; n < i; ++n) if (bindings[n] == code) return nullptr;
        bindings[i] = static_cast<unsigned>(code);
    }
    for (unsigned i = 0; i < std::size(expressions); ++i)
        if (!queries[i] && !(queries[i] = expression(expressions[i]))) return nullptr;
    if (site || link) {
        if (!cell) cell = expression("player.GetParentCell");
        if (!world) world = expression("player.GetParentWorldspace");
        if (!cell || !world) return nullptr;
    }
    if (link) {
        if (!focus) focus = expression("GetCrosshairRef");
        if (!focus || !use) return nullptr;
        const auto code = flat::number(use);
        if (!(code >= 1. && code < 255.) || code != std::floor(code)) return nullptr;
        useBinding = static_cast<unsigned>(code);
        door = {};
        door.link = *link;
    }
    if (site) {
        guide = {};
        guide.site = *site;
    }
    loop = corners;
    transit = doors;
    rows.clear();
    failed = done = false;
    mouse = {};
    input = {};
    clock = 0;
    rows.reserve(4096);
    armed = true;
    return queries[0];
}

void cancel() {
    input.clear();
    if (armed && !done) failed = true;
}

void read(DWORD size, void* buffer) {
    std::memset(buffer, 0, size);
    if (size == 256) ++keyPolls;
    else if (size == sizeof(DIMOUSESTATE) || size == sizeof(DIMOUSESTATE2)) ++mousePolls;
    else ++unknownPolls;
    if (!armed || failed || done || !input.live(GetTickCount64(), ownWindow())) return;
    if (size == 256) {
        const auto code = input.keyboard();
        if (code) static_cast<unsigned char*>(buffer)[code] = 0x80;
    } else if (size == sizeof(DIMOUSESTATE) || size == sizeof(DIMOUSESTATE2)) {
        static_cast<DIMOUSESTATE*>(buffer)->lX = input.mouse();
    }
}

unsigned identity(Script* query) {
    Element e{};
    const unsigned id = flat::call(query, e) && e.type == 2 && e.value.form ? e.value.form->id : 0;
    flat::release(e);
    return id;
}

int step(double seconds) {
    if (!armed || failed || done || !(seconds > 0 && seconds < (transit ? 30. : 2.)) || !mayNotify() || rows.size() == rows.capacity()) {
        cancel();
        return 0;
    }
    double v[std::size(queries)]{};
    for (unsigned i = 0; i < std::size(queries); ++i) {
        Element e{};
        const bool ok = flat::call(queries[i], e) && e.type == 1 && std::isfinite(e.value.number);
        if (ok) v[i] = e.value.number;
        flat::release(e);
        if (!ok) {
            cancel();
            return 0;
        }
    }
    if (v[9] || (!transit && (v[8] || v[10] != 1.))) {
        cancel();
        return 0;
    }
    clock += seconds;
    if (transit) {
        const auto parent = identity(cell), space = identity(world);
        const auto hit = door.phase == doorway::Aim ? identity(focus) : 0;
        const bool free = !v[8] && v[10] == 1.;
        const auto phase = door.step(clock, input.keys, hit, parent, space, v[1], v[2], v[3], free,
                                     unsigned(v[4]), v[5] >= 0 && !v[6]);
        rows.push_back({clock, v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7],
                        unsigned(phase), input.keys, hit, int(!free), parent, space, 0.});
        if (phase == doorway::Blocked || (phase == doorway::Use && flat::number(use) != useBinding)) {
            cancel();
            return 0;
        }
        if (phase == doorway::Arrived) {
            input.clear();
            done = true;
            return 2;
        }
        const unsigned code = phase == doorway::Use ? useBinding : phase == doorway::Forward ? bindings[0] : 0;
        input.offer(code, 0, GetTickCount64());
        return 1;
    }
    auto target = loop ? guide.sample(clock, v[1], v[2], v[0]) : course::target(clock);
    const unsigned parent = loop ? identity(cell) : 0, space = loop ? identity(world) : 0;
    rows.push_back({clock, v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7],
                    target.leg, input.keys, input.moves, input.delivered, parent, space, guide.travel});
    if (loop && (!guide.ok || !parent || !space)) {
        cancel();
        return 0;
    }
    if (loop ? guide.complete : clock >= course::length) {
        input.clear();
        done = true;
        return 2;
    }
    input.offer(bindings[target.control], mouse.next(target.heading, v[0], input.delivered), GetTickCount64());
    return 1;
}

void report() {
    std::ostringstream data;
    data.precision(17);
    for (const auto& r : rows) {
        data << r.t << ' ' << r.angle << ' ' << r.x << ' ' << r.y << ' ' << r.z << ' '
             << r.flags << ' ' << r.material << ' ' << r.air << ' ' << r.pitch << ' '
             << r.leg << ' ' << r.keys << ' ' << r.moves << ' ' << r.received;
        if (loop || transit) data << ' ' << r.parent << ' ' << r.space << ' ' << r.arc;
        data << '\n';
    }
    put(wire / "movement.txt", data.str());
}
} // namespace turns
