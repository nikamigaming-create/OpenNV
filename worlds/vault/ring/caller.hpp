// The announcer at the line, the committee's loudspeaker and the two themselves: what each of them says to what happens in a fight.
#pragma once
#include "fighters.hpp"
#include "voices.hpp"

namespace ring {
class Caller {
    static constexpr float Weak = 25, Late = 10;
    static constexpr int Row = 3;                              // blows in one go that are worth a word
    std::array<std::string, 2> keys;
    std::array<bool, 2> weak{};
    bool late = false;

public:
    void begin(const Character& a, const Character& b) { keys = {a.key, b.key}, weak = {}, late = false; }

    void hear(Voices& voices, const Match& match, const Event& e) {
        const std::string &who = keys[std::size_t(e.who)], &other = keys[std::size_t(1 - e.who)];
        switch (e.kind) {
        case Event::Round:
            weak = {};
            late = false;
            if (e.count > 1) voices.say("round" + std::to_string(e.count));
            break;
        case Event::Fight:
            voices.play("bell");
            voices.say("resolve");
            break;
        case Event::Swing: {
            const bool heavy = e.move->big || e.move->damage > 10;
            voices.play(heavy ? "swing_heavy" : "swing");
            if (e.move->trick != Trick::None) voices.say(who + "_throws", Says);
            else if (heavy) voices.play(who + "_hits");
            break;
        }
        case Event::Hit: {
            voices.play(e.move->big ? "heavy" : e.move->damage > 10 ? "punch" : "jab");
            voices.play(other + "_hurts");
            if (e.move->trick != Trick::None) voices.say(who + "_special", Answers);
            else if (e.count == Row) voices.say("row", Chats);
            else if (e.move->big) voices.say("big", Chats);
            bool& told = weak[std::size_t(1 - e.who)];
            const float health = match.two[std::size_t(1 - e.who)].health;
            if (!told && health > 0 && health < Weak) told = true, voices.say("nearly", Chats);
            break;
        }
        case Event::Guarded:
            voices.play("guarded");
            break;
        case Event::Fall:
            if (match.two[std::size_t(e.who)].health > 0) voices.say(who + "_down", Reacts);
            break;
        case Event::RoundWon:
            if (match.phase == Match::Phase::Won) voices.say(who + "_point");
            break;
        case Event::Even:
            voices.say("even");
            break;
        case Event::Conclude:
            voices.hush();                                     // whoever just goes down does not finish the sentence
            voices.say("conclude");
            voices.say(who + "_concludes");
            break;
        case Event::Ending:
            voices.hush();
            if (match.finish == Finish::None) voices.say(who + "_name");
            break;
        default: break;
        }
    }
    void pass(Voices& voices, const Match& match) {
        if (late || match.phase != Match::Phase::Fight || match.left > Late) return;
        late = true;
        voices.say("ten", Reacts);
    }
};
}
