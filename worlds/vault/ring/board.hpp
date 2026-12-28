// What stands over the fight: names, health, rounds, blows in one go, and what the vault's polite loudspeaker has to say.
#pragma once
#include "fight.hpp"
#include "../map-world/stage/script.hpp"
#include <map>
#include <string>

namespace ring {
class Board {
    static constexpr float Bar = 460, HitsStay = 1.4f;
    Script *has = nullptr, *add = nullptr, *show = nullptr, *health = nullptr, *speaker = nullptr, *sound = nullptr;
    std::map<std::string, Script*> lines;               // the script that writes each line of text
    struct Side { float shown = 100; float hitsLeft = 0; std::string hits; };
    std::array<Side, 2> sides;
    float callLeft = 0;
    int second = -1;

    void text(const char* where, const std::string& what) { script::number(lines[where], what.c_str()); }

public:
    void call(const std::string& what, float time) { text("Call", what), callLeft = time; }
    void says(const std::string& what) { text("Says", what), script::number(speaker, int(!what.empty())); }
    void play(int number) { script::number(sound, number); }
    void compile() {
        has = script::scripts->expression("IsComponentLoaded \"HUDMainMenu/FCRing\"");
        add = script::scripts->expression("InjectUIXML \"HUDMainMenu\" \"Data\\Menus\\prefabs\\FCRing\\hud.xml\"");
        show = script::compile("board", "int iOn\nbegin function {iOn}\nSetUIFloat \"HUDMainMenu/FCRing/visible\" iOn\nend");
        health = script::compile("health", "float fLeft\nfloat fRight\nfloat fFrom\nint iA0\nint iA1\nint iB0\nint iB1\nbegin function {fLeft, fRight, fFrom, iA0, iA1, iB0, iB1}\n"
                                           "SetUIFloat \"HUDMainMenu/FCRing/AHealth/width\" fLeft\nSetUIFloat \"HUDMainMenu/FCRing/AHealth/x\" fFrom\nSetUIFloat \"HUDMainMenu/FCRing/BHealth/width\" fRight\n"
                                           "SetUIFloat \"HUDMainMenu/FCRing/AWon0/visible\" iA0\nSetUIFloat \"HUDMainMenu/FCRing/AWon1/visible\" iA1\nSetUIFloat \"HUDMainMenu/FCRing/BWon0/visible\" iB0\nSetUIFloat \"HUDMainMenu/FCRing/BWon1/visible\" iB1\nend");
        for (const char* const line : {"AName", "BName", "AHits", "BHits", "Time", "Call", "Says"})
            lines[line] = script::compile(line, (std::string("string_var sWhat\nbegin function {sWhat}\nSetUIStringEx \"HUDMainMenu/FCRing/") + line + "/string\" \"%z\" sWhat\nend").c_str());
        speaker = script::compile("speaker", "int iOn\nbegin function {iOn}\nSetUIFloat \"HUDMainMenu/FCRing/Speaker/visible\" iOn\nend");
        sound = script::compile("sound", "int iNumber\nref rSound\nbegin function {iNumber}\nlet rSound := BuildRef 0 iNumber\nplayer.PlaySound rSound\nend");
    }
    void begin(const Match& match) {
        sides = {}, callLeft = 0, second = -1;
        if (!script::number(has)) script::number(add);
        text("AName", match.two[0].who.name), text("BName", match.two[1].who.name), text("AHits", ""), text("BHits", ""), text("Call", ""), says("");
        script::number(show, 1);
    }
    void end() { says(""), script::number(show, 0); }

    void hear(const Match& match, const Event& e) {
        constexpr int Hail = 0x063996, Buzzer = 0x05A23A, Swing = 0x165BE4, Light = 0x07E617, Heavy = 0x151DDA, Blocked = 0x0250AA, Drops = 0x0250AB;
        const std::string& name = match.two[std::size_t(e.who)].who.name;
        switch (e.kind) {
        case Event::Round: play(Hail), says(e.count == 1 ? "Conflict Resolution is in session. Please take your places." : "The committee has time for another round. Please take your places."), call("", 0); break;
        case Event::Fight: play(Buzzer), says(""), call("RESOLVE IT", .9f); break;
        case Event::Swing: play(Swing); break;
        case Event::Hit: play(e.move->big ? Heavy : Light); break;
        case Event::Guarded: play(Blocked); break;
        case Event::Big: break;
        case Event::Fall: play(Drops); break;
        case Event::RoundWon: if (match.phase == Match::Phase::Won) says("The committee notes a point for " + name + "."), call("NOTED", 1.6f); break;
        case Event::Even: says("The committee was looking at something else. Once more, please."), call("NOT NOTED", 1.6f); break;
        case Event::Conclude: play(Hail), says("Kindly conclude the matter, " + name + "."), call("CONCLUDE IT", 2.2f); break;
        case Event::Ending: says(""), call("", 0); break;
        case Event::Over: break;
        }
        if (e.kind != Event::Hit) return;
        Side& side = sides[std::size_t(e.who)];
        if (e.count > 1) side.hits = std::to_string(e.count) + " IN A ROW", side.hitsLeft = HitsStay, text(e.who ? "BHits" : "AHits", side.hits);
    }
    void pass(const Match& match, float passed) {
        for (std::size_t k = 0; k < 2; ++k) {
            Side& side = sides[k];
            side.shown += (match.two[k].health - side.shown) * std::min(1.f, passed * 12);
            if (side.hitsLeft > 0 && (side.hitsLeft -= passed) <= 0) text(k ? "BHits" : "AHits", "");
        }
        if (callLeft > 0 && (callLeft -= passed) <= 0) text("Call", "");
        // Both bars shrink towards the middle, where the clock is.
        const float left = sides[0].shown / 100 * Bar, right = sides[1].shown / 100 * Bar, from = middle() - 60 - left;
        const auto won = [&](std::size_t who, int round) { return int(match.two[who].wins >= round); };
        script::number(health, script::bits(left), script::bits(right), script::bits(from), won(0, 1), won(0, 2), won(1, 1), won(1, 2));
        const int now = int(std::ceil(std::max(0.f, match.left)));
        if (now != second) second = now, text("Time", std::to_string(now));
    }

private:
    static float middle() {
        static Script* const width = script::scripts->expression("GetUIFloat \"HUDMainMenu/FCRing/width\"");
        return float(script::number(width)) / 2;
    }
};
}
