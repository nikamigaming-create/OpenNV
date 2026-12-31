// How a fight ends when the winner knows the right keys. Every ending is a little play along one clock. Until Placed the winner still walks to
// where the play wants them, so nobody acts before that.
#pragma once
#include "props.hpp"
#include "stage.hpp"

namespace ring {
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
    // One of the two says something, or the committee does. Their loudspeaker shows it, and it is heard in their own voice. Says how long that takes.
    float says(const Character& who, const std::string& line, const std::string& what) const { return on.board.says(who.person.name + ": " + what), on.voices.say(who.key + ("_" + line)); }
    float announces(const std::string& line, const std::string& what) const { return on.board.says(what), on.voices.say(line); }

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
    static constexpr float Comes = .2f, Hangs = 1.1f, Reaches = 1.2f, Pulled = 1.6f, Rains = 1.75f, Small = 2.7f, Dry = 3.7f, Leaves = 4.2f, Welcome = 5.1f, Both = 7, Cries = 7.2f, Supper = 8.1f, Wall = 62, Up = 210;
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
        baby.move("ArmLeft", turned({1, 0, 0}, .25f * kicks));
        baby.move("ArmRight", turned({1, 0, 0}, -.25f * kicks));
    }
    void play(const Match& match, float passed) override {
        const float here = match.two[std::size_t(loser)].at;
        const bool fromLeft = match.two[std::size_t(winner)].at < here;
        if (at(0)) announces("approves", "Second Childhood. The committee approves.");
        if (at(Comes)) {
            works.hang(on.models, "Serum", SerumParts);
            on.voices.play("creak");
        }
        if (at(Reaches)) on.people.act(winner, Act::Slap);
        if (at(Rains)) on.voices.play("pour");
        if (at(Small)) {
            baby.hang(on.models, ("Baby" + std::to_string(numberOfLoser())).c_str(), BabyParts);
            on.people.hide(loser, true);
            for (const char* const sound : {"steam", "vanish", "drips"}) on.voices.play(sound);
            on.voices.say("childhood");
            on.board.call("SECOND CHILDHOOD", 2.8f);
            on.puffs.burst(on.models, Puff::Steam, {here, -30, 60}, 100, 1);
        }
        if (at(Dry)) on.people.act(winner, Act::Laughs);
        if (at(Small + .5f) || at(Cries)) on.voices.play("cry");
        if (at(Welcome)) announces(won.key + std::string("_member"), "Congratulations, " + won.person.name + ". It is a member.");
        if (at(Supper)) announces("serum", "The serum wears off by supper. The dignity does not.");
        if (works) {
            const float up = Up * (1 - ease(clock, Comes, Hangs) + ease(clock, Leaves, Leaves + 1));
            works.put({here, Wall, up});
            rain();
            works.move(fromLeft ? "LeverLeft" : "LeverRight", turned({1, 0, 0}, 1.5f * ease(clock, Pulled, Pulled + .15f)));
            if (clock > Leaves + 1.1f) works.drop();
        }
        if (baby) {
            baby.put({here, 4, 1}, fromLeft ? -.25f : .25f, .85f + .15f * ease(clock, Small, Small + .2f));
            cry();
        }
        const float towards = fromLeft ? -1.f : 1.f;
        if (clock < Small) on.view.closeOn(here + 30 * towards, 330, 118, passed);
        else if (clock < Both) on.view.closeOn(here + 12 * towards, 125, 54, passed, 12);         // a baby is no higher than a knee
        else on.view.closeOn(here + 38 * towards, 235, 96, passed, 8);
    }

public:
    using Ending::Ending;
    ~Childhood() override { works.drop(), baby.drop(), on.people.hide(loser, false); }
};

// The Apology. The winner has to say sorry for every single blow of the whole fight, one after the other, until the loser would rather lie down.
class Apology : public Ending {
    static constexpr float Begins = 2.7f, Pause = .3f, Quick = .09f, Slow = .7f, Rattles = 3;
    static constexpr std::size_t Spoken = 2;                                 // so many are said with feeling. Then the winner gets into the swing of it
    std::vector<const Move*> blows;
    std::size_t said = 0;
    float next = Begins, each = Slow;
    bool accepted = false;

    void sayNext() {
        const std::size_t way = said % won.sorry.size();
        const std::string blow = blows[said]->name;
        std::string line = won.sorry[way], file = blow;
        line.replace(line.find('%'), 1, blow);
        if (said < Spoken) {
            for (char& letter : file) letter = letter == ' ' ? '_' : char(std::tolower(letter));
            next = clock + Pause + says(won, "sorry" + std::to_string(way) + "_" + file, line);
        } else {
            if (said == Spoken) on.voices.say(won.key + std::string("_rattles")), each = std::clamp(Rattles / float(blows.size() - Spoken), Quick, Slow);
            on.board.says(won.person.name + ": " + line);
            next = clock + each;
        }
        ++said;
        on.board.count(int(said));
        if (said == Spoken + 1) on.people.act(loser, Act::Weeps);
        if (said % 4 == 0) on.people.act(winner, Act::Heart);
    }
    void play(const Match& match, float passed) override {
        if (at(0)) {
            on.voices.play("chime");
            announces("sorry", "The Apology. One for every blow, please.");
        }
        if (at(Placed)) {
            on.people.act(winner, Act::Heart);
            on.people.act(loser, Act::Calm);
        }
        if (said < blows.size() && clock >= next) sayNext();
        else if (!accepted && said == blows.size() && clock >= next) {
            accepted = true;
            on.voices.hush();                                                // nobody can listen to this any longer
            next = clock + says(lost, "enough", lost.enough) + Pause;
            on.voices.play("fall");
            on.people.act(loser, Act::Falls);
        }
        else if (accepted && clock >= next) {
            next = 1000;
            on.voices.say("reconciled");
            announces("accepted", "Accepted. The committee is moved, and would like to go home.");
            on.board.call("RECONCILED", 1.5f);
        }
        const float middle = (match.two[0].at + match.two[1].at) / 2;
        if (!accepted) on.view.closeOn(middle, 300, 104, passed);
        else on.view.closeOn(middle, 330, 98, passed);
    }

public:
    Apology(Stage stage, int winner_, const Character& won_, const Character& lost_, std::vector<const Move*> blows_) : Ending(stage, winner_, won_, lost_), blows(std::move(blows_)) {}
};

// Agnes Marrow's: the committee's rubber stamp comes down on the loser, who stays on the floor as a notice.
class Verdict : public Ending {
    static constexpr float Falls = 1.5f, Lands = 1.66f, Lifts = 2.7f, Gone = 3.9f, Up = 420;
    Prop stamp;

    void play(const Match& match, float passed) override {
        const float here = match.two[std::size_t(loser)].at;
        if (at(0)) says(won, "motion", "Motion to reject. All in favour?");
        if (at(Falls - .4f)) on.voices.play("whoosh");
        if (at(Placed)) on.people.act(winner, Act::Points);
        if (at(.1f) && stamp.hang(on.models, "Stamp", StampParts)) {
            for (int k = 0; k < 4; ++k) stamp.hide("Loser" + std::to_string(k), true);
            stamp.hide("Print", true);
        }
        if (at(Lands)) {
            on.voices.play("stamp");
            on.words.say(on.models, "BAM", here);
            on.people.hide(loser, true);
            on.view.shake(9);
            on.puffs.burst(on.models, Puff::Dust, {here, -60, 110}, 125, 1.1f);
            on.puffs.fling(on.models, Crumb::Blood, {here, -40, 8}, 40, {-330, -120, 20}, {330, 20, 210}, 2.6f);
            stamp.hide("Loser" + std::to_string(numberOfLoser()), false);
            stamp.hide("Print", false);
        }
        if (at(Lifts)) on.voices.play("squelch");
        if (at(Lifts + .4f)) {
            says(won, "carried", "Carried.");
            on.voices.say("denied");
            on.people.act(winner, Act::Heart);
        }
        if (at(5.4f)) announces("friday", "The notice may be inspected on the floor until Friday.");
        const float fallen = std::clamp((clock - Falls) / (Lands - Falls), 0.f, 1.f), high = Up * (1 - fallen * fallen + ease(clock, Lifts, Gone));
        stamp.put({here, 6, 1});
        stamp.move("Stamp", turned({0, 0, 1}, 0, {0, 0, high - Up}));
        if (clock < Lifts + .6f) on.view.closeOn((match.two[0].at + match.two[1].at) / 2, 325, 98, passed);
        else on.view.closeOn(here, 118, 150, passed, 48);
    }

public:
    using Ending::Ending;
    ~Verdict() override { stamp.drop(), on.people.hide(loser, false); }
};

// Deacon Ham's: a chop for every parcel, from the feet up, and all of it lands in his crate, wrapped and labelled.
class Butchery : public Ending {
    static constexpr int Parcels = 7, Boots = 6;                             // nobody buys boots, so they stay where they stood
    static constexpr float First = 1.1f, Each = .52f, Lands = .30f, Flies = .46f, Tall = 132, Front = -26;       // Lands: how long an arm needs to get there
    Prop crate;

    void play(const Match& match, float passed) override {
        const float here = match.two[std::size_t(loser)].at, away = match.two[std::size_t(winner)].at < here ? 1.f : -1.f, there = std::clamp(here + away * 74, -250.f, 250.f);
        if (at(0)) says(won, "hold", "Hold still, friend. I'm a professional.");
        if (at(.1f)) crate.hang(on.models, "Parcels", ParcelsParts);
        crate.put({there, Front, 1});
        for (int k = 0; k < Parcels; ++k) {
            const float cut = First + float(k) * Each;
            const std::string parcel = "Parcel" + std::to_string(k);
            if (at(cut - Lands)) {
                on.people.act(winner, k % 2 ? Act::Cross : Act::Jab);
                on.voices.play("swing");
            }
            if (at(cut)) {
                on.voices.play("chop");
                if (k % 2) on.voices.play(lost.key + std::string("_hurts"));
                on.people.act(loser, k % 2 ? Act::HitJaw : Act::HitBelly);
                on.view.shake(2);
                on.puffs.fling(on.models, Crumb::Blood, {here - away * 10, -20, 88}, 14, {-40 * away, -90, 20}, {260 * away, 30, 220}, 2.2f);
                on.puffs.burst(on.models, Puff::Star, {here - away * 14, -24, 92}, 34, .2f, float(k) * 1.7f);
            }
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
        if (at(last + .5f)) {
            on.voices.play("ding");
            says(won, "fresh", "Fresh today! Who had the ribs?");
            on.voices.say("sold");
            on.people.act(winner, Act::Cheers);
        }
        if (at(last + 4.2f)) announces("hands", "The committee reminds you to wash your hands.");
        if (clock < last) on.view.closeOn((match.two[std::size_t(winner)].at + there) / 2, 285, 94, passed);
        else on.view.closeOn((here + there) / 2 - 8 * away, 155, 98, passed, 24);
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
        hatch.move("LidLeft", turned({0, 1, 0}, -1.9f * open));
        hatch.move("LidRight", turned({0, 1, 0}, 1.9f * open));
    }
    // A puff grows, rises and is gone. The first ones leave through the hatch, the others through the spout.
    void steam(int k, Vec from, float begun) {
        const float age = clock - begun, size = age < 0 || age > 1.3f ? .001f : std::min(age * 3.2f, 1.f) * (1 - ease(age, .7f, 1.3f)) + .001f;
        puffs[std::size_t(k)].put(from + Vec{std::sin(float(k) * 2.1f) * 16, 0, 78 * age}, float(k) * 1.3f + age, size * .9f);
    }

    void play(const Match& match, float passed) override {
        const float here = match.two[std::size_t(loser)].at, spout = here - .86f * 70;
        if (at(0)) says(won, "hot", "You know what this place hasn't got? Hot water.");
        if (at(Placed)) on.people.act(winner, Act::Points);
        if (at(.1f) && hatch.hang(on.models, "Hatch", HatchParts)) {
            hatch.hide("Puff", true);
            hatch.hide("Boots", true);
            for (Prop& puff : puffs) {
                puff.hang(on.models, "Hatch", HatchParts);
                for (const Part& part : HatchParts) puff.hide(part.name, std::string_view(part.name) != "Puff");
            }
        }
        hatch.put({here, 0, 1});
        lids(ease(clock, Opens, Opens + .25f) - ease(clock, Shuts, Shuts + .15f));
        if (at(Opens)) {
            on.voices.play("steel");
            on.voices.play("steam");
        }
        if (at(Drops)) on.voices.play("swing_heavy");
        if (at(Drops + .45f)) on.voices.play("splash");
        const float fallen = std::clamp((clock - Drops) / .55f, 0.f, 1.f);
        on.people.sink(loser, Tall * fallen * fallen);
        if (at(Drops + .55f)) on.people.hide(loser, true);
        if (at(Opens)) on.puffs.burst(on.models, Puff::Steam, {here, -10, 50}, 90, 1.1f, 0, {0, 0, 20});
        if (at(Shuts + .15f)) {
            on.view.shake(4);
            on.puffs.burst(on.models, Puff::Dust, {here, -44, 72}, 84, .8f);
        }
        if (at(Shuts + .15f)) on.voices.play("slam");
        if (at(Boils)) {
            on.voices.play("bubbles");
            says(won, "second", "Give it a second.");
        }
        const float warm = Cold + Soup * ease(clock, Boils, Coughs), shivers = clock > Boils && clock < Coughs ? std::sin(clock * 55) * .05f : 0;
        hatch.move("Needle", turned({0, 1, 0}, warm + shivers));
        if (at(Coughs)) {
            on.voices.play("cough");
            hatch.hide("Boots", false);
            on.puffs.burst(on.models, Puff::Steam, {spout, 4, 112}, 70, 1, 0, {0, 0, 24});
        }
        if (at(Coughs + .5f)) on.voices.play("fall");
        const float out = std::clamp((clock - Coughs) / .5f, 0.f, 1.f);
        hatch.move("Boots", turned({1, 0, 0}, (1 - out) * 6, {0, 0, 118 * (1 - out * out)}));
        steam(0, {here - 14, -6, 4}, Opens + .1f);
        steam(1, {here + 16, 8, 4}, Opens + .35f);
        for (int k = 2; k < Puffs; ++k) steam(k, {spout, 28, 118}, Coughs + float(k - 2) * .22f);
        if (at(Coughs + .7f)) {
            on.voices.play("ding");
            announces("restored", "Hot water has been restored. Thank you, whoever that was.");
            on.people.act(winner, Act::Cheers);
        }
        const float towards = match.two[std::size_t(winner)].at < here ? -1.f : 1.f;
        if (clock < Boils) on.view.closeOn(here + 28 * towards, 255, 135, passed, 20);
        else if (clock < Coughs) on.view.closeOn(here + (towards < 0 ? -12.f : 45.f), 205, 98, passed);          // the gauge, and whoever waits for it
        else on.view.closeOn(here - 20, 280, 98, passed);
    }

public:
    using Ending::Ending;
    ~HotWater() override {
        hatch.drop();
        for (Prop& puff : puffs) puff.drop();
        on.people.sink(loser, 0);
        on.people.hide(loser, false);
    }
};

// Mister Pleasant's: the claim is closed. It needs several attempts, because the claimant is still partly in the way.
class ClaimClosed : public Ending {
    static constexpr float Rises = .5f, Opens = 1.5f, Stuffs = 2.3f, Blow = .62f, Lands = .47f, Each = .5f, Shuts = 4.15f, Out = 36, Tall = 135, High = 124;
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
        const float here = match.two[std::size_t(loser)].at;
        const std::string hand = "Hand" + std::to_string(numberOfLoser());
        if (at(0)) says(won, "drawer", "Let's find you the right drawer.");
        if (at(Placed)) on.people.act(winner, Act::Points);
        if (at(.1f) && cabinet.hang(on.models, "Cabinet", CabinetParts)) {
            for (int k = 0; k < 4; ++k) cabinet.hide("Hand" + std::to_string(k), true);
            cabinet.hide("Papers", true);
        }
        if (at(Rises)) on.voices.play("creak");
        if (at(Opens)) on.voices.play("steel");
        cabinet.put({here, 0, 1 - High * (1 - ease(clock, Rises, Opens - .1f))});
        const Transform drawer = turned({0, 0, 1}, 0, {0, -Out * open(), 0});
        cabinet.move("Drawer", drawer);
        cabinet.move(hand, drawer);
        // The claimant hops when the drawer comes out, and is then knocked into it blow by blow.
        const float hop = std::sin(ease(clock, Opens, Opens + .5f) * Pi) * 26;
        float in = 0;
        for (int k = 0; k < Shoves; ++k) {
            const float blow = Stuffs + float(k) * Blow;
            if (at(blow - Lands)) {
                on.people.act(winner, Act::Haymaker);
                on.voices.play("swing_heavy");
            }
            if (at(blow)) {
                on.voices.play("punch");
                on.voices.play(lost.key + std::string("_hurts"));
                on.view.shake(3);
                on.puffs.burst(on.models, Puff::Star, {here, -30, 96}, 46, .25f, float(k) * 2);
                on.puffs.fling(on.models, Crumb::Sweat, {here, -30, 96}, 14, {-180, -90, 20}, {180, 20, 220}, 1.8f);
            }
            in += ease(clock, blow, blow + .1f) / Shoves;
        }
        on.people.sink(loser, Tall * in - hop);
        if (at(Shuts - .05f)) {
            on.people.hide(loser, true);
            cabinet.hide(hand, false);
        }
        for (int k = 0; k < Shoves; ++k) {
            if (at(Shuts + float(k) * Each + .38f)) {
                on.voices.play("slam");
                on.view.shake(4);
                on.puffs.burst(on.models, Puff::Dust, {here, -40, 70}, 80, .7f);
            }
        }
        if (at(Shuts + (Shoves - 1) * Each + .38f)) cabinet.hide("Papers", false);
        if (at(6.1f)) {
            on.voices.play("ding");
            says(won, "closed", "There. Your claim is closed.");
            on.voices.say("closes");
            on.people.act(winner, Act::Heart);
        }
        if (at(10)) announces("crowbar", "Claims may be reopened with a crowbar.");
        const float towards = match.two[std::size_t(winner)].at < here ? -1.f : 1.f;
        if (clock < Shuts) on.view.closeOn(here + 25 * towards, 275, 94, passed, 4);
        else on.view.closeOn(here + 18 * towards, 175, 102, passed, 14);
    }

public:
    using Ending::Ending;
    ~ClaimClosed() override { cabinet.drop(), on.people.sink(loser, 0), on.people.hide(loser, false); }
};
}
