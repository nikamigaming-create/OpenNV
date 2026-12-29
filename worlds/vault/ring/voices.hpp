// Everything one hears, and who may speak: only one voice at a time, and whoever has less to say waits or keeps quiet. Knows nothing of the game.
#pragma once
#include "sounds_made.hpp"
#include <algorithm>
#include <functional>
#include <map>
#include <string>
#include <vector>

namespace ring {
// How much a line matters, how long it can wait for its turn, how many seconds later the same one may come again, and how long everybody has to have
// been silent before it. The silences are what makes an announcer.
struct Matters { int weight; float waits, again, silence; };
inline constexpr Matters Must{4, 3.5f, 0, 0}, Says{3, .1f, 16, .5f}, Answers{2, .6f, 14, 0}, Reacts{2, .5f, 18, 2.5f}, Chats{1, .35f, 12, 3.5f};

class Voices {
    static constexpr float Breath = .15f;                      // between two lines
    struct Call { int line; Matters matters; };
    std::vector<Call> calls;
    std::map<std::string, int> turns;                          // which of several ways to say it comes next
    std::map<std::string, float> said;                         // when each was said last
    int speaks = -1;
    float left = -1, now = 0, silent = -10;                    // the last one: when the last word was over

    static int find(const std::string& name) {
        for (int k = 0; k < int(std::size(Sounds)); ++k) if (name == Sounds[k].name) return k;
        return -1;
    }
    // The line itself, or the next one of name0, name1 and so on.
    int next(const std::string& name) {
        const int only = find(name);
        if (only >= 0) return only;
        int ways = 0;
        while (find(name + std::to_string(ways)) >= 0) ++ways;
        if (!ways) { tells("missing sound: " + name); return -1; }
        return find(name + std::to_string(turns[name]++ % ways));
    }

public:
    std::function<void(int, bool)> speaker = [](int, bool) {};           // begins or stops a sound
    std::function<void(const std::string&)> tells = [](const std::string&) {};

    // A blow, a bang or a cry. These wait for nobody.
    void play(const std::string& name) const {
        const int sound = find(name);
        if (sound < 0) tells("missing sound: " + name);
        else speaker(sound, true);
    }
    // Says how long the line lasts, or 0 when it will not be said.
    float say(const std::string& name, const Matters& matters = Must) {
        const auto last = said.find(name);
        if (last != said.end() && now - last->second < matters.again) return 0;
        if (matters.silence > 0 && now - silent < matters.silence) return 0;
        const int line = next(name);
        if (line < 0) return 0;
        said[name] = now;
        calls.push_back({line, matters});
        return Sounds[line].lasts;
    }
    bool busy() const { return left > 0 || !calls.empty(); }
    void pass(float passed) {
        now += passed;
        left -= passed;
        if (left <= -Breath && !calls.empty()) {
            const auto most = std::max_element(calls.begin(), calls.end(), [](const Call& a, const Call& b) { return a.matters.weight < b.matters.weight; });
            speaks = most->line;
            left = Sounds[speaks].lasts;
            silent = now + left;
            calls.erase(most);
            speaker(speaks, true);
        }
        for (Call& call : calls) call.matters.waits -= passed;
        const auto late = [&](const Call& call) {
            if (call.matters.waits > 0) return false;
            if (call.matters.weight == Must.weight) tells(std::string("not said in time: ") + Sounds[call.line].name);
            return true;
        };
        calls.erase(std::remove_if(calls.begin(), calls.end(), late), calls.end());
    }
    // In the middle of a word, when somebody breaks it off.
    void hush() {
        if (left > 0) speaker(speaks, false);
        calls.clear();
        left = -Breath;
    }
};
}
