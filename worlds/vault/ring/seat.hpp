// The way into a fight. The committee is gone, and one of its seats was always vacant: whoever rings the bell decides. One picks who speaks for one,
// who is wrong, and puts caps on the table. Whoever is beaten speaks for one as well from then on; with all four the seat is one's own.
#pragma once
#include "board.hpp"
#include "fighters.hpp"
#include <map>

namespace ring {
class Seat {
    static constexpr int Stake = 25, Reward = 200, Everybody = 15;
    enum class Page { None, Start, Speaker, Rival, Ways, Told };
    Script *hang = nullptr, *rang = nullptr, *picked = nullptr, *button = nullptr, *known = nullptr, *know = nullptr, *caps = nullptr, *pay = nullptr;
    std::map<std::string, Script*> boxes;                 // the script that opens each box
    Page page = Page::None;
    std::vector<int> offered;                             // who stands on the buttons
    int speaker = 0, rival = 1;
    bool deciding = false;                                // the fight that runs was begun here

    static const std::string& nameOf(int who) { return characters()[std::size_t(who)].person.name; }
    static std::string spoken(const std::string& run) {
        static const std::map<char, const char*> words = {{'f', "forward"}, {'b', "back"}, {'u', "up"}, {'d', "down"}, {'p', "punch"}, {'h', "heavy"}, {'g', "guard"}};
        std::string all;
        for (const char key : run) all += (all.empty() ? "" : ", ") + std::string(words.at(key));
        return all;
    }

    int speakers() const { return int(script::number(known)) | 1; }        // Agnes Marrow speaks for anybody who asks in writing
    bool speaks(int who) const { return (speakers() >> who & 1) != 0; }

    void open(Page next, const std::string& words) {
        page = next;
        Script*& box = boxes[words];
        if (!box) box = script::compile("box", ("ref rPicked\nbegin function {rPicked}\nMessageBoxExAlt rPicked \"" + words + "\"\nend").c_str());
        script::number(box, picked);
    }
    void openPeople(Page next, std::string words, bool (*wanted)(const Seat&, int)) {
        offered.clear();
        for (int who = 0; who < int(characters().size()); ++who) if (wanted(*this, who)) offered.push_back(who), words += "|" + nameOf(who);
        open(next, words + "|Not today");
    }
    void openStart() {
        open(Page::Start, "THE VACANT SEAT%rThe committee is out. Somebody has to decide.%rA decision costs " + std::to_string(Stake) + " caps. Being right pays double. Leaving early counts as being wrong.|Settle a matter|How is this done?|Not today");
    }
    void openWays() {
        std::string words = "THREE EASY STEPS%rMove, jump and duck. Punch, heavy, guard.%rWhen the loser sways, conclude the matter within six seconds:%r%rSecond Childhood: down, up, guard%rThe Apology: back, back, guard";
        for (int who = 0; who < int(characters().size()); ++who) if (speaks(who)) words += "%r" + nameOf(who) + ": " + spoken(characters()[std::size_t(who)].person.brutal);
        open(Page::Ways, words + "|I see");
    }

public:
    struct Matter { int speaker, rival; };

    void compile() {
        rang = script::compile("rang", "ref rBell\nref rWho\nbegin function {rBell, rWho}\nif rWho == player\nplayer.AuxVarSetStr \"*FCRingAsk\" \"bell\"\nendif\nend");
        picked = script::compile("picked", "int iButton\nbegin function {iButton}\nlet iButton := iButton + 1\nplayer.AuxVarSetFlt \"*FCRingPick\" iButton\nend");
        button = script::compile("button", "float fButton\nbegin function {}\nlet fButton := player.AuxVarGetFlt \"*FCRingPick\"\nplayer.AuxVarErase \"*FCRingPick\"\nSetFunctionValue fButton\nend");
        hang = script::compile("hang the bell", "ref rRang\nref rBell\nbegin function {rRang}\nlet rBell := BuildRef (GetModIndex \"FCRing.esp\") 2067\nSetEventHandler \"OnActivate\" rRang \"first\"::rBell\nend");
        known = script::scripts->expression("player.AuxVarGetFlt \"_FCRingSpeakers\"");
        know = script::compile("know", "int iAll\nbegin function {iAll}\nplayer.AuxVarSetFlt \"_FCRingSpeakers\" iAll\nend");
        caps = script::compile("caps", "ref rCaps\nbegin function {}\nlet rCaps := BuildRef 0 15\nSetFunctionValue (player.GetItemCount rCaps)\nend");
        pay = script::compile("pay", "int iMany\nref rCaps\nbegin function {iMany}\nlet rCaps := BuildRef 0 15\nif iMany > 0\nplayer.AddItem rCaps iMany\nelse\nlet iMany := 0 - iMany\nplayer.RemoveItem rCaps iMany\nendif\nend");
        script::number(hang, rang);
    }
    void ring(Board& board) { board.play(0x063996), openStart(); }
    void openEverybody() { script::number(know, Everybody); }             // for the cheat menu
    void forget() { page = Page::None, deciding = false; }

    // Looks whether a button of a box was pressed. Says true when two people are to fight now.
    bool decided(Matter& matter) {
        const int pressed = page == Page::None ? 0 : int(script::number(button));
        return pressed > 0 && pick(pressed - 1, matter);
    }

private:
    bool pick(int row, Matter& matter) {
        const Page was = page;
        page = Page::None;
        const bool person = row >= 0 && row < int(offered.size());
        if (was == Page::Start && row == 0) {
            if (script::number(caps) < Stake) open(Page::Told, "THE VACANT SEAT%rJustice is blind, but it can count. You need " + std::to_string(Stake) + " caps.|Oh");
            else openPeople(Page::Speaker, "WHO SPEAKS FOR YOU?", [](const Seat& seat, int who) { return seat.speaks(who); });
        } else if (was == Page::Start && row == 1) openWays();
        else if (was == Page::Ways) openStart();
        else if (was == Page::Speaker && person) {
            speaker = offered[std::size_t(row)];
            openPeople(Page::Rival, "AND WHO IS WRONG?", [](const Seat& seat, int who) { return who != seat.speaker; });
        } else if (was == Page::Rival && person) {
            rival = offered[std::size_t(row)], matter = {speaker, rival};
            script::number(pay, -Stake), deciding = true;
            return true;
        }
        return false;
    }

public:
    // The fight is over, and somebody was right.
    void settle(int winner) {
        if (!deciding) return;
        deciding = false;
        if (winner) { open(Page::Told, "THE MATTER IS SETTLED%rYou were wrong. " + nameOf(rival) + " will be insufferable until Thursday.|I accept this"); return; }
        std::string words = "THE MATTER IS SETTLED%rYou were right. " + std::to_string(2 * Stake) + " caps.";
        int won = 2 * Stake;
        if (!speaks(rival)) {
            const int now = speakers() | 1 << rival;
            script::number(know, now), words += "%r" + nameOf(rival) + " has seen your point, and speaks for you as well from now on.";
            if (now == Everybody) won += Reward, words += "%r%rThe vacant seat is yours. It was never vacant, only unpopular. It comes with " + std::to_string(Reward) + " caps and no biscuits.";
        }
        script::number(pay, won), open(Page::Told, words + "|Good");
    }
};
}
