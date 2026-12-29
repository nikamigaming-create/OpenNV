// The way into a fight. The committee is gone, and one of its seats was always vacant: whoever rings the bell decides. One picks who speaks for one,
// who is wrong, and puts caps on the table. Whoever is beaten speaks for one as well from then on; with all four the seat is one's own.
#pragma once
#include "fighters.hpp"
#include "terminal.hpp"
#include <map>

namespace ring {
class Seat {
    static constexpr int Stake = 25, Reward = 200, Everybody = 15;
    enum class Page { None, Start, Speaker, Rival, Ways, Own, Told };
    Script *hang = nullptr, *known = nullptr, *know = nullptr, *caps = nullptr, *pay = nullptr;
    Terminal terminal;
    Models* models = nullptr;
    Page page = Page::None;
    std::vector<int> offered;                             // who stands on the buttons
    int speaker = 0, rival = 1;
    bool hung = false;
    bool deciding = false;                                // the fight that runs was begun here, for caps
    bool together = false;                                // the other one is played by a friend, and nobody pays

    static const std::string& nameOf(int who) { return characters()[std::size_t(who)].person.name; }
    static std::string spoken(const std::string& run) {
        static const std::map<char, const char*> words = {{'f', "forward"}, {'b', "back"}, {'u', "up"}, {'d', "down"}, {'p', "punch"}, {'h', "heavy"}, {'g', "guard"}};
        std::string all;
        for (const char key : run) all += (all.empty() ? "" : ", ") + std::string(words.at(key));
        return all;
    }

    int speakers() const { return int(script::number(known)) | 1; }        // Agnes Marrow speaks for anybody who asks in writing
    bool speaks(int who) const { return (speakers() >> who & 1) != 0; }

    void open(Page next, const std::string& words, const std::vector<std::string>& answers) { page = next, terminal.ask(*models, words, answers); }
    void openPeople(Page next, const std::string& words, bool (*wanted)(const Seat&, int)) {
        std::vector<std::string> answers;
        offered.clear();
        for (int who = 0; who < int(characters().size()); ++who) {
            if (wanted(*this, who)) {
                offered.push_back(who);
                answers.push_back(nameOf(who));
            }
        }
        answers.push_back("Not today");
        open(next, words, answers);
    }
    void openStart() {
        open(Page::Start, "THE VACANT SEAT\nThe committee is out. Somebody has to decide.\nA decision costs " + std::to_string(Stake) + " caps. Being right pays double. Leaving early counts as being wrong.", {"Settle a matter", "Settle it with a friend", "How is this done?", "Not today"});
    }
    void openWays() {
        std::string words = "THREE EASY STEPS\nMove, jump and duck. Punch, heavy, guard.\nWhen the loser sways, conclude the matter within six seconds:\nSecond Childhood: down, up, guard\nThe Apology: back, back, guard";
        for (int who = 0; who < int(characters().size()); ++who) {
            if (speaks(who)) words += "\n" + nameOf(who) + ": " + spoken(characters()[std::size_t(who)].person.brutal);
        }
        open(Page::Ways, words, {"What nobody else can do", "I see"});
    }
    void openOwn() {
        std::string words = "WHAT NOBODY ELSE CAN DO";
        for (int who = 0; who < int(characters().size()); ++who) {
            if (speaks(who)) words += "\n" + nameOf(who) + ", " + characters()[std::size_t(who)].person.own->name + ": " + spoken(characters()[std::size_t(who)].person.own->run);
        }
        open(Page::Own, words, {"I see"});
    }

public:
    struct Matter { int speaker, rival; bool together; };

    void compile(Models& models_) {
        models = &models_;
        hang = script::compile("hang the bell", "ref rBell\nbegin function {}\nlet rBell := BuildRef (GetModIndex \"FCRing.esp\") 2067\nSetEventHandler \"OnActivate\" (begin function {ref rRung, ref rWho}\nif rWho == player\nplayer.AuxVarSetStr \"*FCRingAsk\" \"bell\"\nendif\nend) \"first\"::rBell\nend");
        known = script::scripts->expression("player.AuxVarGetFlt \"_FCRingSpeakers\"");
        know = script::compile("know", "int iAll\nbegin function {iAll}\nplayer.AuxVarSetFlt \"_FCRingSpeakers\" iAll\nend");
        caps = script::compile("caps", "ref rCaps\nbegin function {}\nlet rCaps := BuildRef 0 15\nSetFunctionValue (player.GetItemCount rCaps)\nend");
        pay = script::compile("pay", "int iMany\nref rCaps\nbegin function {iMany}\nlet rCaps := BuildRef 0 15\nif iMany > 0\nplayer.AddItem rCaps iMany\nelse\nlet iMany := 0 - iMany\nplayer.RemoveItem rCaps iMany 1\nendif\nend");
    }
    // The bell is only there once somebody has come into the room.
    void hangTheBell() { if (!hung) script::number(hang), hung = true; }
    void ring() { openStart(); }
    bool asks() const { return page != Page::None; }
    void openEverybody() { script::number(know, Everybody); }             // for the cheat menu
    void forget() { page = Page::None, deciding = false, terminal.close(); }

    // Shows what is asked, and hears the answer. Says true when two people are to fight now.
    bool decided(Matter& matter, const Lens& lens, const Pad& keys, const std::function<void(int)>& sounds) {
        const int answer = terminal.pass(*models, lens, keys, sounds);
        if (answer < 0) return false;
        const bool fights = pick(answer, matter);
        if (!asks()) terminal.close();
        return fights;
    }
    // For a script: the answer that begins with these words.
    bool answer(const std::string& words, Matter& matter) {
        const std::vector<std::string> all = terminal.offers();
        for (std::size_t row = 0; row < all.size(); ++row) {
            if (all[row].rfind(words, 0) != 0) continue;
            const bool fights = pick(int(row), matter);
            if (!asks()) terminal.close();
            return fights;
        }
        script::log("Nobody was offered: %s", words.c_str());
        return false;
    }

private:
    bool pick(int row, Matter& matter) {
        const Page was = page;
        page = Page::None;
        const bool person = row >= 0 && row < int(offered.size());
        if (was == Page::Start && row < 2) {
            together = row == 1;
            if (!together && script::number(caps) < Stake) open(Page::Told, "THE VACANT SEAT\nJustice is blind, but it can count. You need " + std::to_string(Stake) + " caps.", {"Oh"});
            else openPeople(Page::Speaker, together ? "WHO SPEAKS FOR YOU?\n(You have the keyboard. Your friend has the gamepad.)" : "WHO SPEAKS FOR YOU?", [](const Seat& seat, int who) { return seat.speaks(who); });
        } else if (was == Page::Start && row == 2) openWays();
        else if (was == Page::Ways && !row) openOwn();
        else if (was == Page::Ways || was == Page::Own) openStart();
        else if (was == Page::Speaker && person) {
            speaker = offered[std::size_t(row)];
            openPeople(Page::Rival, together ? "AND WHO SPEAKS FOR YOUR FRIEND?" : "AND WHO IS WRONG?", [](const Seat& seat, int who) { return who != seat.speaker; });
        } else if (was == Page::Rival && person) {
            rival = offered[std::size_t(row)];
            matter = {speaker, rival, together};
            if (!together) {
                script::number(pay, -Stake);
                deciding = true;
            }
            return true;
        }
        return false;
    }

public:
    bool bet() const { return deciding; }
    // The fight is over, and somebody was right.
    void settle(int winner) {
        if (winner) { open(Page::Told, "THE MATTER IS SETTLED\nYou were wrong. " + nameOf(rival) + " will be insufferable until Thursday.", {"I accept this"}); return; }
        std::string words = "THE MATTER IS SETTLED\nYou were right. " + std::to_string(2 * Stake) + " caps.";
        int won = 2 * Stake;
        if (!speaks(rival)) {
            const int now = speakers() | 1 << rival;
            script::number(know, now);
            words += "\n" + nameOf(rival) + " has seen your point, and speaks for you as well from now on.";
            if (now == Everybody) {
                won += Reward;
                words += "\nThe vacant seat is yours. It was never vacant, only unpopular. It comes with " + std::to_string(Reward) + " caps and no biscuits.";
            }
        }
        script::number(pay, won);
        open(Page::Told, words, {"Good"});
    }
};
}
