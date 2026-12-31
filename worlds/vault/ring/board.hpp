// The arbitration board over the fight and the loudspeaker under it: names, composure, points, blows in one go, the clock, and what the vault's polite
// voice says, to be read.
#pragma once
#include "machines.hpp"
#include "words.hpp"

namespace ring {
class Board {
    static constexpr float HitsStay = 1.4f, BoardIn = 14.2f, SpeakerIn = 5.7f, Away = 17, Moves = 9;
    static constexpr float Names = -5.7f, NameHigh = 3, ClockHigh = 7.2f, Clock = -1.9f, SpeakHigh = 3.35f, Pace = 85, Reads = .026f;
    static constexpr std::size_t Speaks = 44;
    Models* models = nullptr;
    Words* words = nullptr;
    Machine board, speaker;
    std::array<Line, 2> names;
    Line clock, speech;
    struct Side { float shown = 100, hitsLeft = 0; std::string hits; };
    std::array<Side, 2> sides;
    std::vector<std::string> sentences;                 // what is still to be said, line by line
    float spoken = 0, typing = 0, boardUp = 1, speakerDown = 1, burns = 0;
    int counted = -1;                                   // something else than the time, on the clock
    bool ending = false;

    void next() { speech.end(), speech.say(sentences.front(), {-54, -1.2f, -SpeakHigh / 2}, SpeakHigh), spoken = typing = 0; }

public:
    // A sign with these words comes down for a moment.
    void call(const std::string& what, float time) const { if (words && !what.empty()) words->show(*models, what, time); }
    void count(int number) { counted = number; }
    void says(const std::string& what) {
        sentences.clear();
        if (what.empty()) return;
        sentences = broken(what, Speaks);
        next();
    }
    void begin(Models& models_, Words& words_) {
        models = &models_;
        words = &words_;
        sides = {};
        counted = -1;
        ending = false;
        boardUp = speakerDown = 1;
        board.hang(*models, "Board", BoardParts);
        speaker.hang(*models, "Speaker", SpeakerParts);
    }
    void end() {
        for (Line* const line : {&names[0], &names[1], &clock, &speech}) line->end();
        sentences.clear();
        board.drop();
        speaker.drop();
        words = nullptr;
    }

    void hear(const Match& match, const Event& e) {
        const std::string& name = match.two[std::size_t(e.who)].who.name;
        switch (e.kind) {
        case Event::Round:
            says("");
            break;
        case Event::Fight:
            call("RESOLVE IT", 1.1f);
            break;
        case Event::RoundWon:
            if (match.phase == Match::Phase::Won) {
                says("A point for " + name + ".");
                call("NOTED", 1.6f);
            }
            break;
        case Event::Even:
            says("Nobody was looking. Once more, please.");
            call("NOT NOTED", 1.6f);
            break;
        case Event::Conclude:
            says("Kindly conclude the matter, " + name + ".");
            call("CONCLUDE IT", 2.2f);
            break;
        case Event::Ending:
            says("");
            ending = true;
            break;
        default: break;
        }
        if (e.kind != Event::Hit || e.count < 2) return;
        Side& side = sides[std::size_t(e.who)];
        side.hits = std::to_string(e.count) + " IN A ROW";
        side.hitsLeft = HitsStay;
    }
    void pass(const Match& match, const Lens& lens, float passed) {
        if (!board || !speaker) return;
        burns += passed;
        const auto drift = [&](float& where, bool away) { where += ((away ? 1.f : 0.f) - where) * (1 - std::exp(-passed * Moves)); };
        drift(boardUp, ending && counted < 0);
        drift(speakerDown, sentences.empty());
        for (std::size_t k = 0; k < 2; ++k) {
            Side& side = sides[k];
            const Fighter& f = match.two[k];
            const std::string letter(1, k ? 'B' : 'A');
            side.shown += (f.health - side.shown) * std::min(1.f, passed * 9);
            side.hitsLeft -= passed;
            // The outermost valve that still burns trembles when it is one of the last, or about to go out.
            const float lit = side.shown / 100 * Valves;
            for (int valve = 0; valve < Valves; ++valve) {
                const bool last = lit > float(valve) && lit <= float(valve + 1), weak = last && (lit < 4 || side.shown - f.health > 1);
                board.light(letter + "Tube" + std::to_string(valve), lit > float(valve) + .02f && (!weak || std::sin(burns * 47) > -.3f));
            }
            for (int round = 0; round < 2; ++round) board.light(letter + "Won" + std::to_string(round), f.wins > round);
            names[k].say(side.hitsLeft > 0 ? side.hits : f.who.name, {k ? 64.f : -64.f, -1.2f, Names}, NameHigh, k ? Line::Side::Right : Line::Side::Left);
            names[k].type(*models, board, 2);
        }
        clock.say(std::to_string(counted < 0 ? int(std::ceil(std::max(0.f, match.left))) : counted), {0, -2.4f, Clock}, ClockHigh, Line::Side::Middle);
        clock.type(*models, board, 2);
        speak(passed);
        // Last, so that new letters are in their place at once.
        board.atTheEdge(lens, BoardIn - 2 * Away * boardUp, true);
        speaker.atTheEdge(lens, SpeakerIn - Away * speakerDown, false);
    }

private:
    void speak(float passed) {
        if (sentences.empty()) return;
        typing += passed * Pace;
        const int letters = int(typing);
        typing -= float(letters);
        speech.type(*models, speaker, letters);
        if (speech.whole() && (spoken += passed) > .4f + Reads * float(sentences.front().size()) && sentences.size() > 1) {
            sentences.erase(sentences.begin());
            next();
        }
    }
};
}
