// How a fight ends when the winner knows the right keys. Every ending is a little play along one clock.
#pragma once
#include "board.hpp"
#include "fighters.hpp"
#include "people.hpp"
#include "props.hpp"
#include "view.hpp"

namespace ring {
struct Stage { People& people; Board& board; Models& models; View& view; Words& words; };

class Ending {
    float before = -1;

protected:
    Stage on;
    int winner, loser;                                  // their places in the match
    const Character &won, &lost;
    float clock = 0;
    // True once, in the frame in which the clock passes a moment.
    bool at(float moment) const { return before < moment && clock >= moment; }
    virtual void play(const Match& match, float passed) = 0;
    // One has a file for each of the four, because it wears what they wore.
    int numberOfLoser() const { return int(&lost - characters().data()); }
    void says(const Character& who, const std::string& what) const { on.board.says(who.person.name + ": " + what); }

public:
    Ending(Stage stage, int winner_, const Character& won_, const Character& lost_) : on(stage), winner(winner_), loser(1 - winner_), won(won_), lost(lost_) {}
    virtual ~Ending() = default;
    Ending(const Ending&) = delete;
    Ending& operator=(const Ending&) = delete;
    void pass(const Match& match, float passed) { clock = match.clock, play(match, passed), before = clock; }
};

// Second Childhood. The committee's youth serum comes down on the loser, and a baby sits in what they wore. It cries, and that is all that
// ever happens to it. The serum wears off.
class Childhood : public Ending {
    static constexpr float Comes = .2f, Hangs = 1.1f, Reaches = 1.2f, Pulled = 1.6f, Rains = 1.75f, Small = 2.7f, Dry = 3.7f, Leaves = 4.2f, Wall = 62, Up = 210;
    static constexpr int Drops = 40;
    Prop works, baby;

    void rain() {
        const Vec rose{0, -56, 222};
        for (int k = 0; k < Drops; ++k) {
            const float falls = .42f, own = clock - Rains - float(k) * falls / Drops, left = std::fmod(std::max(own, 0.f), falls) / falls;
            const float angle = float(k) * 2.4f, wide = 2 + 9 * std::sqrt(float(k) / Drops);
            const bool falling = own > 0 && clock < Dry;
            Transform t = still(falling ? 1.7f : .01f);
            t.p = {rose.x + wide * std::cos(angle) * (1 + left * .5f), rose.y + wide * std::sin(angle) * (1 + left * .5f), rose.z - 212 * left * left};
            works.move("Drop" + std::to_string(k), t);
        }
    }
    void cry() {
        const float sob = std::sin(clock * 9), wail = .5f + .5f * std::sin(clock * 2.1f), kicks = std::sin(clock * 11);
        baby.move("Head", turned({1, 0, 0}, -.10f - .10f * wail + .02f * sob));
        for (const char* const part : {"Jaw", "Tears"}) {
            Transform t = turned({1, 0, 0}, -.10f - .10f * wail + .02f * sob);       // both go with the head
            const Vec arm = baby.pivot(part) - baby.pivot("Head");
            t.p = scene::rotate(t, arm) - arm + Vec{0, 0, part[0] == 'J' ? .45f * wail - .35f : 0};
            baby.move(part, t);
        }
        baby.move("ArmLeft", turned({1, 0, 0}, .25f * kicks)), baby.move("ArmRight", turned({1, 0, 0}, -.25f * kicks));
    }
    void play(const Match& match, float passed) override {
        constexpr int Steam = 0x1758D7, Clank = 0x0710A0, Crying = 0x07DB67;
        const float here = match.two[std::size_t(loser)].at;
        const bool fromLeft = match.two[std::size_t(winner)].at < here;
        if (at(0)) on.board.says("Second Childhood. The committee approves.");
        if (at(Comes)) works.hang(on.models, "Serum", SerumParts), on.board.play(Clank);
        if (at(Reaches)) on.people.act(winner, Act::Slap);
        if (at(Rains)) on.board.play(Steam);
        if (at(Small)) baby.hang(on.models, ("Baby" + std::to_string(numberOfLoser())).c_str(), BabyParts), on.people.hide(loser, true), on.board.play(Crying), on.board.call("SECOND CHILDHOOD", 2.4f);
        if (at(Dry)) on.board.says("Congratulations, " + won.person.name + ". It is a member."), on.people.act(winner, Act::Laughs);
        if (at(5.2f)) on.board.play(Crying);
        if (at(6.4f)) on.board.says("The serum wears off by supper. The dignity does not.");
        if (works) {
            const float up = Up * (1 - ease(clock, Comes, Hangs) + ease(clock, Leaves, Leaves + 1));
            works.put({here, Wall, up}), rain();
            works.move(fromLeft ? "LeverLeft" : "LeverRight", turned({1, 0, 0}, 1.5f * ease(clock, Pulled, Pulled + .15f)));
            if (clock > Leaves + 1.1f) works.drop();
        }
        if (baby) baby.put({here, 4, 1}, fromLeft ? -.25f : .25f, .85f + .15f * ease(clock, Small, Small + .2f)), cry();
        if (clock < Small) on.view.closeOn((match.two[0].at + match.two[1].at) / 2, 250, 118, passed);
        else on.view.closeOn(here + (fromLeft ? -12.f : 12.f), 135, 62, passed);
    }

public:
    using Ending::Ending;
    ~Childhood() override { works.drop(), baby.drop(), on.people.hide(loser, false); }
};

// The Apology. The winner has to say sorry for every single blow of the whole fight, one after the other, until the loser would rather lie down.
class Apology : public Ending {
    static constexpr float Begins = 1.8f, Slow = 1.5f, Quick = .09f, Ends = 10;
    std::vector<const Move*> blows;
    std::size_t said = 0;
    float next = Begins;
    bool accepted = false;

    std::string sorry(const Move& move) const {
        std::string line = won.sorry[said % won.sorry.size()];
        return line.replace(line.find('%'), 1, move.name);
    }
    void play(const Match& match, float passed) override {
        constexpr int Hail = 0x063996, Drops = 0x0250AB;
        const std::string total = std::to_string(blows.size());
        if (at(0)) on.board.play(Hail), on.board.says("The Apology. The committee has counted " + total + (blows.size() == 1 ? " blow." : " blows.") + " One apology for each, please."), on.people.act(winner, Act::Heart);
        if (!accepted && clock >= next && said < blows.size()) {
            says(won, sorry(*blows[said])), ++said;
            on.board.call(std::to_string(said) + " OF " + total, 2);
            if (said == 3) on.people.act(loser, Act::Weeps);
            if (said % 4 == 0) on.people.act(winner, Act::Heart);
            // The first ones are said with feeling. Then the winner gets into the swing of it.
            next = clock + std::max(Quick, Slow * std::pow(.80f, float(said)));
        }
        if (!accepted && clock >= Begins + 1 && (said == blows.size() || clock > Ends)) {
            accepted = true, next = clock + 1.6f;
            says(lost, lost.enough), on.board.play(Drops), on.people.act(loser, Act::OutCold);
        }
        if (accepted && clock >= next) next = 1000, on.board.says("Accepted. The committee is moved, and would like to go home."), on.board.call("RECONCILED", 1.5f);
        on.view.closeOn((match.two[0].at + match.two[1].at) / 2, 215, 112, passed);
    }

public:
    Apology(Stage stage, int winner_, const Character& won_, const Character& lost_, std::vector<const Move*> blows_) : Ending(stage, winner_, won_, lost_), blows(std::move(blows_)) {}
};

// Agnes Marrow's: the committee's rubber stamp comes down on the loser, who stays on the floor as a notice.
class Verdict : public Ending {
    static constexpr float Falls = 1.5f, Lands = 1.66f, Lifts = 2.7f, Gone = 3.9f, Up = 420;
    Prop stamp;

    void play(const Match& match, float passed) override {
        constexpr int Hail = 0x063996, Blow = 0x151DDA, Drops = 0x0250AB;
        const float here = match.two[std::size_t(loser)].at;
        if (at(0)) on.board.play(Hail), says(won, "Motion to reject. All in favour?"), on.people.act(winner, Act::Points);
        if (at(.1f) && stamp.hang(on.models, "Stamp", StampParts)) {
            for (int k = 0; k < 4; ++k) stamp.hide("Loser" + std::to_string(k), true);
            stamp.hide("Print", true);
        }
        if (at(Lands)) {
            on.board.play(Blow), on.board.play(Drops), on.words.say(on.models, "BAM", here), on.people.hide(loser, true);
            stamp.hide("Loser" + std::to_string(numberOfLoser()), false), stamp.hide("Print", false);
        }
        if (at(Lifts + .4f)) says(won, "Carried."), on.people.act(winner, Act::Heart);
        if (at(5.4f)) on.board.says("The notice may be inspected on the floor until Friday.");
        const float fallen = std::clamp((clock - Falls) / (Lands - Falls), 0.f, 1.f), high = Up * (1 - fallen * fallen + ease(clock, Lifts, Gone));
        stamp.put({here, 6, 1}), stamp.move("Stamp", turned({0, 0, 1}, 0, {0, 0, high - Up}));
        if (clock < Lifts + .6f) on.view.closeOn((match.two[0].at + match.two[1].at) / 2, 300, 108, passed);
        else on.view.closeOn(here, 118, 150, passed, 48);
    }

public:
    using Ending::Ending;
    ~Verdict() override { stamp.drop(), on.people.hide(loser, false); }
};

// Deacon Ham's: a chop for every parcel, from the feet up, and all of it lands in his crate, wrapped and labelled.
class Butchery : public Ending {
    static constexpr int Parcels = 7, Boots = 6;                             // nobody buys boots, so they stay where they stood
    static constexpr float First = 1.1f, Each = .40f, Flies = .46f, Tall = 132, Front = -26;
    Prop crate;

    void play(const Match& match, float passed) override {
        constexpr int Swing = 0x165BE4, Chop = 0x0789BD, Bell = 0x0710A0;
        const float here = match.two[std::size_t(loser)].at, away = match.two[std::size_t(winner)].at < here ? 1.f : -1.f, there = std::clamp(here + away * 74, -250.f, 250.f);
        if (at(0)) says(won, "Hold still, friend. I'm a professional.");
        if (at(.1f)) crate.hang(on.models, "Parcels", ParcelsParts);
        crate.put({there, Front, 1});
        for (int k = 0; k < Parcels; ++k) {
            const float cut = First + float(k) * Each;
            const std::string parcel = "Parcel" + std::to_string(k);
            if (at(cut - .22f)) on.people.act(winner, k % 2 ? Act::Cross : Act::Jab), on.board.play(Swing);
            if (at(cut)) on.board.play(Chop);
            const Vec lies = crate.pivot(parcel), from = Vec{here - there, 20 - Front, 60} - lies;
            const float way = std::clamp((clock - cut) / Flies, 0.f, 1.f);
            crate.hide(parcel, clock < cut);
            Transform t = turned({.3f, 1, .2f}, (1 - way) * 5 * away);
            t.p = k == Boots ? Vec{here - there - .645f * 70, 12, 0} : from * (1 - way) + Vec{0, 0, 90 * 4 * way * (1 - way)};
            crate.move(parcel, k == Boots ? turned({0, 0, 1}, 0, t.p) : t);
        }
        const float done = std::clamp((clock - First + .1f) / (Each * (Parcels - 1)), 0.f, 1.f), last = First + Each * (Parcels - 1);
        on.people.sink(loser, Tall * std::floor(done * (Parcels - 1)) / (Parcels - 1));
        if (at(last)) on.people.hide(loser, true);
        if (at(last + .5f)) on.board.play(Bell), says(won, "Fresh today! Who had the ribs?"), on.people.act(winner, Act::Cheers);
        if (at(last + 2.6f)) on.board.says("The committee reminds you to wash your hands.");
        if (clock < last) on.view.closeOn((match.two[0].at + there) / 2, 270, 100, passed);
        else on.view.closeOn((here + there) / 2, 140, 96, passed, 24);
    }

public:
    using Ending::Ending;
    ~Butchery() override { crate.drop(), on.people.sink(loser, 0), on.people.hide(loser, false); }
};

// Wick's: the hatch of the boiler on level nine. The boiler has been hungry for years, and afterwards the vault has hot water again.
class HotWater : public Ending {
    static constexpr float Opens = 1.1f, Drops = 1.75f, Shuts = 2.6f, Boils = 3.1f, Coughs = 5.6f, Tall = 135, Cold = 0, Soup = 4.1f;
    static constexpr int Puffs = 5;
    Prop hatch;
    std::array<Prop, Puffs> puffs;

    void lids(float open) {
        hatch.move("LidLeft", turned({0, 1, 0}, -1.9f * open)), hatch.move("LidRight", turned({0, 1, 0}, 1.9f * open));
    }
    // A puff grows, rises and is gone. The first ones leave through the hatch, the others through the spout.
    void steam(int k, Vec from, float begun) {
        const float age = clock - begun, size = age < 0 || age > 1.3f ? .001f : std::min(age * 3.2f, 1.f) * (1 - ease(age, .7f, 1.3f)) + .001f;
        puffs[std::size_t(k)].put(from + Vec{std::sin(float(k) * 2.1f) * 16, 0, 78 * age}, float(k) * 1.3f + age, size * .9f);
    }

    void play(const Match& match, float passed) override {
        constexpr int Lever = 0x05A23A, Steam = 0x1758D7, Slam = 0x151DDA, Lands = 0x0250AB, Bell = 0x0710A0;
        const float here = match.two[std::size_t(loser)].at, spout = here - .86f * 70;
        if (at(0)) says(won, "You know what this place hasn't got? Hot water."), on.people.act(winner, Act::Points);
        if (at(.1f) && hatch.hang(on.models, "Hatch", HatchParts)) {
            hatch.hide("Puff", true), hatch.hide("Boots", true);
            for (Prop& puff : puffs) {
                puff.hang(on.models, "Hatch", HatchParts);
                for (const Part& part : HatchParts) puff.hide(part.name, std::string_view(part.name) != "Puff");
            }
        }
        hatch.put({here, 0, 1}), lids(ease(clock, Opens, Opens + .25f) - ease(clock, Shuts, Shuts + .15f));
        if (at(Opens)) on.board.play(Lever), on.board.play(Steam);
        const float fallen = std::clamp((clock - Drops) / .55f, 0.f, 1.f);
        on.people.sink(loser, Tall * fallen * fallen);
        if (at(Drops + .55f)) on.people.hide(loser, true);
        if (at(Shuts + .15f)) on.board.play(Slam);
        if (at(Boils)) on.board.play(Steam), says(won, "Give it a second.");
        const float warm = Cold + Soup * ease(clock, Boils, Coughs), shivers = clock > Boils && clock < Coughs ? std::sin(clock * 55) * .05f : 0;
        hatch.move("Needle", turned({0, 1, 0}, warm + shivers));
        if (at(Coughs)) on.board.play(Steam), on.board.play(Lands), hatch.hide("Boots", false);
        const float out = std::clamp((clock - Coughs) / .5f, 0.f, 1.f);
        hatch.move("Boots", turned({1, 0, 0}, (1 - out) * 6, {0, 0, 118 * (1 - out * out)}));
        steam(0, {here - 14, -6, 4}, Opens + .1f), steam(1, {here + 16, 8, 4}, Opens + .35f);
        for (int k = 2; k < Puffs; ++k) steam(k, {spout, 28, 118}, Coughs + float(k - 2) * .22f);
        if (at(Coughs + .7f)) on.board.play(Bell), on.board.says("Hot water has been restored. Thank you, whoever that was."), on.people.act(winner, Act::Cheers);
        if (clock < Boils) on.view.closeOn(here, 210, 112, passed, 20);
        else if (clock < Coughs) on.view.closeOn(here + .5f * 70, 150, 100, passed);
        else on.view.closeOn(here - 20, 250, 96, passed, 6);
    }

public:
    using Ending::Ending;
    ~HotWater() override {
        hatch.drop();
        for (Prop& puff : puffs) puff.drop();
        on.people.sink(loser, 0), on.people.hide(loser, false);
    }
};

// Mister Pleasant's: the claim is closed. It needs several attempts, because the claimant is still partly in the way.
class ClaimClosed : public Ending {
    static constexpr float Rises = .5f, Opens = 1.5f, Stuffs = 2.2f, Each = .5f, Shuts = 3.8f, Out = 36, Tall = 135, High = 124;
    static constexpr int Shoves = 3;                                          // it shuts a little further every time
    Prop cabinet;

    float open() const {
        if (clock < Shuts) return ease(clock, Opens, Opens + .3f);
        for (int k = 0; k < Shoves; ++k) {
            const float shove = Shuts + float(k) * Each, still = .34f * float(Shoves - 1 - k) / (Shoves - 1);
            if (clock < shove + Each) return still + (k ? .5f : .66f) * (1 - ease(clock, shove + .30f, shove + .38f)) * (k ? ease(clock, shove, shove + .2f) : 1);
        }
        return 0;
    }

    void play(const Match& match, float passed) override {
        constexpr int Lift = 0x1758D7, Slam = 0x151DDA, Crack = 0x0789BD, Bell = 0x0710A0, Swing = 0x165BE4;
        const float here = match.two[std::size_t(loser)].at;
        const std::string hand = "Hand" + std::to_string(numberOfLoser());
        if (at(0)) says(won, "Let's find you the right drawer."), on.people.act(winner, Act::Points);
        if (at(.1f) && cabinet.hang(on.models, "Cabinet", CabinetParts)) {
            for (int k = 0; k < 4; ++k) cabinet.hide("Hand" + std::to_string(k), true);
            cabinet.hide("Papers", true);
        }
        if (at(Rises)) on.board.play(Lift);
        cabinet.put({here, 0, 1 - High * (1 - ease(clock, Rises, Opens - .1f))});
        const Transform drawer = turned({0, 0, 1}, 0, {0, -Out * open(), 0});
        cabinet.move("Drawer", drawer), cabinet.move(hand, drawer);
        // The claimant hops when the drawer comes out, and is then knocked into it blow by blow.
        const float hop = std::sin(ease(clock, Opens, Opens + .5f) * Pi) * 26;
        float in = 0;
        for (int k = 0; k < Shoves; ++k) {
            const float blow = Stuffs + float(k) * Each;
            if (at(blow - .2f)) on.people.act(winner, Act::Haymaker), on.board.play(Swing);
            if (at(blow)) on.board.play(Crack);
            in += ease(clock, blow, blow + .1f) / Shoves;
        }
        on.people.sink(loser, Tall * in - hop);
        if (at(Shuts - .05f)) on.people.hide(loser, true), cabinet.hide(hand, false);
        for (int k = 0; k < Shoves; ++k) if (at(Shuts + float(k) * Each + .38f)) on.board.play(Slam), on.board.play(Crack);
        if (at(Shuts + (Shoves - 1) * Each + .38f)) cabinet.hide("Papers", false);
        if (at(5.8f)) on.board.play(Bell), says(won, "There. Your claim is closed."), on.people.act(winner, Act::Heart);
        if (at(7)) on.board.says("Claims may be reopened with a crowbar.");
        if (clock < Shuts) on.view.closeOn(here, 245, 100, passed, 8);
        else on.view.closeOn(here, 150, 88, passed, 18);
    }

public:
    using Ending::Ending;
    ~ClaimClosed() override { cabinet.drop(), on.people.sink(loser, 0), on.people.hide(loser, false); }
};
}
