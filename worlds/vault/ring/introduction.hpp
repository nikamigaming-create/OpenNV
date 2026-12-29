// Before the first round: the announcer names the two, and each of them is seen close and shows off. Any button ends it at once.
#pragma once
#include "stage.hpp"
#include <deque>
#include <set>

namespace ring {
class Introduction {
    static constexpr float Silence = .8f, Both = 330, Close = 190, High = 104;       // between two calls, as a ring announcer of 1953 kept it; and how far off and how high the eyes are
    struct Step { std::string line; int who; };                                      // -1: both are seen
    Stage on;
    std::array<const Character*, 2> are;
    std::deque<Step> steps;
    int seen = -1;
    float waits = Silence;
    bool released = false;                                    // the button that began the fight does not end this

    static std::set<std::string>& known() { static std::set<std::string> all; return all; }      // whom he has introduced since the game was started

    void take(const Step& step) {
        if (step.line == "session") {
            on.voices.play("chime");
            on.board.says("We are in session. Please take your places.");
        }
        on.voices.say(step.line);
        seen = step.who;
        if (seen >= 0 && step.line == are[std::size_t(seen)]->key + std::string("_name")) on.people.act(seen, are[std::size_t(seen)]->greets);
    }
    void end() const {
        on.board.says("");
        for (int who = 0; who < 2; ++who) on.people.act(who, Act::Stance);
    }

public:
    Introduction(Stage stage, const Character& a, const Character& b) : on(stage), are{&a, &b} {
        if (known().empty()) steps = {{"session", -1}, {"ladies", -1}, {"grievance", -1}};
        for (int who = 0; who < 2; ++who) {
            const std::string key = are[std::size_t(who)]->key;
            if (known().insert(key).second) steps.push_back({key + "_is", who});
            steps.push_back({key + "_name", who});
        }
    }
    void skip() { on.voices.hush(), steps.clear(), waits = 0; }
    // Says whether it goes on.
    bool pass(const Match& match, const Pad& pad, float passed) {
        const bool pressed = pad.punch || pad.heavy || pad.guard;
        if (pressed && released) skip();
        released = released || !pressed;
        if (!on.voices.busy() && (waits -= passed) <= 0) {
            if (steps.empty()) { end(); return false; }
            take(steps.front());
            steps.pop_front();
            waits = Silence;
        }
        if (seen < 0) on.view.closeOn((match.two[0].at + match.two[1].at) / 2, Both, High, passed);
        else on.view.closeOn(match.two[std::size_t(seen)].at, Close, High, passed);
        return true;
    }
};
}
