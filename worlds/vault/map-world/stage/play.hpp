// A story for the map, told by a text file: at which second who does what, and where the camera is. README.md lists the words.
#pragma once
#include "scenery.hpp"
#include <fstream>
#include <sstream>

namespace stage {

struct View { V at, to; float wide = 60; };    // ``wide``: degrees across at 4:3

class Play {
    struct Cue { double when; std::string words; int line; };
    const Ground& ground;
    std::vector<Cue> cues;
    std::size_t next = 0;
    double now = 0;
    // The camera's way from one view to the next takes real seconds, whatever the war's own time does.
    View from, to;
    float gone = 0, lasts = 0;
    bool filmed = false;
    float slow = 1, slowTo = 1;

    static float compass(float degrees) { return -degrees * .0174533f; }
    V above(float x, float y, float z) const { return {x, y, ground.high(x, y) + z}; }

    bool look(std::istringstream& in, View& view) const {
        float x, y, z, a, b, c;
        if (!(in >> x >> y >> z >> a >> b >> c >> view.wide)) return false;
        view.at = above(x, y, z), view.to = above(a, b, c);
        return true;
    }

    // Says what was wrong with the words, or nothing.
    std::string obey(const std::string& words, War& war) {
        std::istringstream in(words);
        std::string what, name;
        in >> what;
        float x = 0, y = 0, z = 0, w = 0;
        if (what == "army") {
            int side, count;
            std::string kind;
            if (!(in >> name >> side >> x >> y >> z)) return "army <name> <side> <x> <y> <facing> <kind> <count> ...";
            std::vector<std::pair<Kind, int>> who;
            while (in >> kind >> count) {
                int k = 0;
                while (k < int(Kind::Count) && kind != tradeOf(Kind(k)).name) ++k;
                if (k == int(Kind::Count)) return "nobody is called " + kind;
                who.push_back({Kind(k), count});
            }
            war.raise(name, side, x, y, compass(z), who);
            return {};
        }
        if (what == "cut") { if (!look(in, to)) return "cut <x y z> <x y z> <wide>"; from = to, lasts = gone = 0, filmed = true; return {}; }
        if (what == "move") { from = view(); if (!look(in, to) || !(in >> lasts)) return "move <x y z> <x y z> <wide> <seconds>"; gone = 0, filmed = true; return {}; }
        if (what == "slow") { if (!(in >> slowTo) || slowTo <= 0) return "slow <share of the time>"; return {}; }
        if (what == "bomb" || what == "nuke") { if (!(in >> x >> y >> w)) return what + " <x> <y> <size>"; war.drop(x, y, w, what == "nuke"); return {}; }
        if (what == "shell") { if (!(in >> x >> y >> w)) return "shell <x> <y> <size>"; war.shell(x, y, w); return {}; }
        if (what == "burn") { if (!(in >> x >> y >> w >> z)) return "burn <x> <y> <width> <seconds>"; war.burn(x, y, w, z); return {}; }
        if (what == "end") return {};
        if (what == "sun") { in >> name; if (name != "clean" && name != "ruined") return "sun clean or ruined"; scenery.ruined = name == "ruined"; return {}; }
        if (what == "music") {
            static const char* const names[Scenery::MusicCount] = {"room", "before", "war", "silence", "after", "haul"};
            in >> name;
            for (int k = 0; k < Scenery::MusicCount; ++k) if (name == names[k]) { scenery.music = Scenery::Music(k); return {}; }
            return "music room|before|war|silence|after|haul";
        }
        if (what == "score") { if (!(in >> scenery.score) || scenery.score < 1 || scenery.score > 6) return "score 1..6"; return {}; }
        if (what == "engine") { if (!(in >> name) || (name != "on" && name != "off")) return "engine on|off"; scenery.engine = name == "on"; return {}; }
        if (what == "room") { if (!(in >> name) || (name != "dark" && name != "light")) return "room dark|light"; scenery.roomDark = name == "dark"; return {}; }
        if (what == "traffic") { if (!(in >> name) || (name != "stops" && name != "runs")) return "traffic stops|runs"; scenery.still = name == "stops"; return {}; }
        if (what == "out" || what == "lit") { if (!(in >> x >> y >> w)) return what + " <x> <y> <reach>"; scenery.towns.set(x, y, w, what == "out"); return {}; }
        if (what == "thing") {
            Thing t;
            if (!(in >> t.name >> t.model >> t.size >> x >> y >> z >> w)) return "thing <name> <model> <size> <x y z> <facing>";
            t.at = above(x, y, z), t.facing = compass(w), t.grounded = z == 0;
            if (scenery.things.size() >= Thing::Most) return "too many things";
            scenery.things.push_back(t);
            return {};
        }
        if (what == "drive" || what == "fly" || what == "lose") {
            in >> name;
            Thing* const thing = scenery.thing(name);
            if (!thing) return "no thing " + name;
            if (what == "lose") thing->seen = false;
            else if (what == "drive") {
                std::vector<float> all;
                while (in >> x) all.push_back(x);
                if (all.size() < 3 || all.size() % 2 == 0) return "drive <thing> <x> <y> ... <seconds>";
                std::vector<V> stops;
                for (std::size_t k = 0; k + 2 < all.size(); k += 2) stops.push_back(above(all[k], all[k + 1], 0));
                if (stops.size() == 1) scenery.send(*thing, stops[0], all.back(), true);
                else scenery.follow(*thing, stops, all.back());
            }
            else { if (!(in >> x >> y >> z >> w)) return "fly <thing> <x y z> <seconds>"; scenery.send(*thing, above(x, y, z), w, false); }
            return {};
        }
        in >> name;
        Army* const army = war.army(name);
        if (!army) return "no army " + name;
        if (what == "march" || what == "run") { if (!(in >> x >> y >> z)) return what + " <army> <x> <y> <facing>"; war.march(*army, x, y, compass(z), what == "run"); }
        else if (what == "flee") { if (!(in >> x >> y)) return "flee <army> <x> <y>"; war.flee(*army, x, y); }
        else if (what == "attack") war.order(*army, Army::Order::Attack);
        else if (what == "defend") war.order(*army, Army::Order::Defend);
        else if (what == "hold") war.order(*army, Army::Order::Hold);
        else if (what == "cheer") war.order(*army, Army::Order::Cheer);
        else if (what == "gone") war.remove(*army);
        else return "what is " + what + "?";
        return {};
    }

public:
    std::vector<std::string> faults;
    Scenery scenery;
    double ends = 0;

    explicit Play(const Ground& ground) : ground(ground) {}
    bool read(const std::string& path, War& war) {
        *this = Play(ground);
        std::ifstream file(path);
        if (!file) return false;
        std::string text;
        std::uint32_t seed = 1;
        for (int line = 1; std::getline(file, text); ++line) {
            text = text.substr(0, text.find('#'));
            std::istringstream in(text);
            Cue cue{};
            if (!(in >> cue.when)) {
                std::string word;
                in.clear(), in.str(text);
                if (in >> word) { if (word != "seed" || !(in >> seed)) faults.push_back("line " + std::to_string(line) + ": a line begins with its second"); }
                continue;
            }
            std::getline(in >> std::ws, cue.words);
            cue.line = line, ends = std::max(ends, cue.when);
            cues.push_back(cue);
        }
        std::stable_sort(cues.begin(), cues.end(), [](const Cue& a, const Cue& b) { return a.when < b.when; });
        war.clear(seed);
        return true;
    }
    Play& operator=(const Play& other) {
        cues = other.cues, next = other.next, now = other.now, from = other.from, to = other.to, gone = other.gone, lasts = other.lasts, filmed = other.filmed, slow = other.slow, slowTo = other.slowTo, faults = other.faults, ends = other.ends, scenery = other.scenery;
        return *this;
    }
    Play(const Play&) = default;

    // Everybody who will come on in this story, in the order of their numbers, so that they can be dressed before it begins.
    std::vector<std::pair<int, Kind>> cast() const {
        std::vector<std::pair<int, Kind>> all;
        for (const auto& cue : cues) {
            std::istringstream in(cue.words);
            std::string what, name, kind, place;
            int count;
            if (!(in >> what >> name) || what != "army") continue;
            for (int k = 0; k < 4; ++k) in >> place;
            while (in >> kind >> count)
                for (int k = 0; k < int(Kind::Count); ++k)
                    if (kind == tradeOf(Kind(k)).name) for (int n = 0; n < count; ++n) all.push_back({int(all.size()), Kind(k)});
        }
        return all;
    }
    // And the models of the things, for the same reason.
    std::vector<std::string> models() const {
        std::vector<std::string> all;
        for (const auto& cue : cues) {
            std::istringstream in(cue.words);
            std::string what, name, model;
            if (in >> what >> name >> model && what == "thing") all.push_back(model);
        }
        return all;
    }
    bool over() const { return next >= cues.size() && now >= ends; }
    double time() const { return now; }
    bool hasView() const { return filmed; }
    View view() const {
        float t = lasts > 0 ? std::clamp(gone / lasts, 0.f, 1.f) : 1;
        t = t * t * (3 - 2 * t);
        return {figure::blend(from.at, to.at, t), figure::blend(from.to, to.to, t), from.wide + (to.wide - from.wide) * t};
    }

    void tick(float seconds, War& war) {
        slow += std::clamp(slowTo - slow, -2.5f * seconds, 1.5f * seconds);
        const double passed = double(seconds) * double(slow);
        now += passed, gone += seconds;
        for (; next < cues.size() && cues[next].when <= now; ++next) {
            const std::string fault = obey(cues[next].words, war);
            if (!fault.empty()) faults.push_back("line " + std::to_string(cues[next].line) + ": " + fault);
        }
        war.tick(passed), scenery.tick(float(passed), ground);
        for (const V& fallen : war.nukes) scenery.towns.set(fallen.x, fallen.y, 22, true);
        war.nukes.clear();
    }
};
}
