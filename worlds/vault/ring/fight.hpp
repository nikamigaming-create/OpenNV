// The fight in the narrow room: two people on one line, seen from the side. Only rules are in here, nothing of the game. Places are in
// the game's units (70 to a metre) along the line, times in seconds.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <optional>
#include <random>
#include <string>
#include <vector>

namespace ring {
// Whole movements from the plugin file, in the order of ACTS in ring.py.
enum class Act {
    HitHead, HitJaw, HitBelly, Sways, Cheers, Laughs, Points, Weeps, Heart, Slap, Calm, Falls, Rises,
    Stance, Forward, Backward, Ducked, InTheAir, Guard, Blocked,
    Jab, Cross, Haymaker, LowKick, LegionAssault, RangerTakedown, KhanTrick,
    FromBehind, FullSteam, ColdBlast, Shoots, Frozen
};

enum class Height { High, Middle, Low };        // ducking gets under what is high, jumping over what is low
enum class Trick { None, Vanishes, Rides, Sends };                           // what only one of the four can do
enum class Finish { None, Brutal, Childhood, Apology };

// The runs are written with f and b (towards and away from the other one), u, d, p (punch), h (heavy) and g (guard).
struct Move {
    const char* name;
    const char* run;
    Act motion;
    float lands, next, over;                    // when it hits, when another one may follow, when it ends
    float meets, damage, push;                  // how far apart the two stand when it meets the other one, measured on the movement itself
    Height height;
    float lunge = 0;                            // how far its owner can go forward to get there
    bool knocksDown = false, big = false;       // big ones throw a word into the room
    float dazes = 0;
    bool steady = false;                        // a light blow does not stop it
    const char* word = nullptr;
    Trick trick = Trick::None;
    float starts = 0;                           // when its owner sets off towards the other one
    float flies = 0;                            // how fast it goes along the line, for what is sent
    float freezes = 0;                          // how long the other one stands in ice
};

// The times are those of the game's own movements.
inline const std::vector<Move>& everybodysMoves() {
    static const std::vector<Move> all = {
        {"Jab", "p", Act::Jab, .30f, .53f, .77f, 82, 5.5f, 10, Height::High, 10},
        {"Cross", "pp", Act::Cross, .34f, .75f, 1.10f, 86, 3, 24, Height::High, 20},
        {"Haymaker", "h", Act::Haymaker, .47f, 1.00f, 1.43f, 70, 24, 40, Height::High, 26, false, true, 0, false, "BAM"},
        {"Low kick", "dh", Act::LowKick, .27f, .60f, .83f, 78, 13, 16, Height::Low, 8},
        {"Legion Assault", "ffh", Act::LegionAssault, .73f, 1.33f, 1.60f, 72, 7, 60, Height::Middle, 110, true, true, 0, true, "KRUMP"},
        {"Ranger Takedown", "dbh", Act::RangerTakedown, .67f, 1.03f, 1.13f, 76, 7.5f, 30, Height::Middle, 20, true, true, 0, true, "DONK"},
        {"Khan Trick", "bfp", Act::KhanTrick, .40f, .93f, 1.47f, 72, 15, 8, Height::High, 22, false, false, 1.1f},
    };
    return all;
}

struct Pad { bool left = false, right = false, up = false, down = false, punch = false, heavy = false, guard = false; };

struct Person {
    std::string name;
    float eager = .5f, careful = .5f, quick = .25f;     // how often one strikes, how often one guards, how long one takes to see a blow coming
    std::string likes;                                  // the name of the move one loves
    std::string brutal = "fdp", childhood = "dug", apology = "bbg";     // how this one ends a fight
    float brutalFrom = 110, brutalLasts = 9;            // how far away one stands for the brutal one, and how long it takes
    std::optional<Move> own;                            // what nobody else can do
};

enum class Doing { Stands, Forward, Back, Ducks, Jumps, Strikes, Guards, Blocks, Hurt, Frozen, Falls, Rises, Dazed, Beaten, Wins };

struct Fighter {
    Person who;
    float at = 0, high = 0, rising = 0, health = 100;
    float slides = 0;                                   // how far a blow still drives this one along the line
    int side = 1;                                       // 1 looks along the line, -1 against it
    Doing doing = Doing::Stands;
    float clock = 0, lasts = 0;                         // how long one has been at it, and how long it takes
    const Move* move = nullptr;
    const Move* by = nullptr;                           // the last blow one took
    bool struck = false, guarding = false, ducking = false;
    int wins = 0, taken = 0;                            // rounds; blows in one go
    unsigned begun = 0;                                 // goes up whenever something new begins
    float warm = 0;                                     // for how long one cannot be frozen again

    static constexpr float Goes = .30f, Arrives = .44f, Returns = .58f;        // when somebody who vanishes is not there, and when they get behind the other
    bool gone() const { return doing == Doing::Strikes && move->trick == Trick::Vanishes && clock >= Goes && clock < Returns; }

    bool free() const { return doing == Doing::Stands || doing == Doing::Forward || doing == Doing::Back || doing == Doing::Ducks || doing == Doing::Guards; }
    bool onTheFloor() const { return doing == Doing::Falls || doing == Doing::Rises || doing == Doing::Beaten; }
    void begin(Doing what, float time = 0) { doing = what, clock = 0, lasts = time, ++begun; }
};

// Something on its way along the line.
struct Shot {
    int who = 0;
    const Move* move = nullptr;
    float at = 0;
    int side = 1;
};

struct Event {
    enum Kind { Round, Fight, Swing, Hit, Guarded, Big, Fall, RoundWon, Even, Conclude, Ending, Over, Vanishes, Returns, Rides, Sends, Freezes, Thaws } kind;
    int who = 0;                                        // whose doing it was
    const Move* move = nullptr;
    int count = 0;
};

constexpr float Placed = .45f;                          // by then both stand where an ending wants them
// How long an ending takes, in seconds.
inline float lengthOf(Finish finish, const Person& winner) {
    switch (finish) {
    case Finish::Brutal: return winner.brutalLasts;
    case Finish::Childhood: return 12.4f;
    case Finish::Apology: return 23.5f;
    default: return 3;
    }
}

class Match {
public:
    static constexpr float Wall = 190, Near = 74, Step = 1 / 60.f, Walk = 118, Backwards = 92, Leap = 290, Falling = 760, TimeToConclude = 6, Breath = 1;
    static constexpr float Gives = 12, Misses = 5, Slides = 13;      // how far one leans back for a blow, how far off still counts, how fast a push is spent
    static constexpr float Lying = 1.15f, Rising = 1.36f, Stage = 110, Talking = 82;     // the end is played where both can be seen well
    static constexpr int RoundsToWin = 2;
    enum class Phase { Ready, Fight, Won, Conclude, Ending, Over };

    std::array<Fighter, 2> two;
    std::vector<Event> events;                          // what happened since they were last read
    std::vector<Shot> shots;
    Phase phase = Phase::Ready;
    Finish finish = Finish::None;
    int round = 1, winner = -1;
    float clock = 0, left = 60;

    Match(Person a, Person b) {
        two[0].who = std::move(a);
        two[1].who = std::move(b);
        begin();
    }

    void pass(float time, const std::array<Pad, 2>& pads) {
        for (owed = std::min(owed + time, .25f); owed >= Step; owed -= Step) step(pads);
    }

private:
    struct Press { char key; double when; };
    std::array<std::vector<Press>, 2> pressed;
    std::array<Pad, 2> before;
    struct Wish { const Move* move = nullptr; double when = 0; };
    std::array<Wish, 2> wishes;                         // a run that came a little before the body was free for it
    static constexpr double KeyToKey = .32, Patience = .5;
    float owed = 0, still = 0;                          // a big blow stops everything for a moment
    double now = 0;

    void tell(Event::Kind kind, int who = 0, const Move* move = nullptr, int count = 0) { events.push_back({kind, who, move, count}); }
    void enter(Phase next) { phase = next, clock = 0; }
    static float markOf(const Fighter& f) { return -85.f * float(f.side); }                  // whoever got behind the other stays on that side
    // Everybody goes back to their own mark, and whoever lay on the floor gets up first. Says whether both are there.
    bool backToTheMarks() {
        bool there = true;
        for (int k = 0; k < 2; ++k) {
            Fighter& f = two[std::size_t(k)];
            f.clock += Step;
            if (f.doing == Doing::Rises && f.clock < f.lasts) { there = false; continue; }
            walkTo(f, markOf(f));
            there = there && f.doing == Doing::Stands;
        }
        return there;
    }
    void begin() {
        for (int k = 0; k < 2; ++k) {
            Fighter& f = two[std::size_t(k)];
            if (round == 1) {
                f.side = k ? -1 : 1;
                f.at = markOf(f);
            }
            f.high = f.rising = f.slides = 0;
            f.health = 100;
            f.taken = 0;
            f.warm = 0;
            f.guarding = f.ducking = false;
            if (f.doing == Doing::Beaten) f.begin(Doing::Rises, Rising);
            else f.begin(Doing::Stands);
        }
        left = 60;
        wishes = {};
        shots.clear();
        enter(Phase::Ready);
        tell(Event::Round, 0, nullptr, round);
    }

    // What was pressed just now, written from this one's point of view.
    void listen(int who, const Pad& pad) {
        const Pad& old = before[std::size_t(who)];
        const bool right = two[std::size_t(who)].side > 0;
        auto& all = pressed[std::size_t(who)];
        const auto add = [&](bool is, bool was, char key) { if (is && !was) all.push_back({key, now}); };
        add(pad.left, old.left, right ? 'b' : 'f');
        add(pad.right, old.right, right ? 'f' : 'b');
        add(pad.up, old.up, 'u');
        add(pad.down, old.down, 'd');
        add(pad.punch, old.punch, 'p');
        add(pad.heavy, old.heavy, 'h');
        add(pad.guard, old.guard, 'g');
        if (all.size() > 12) all.erase(all.begin(), all.end() - 12);
        before[std::size_t(who)] = pad;
    }
    // Whether the last keys are this run, the last of them pressed in this very step, and each soon after the one before.
    bool ran(int who, const std::string& run) const {
        const auto& all = pressed[std::size_t(who)];
        if (run.empty() || all.size() < run.size() || all.back().when != now) return false;
        const std::size_t first = all.size() - run.size();
        for (std::size_t k = 0; k < run.size(); ++k) {
            const Press& press = all[first + k];
            if (press.key != run[k] || (k && press.when - all[first + k - 1].when > KeyToKey)) return false;
        }
        return true;
    }
    const Move* wanted(int who, bool ducked) const {
        const Move* best = nullptr;
        const auto look = [&](const Move& m) {
            const std::string run = m.run;
            // Whoever is down already does not have to press down again.
            const bool now_ = ran(who, run) || (ducked && run[0] == 'd' && run.size() == 2 && ran(who, run.substr(1)));
            if (now_ && (!best || run.size() > std::string(best->run).size())) best = &m;
        };
        if (const auto& own = two[std::size_t(who)].who.own) look(*own);
        for (const Move& m : everybodysMoves()) look(m);
        return best;
    }

    void strike(int who, const Move& move) {
        Fighter& f = two[std::size_t(who)];
        f.move = &move;
        f.struck = false;
        f.ducking = false;
        f.begin(Doing::Strikes, move.over);
        tell(Event::Swing, who, &move);
    }
    void act(int who, const Pad& pad) {
        Fighter& f = two[std::size_t(who)];
        Wish& wish = wishes[std::size_t(who)];
        if (const Move* const asked = wanted(who, f.doing == Doing::Ducks)) wish = {asked, now};
        const bool chained = f.doing == Doing::Strikes && f.struck && f.clock >= f.move->next;
        if (wish.move && now - wish.when <= Patience && (f.free() || chained)) {
            strike(who, *wish.move);
            wish = {};
            return;
        }
        if (!f.free()) return;
        f.guarding = pad.guard;
        f.ducking = pad.down;
        if (pad.up && !pad.guard) { f.rising = Leap, f.guarding = false, f.begin(Doing::Jumps); return; }
        const int way = int(pad.right) - int(pad.left);
        const Doing next = pad.guard ? Doing::Guards : pad.down ? Doing::Ducks : !way ? Doing::Stands : way == f.side ? Doing::Forward : Doing::Back;
        if (next != f.doing) f.begin(next);
        if (next == Doing::Forward) f.at += float(f.side) * Walk * Step;
        if (next == Doing::Back) f.at -= float(f.side) * Backwards * Step;
    }
    // Whoever strikes goes to where the blow meets the other one, as far as it carries, and is there just in time.
    static float stepIn(const Fighter& f, const Fighter& other) {
        const Move& m = *f.move;
        if (f.clock < m.starts || m.flies) return 0;
        const float left = std::max(m.lands - f.clock, Step), missing = std::abs(other.at - f.at) - m.meets, whole = m.lands - m.starts;
        return std::clamp(missing * Step / left, -Gives * Step / whole, m.lunge * Step / whole);
    }
    bool passes(const Fighter& f, float moment) const { return f.clock >= moment && f.clock - Step < moment; }
    // Out of sight for a moment, and then behind the other one, who turns round at once.
    void vanish(int who) {
        Fighter &f = two[std::size_t(who)], &other = two[std::size_t(1 - who)];
        if (passes(f, Fighter::Goes)) tell(Event::Vanishes, who, f.move);
        if (passes(f, Fighter::Arrives)) {
            f.at = other.at + float(f.side) * f.move->meets;
            f.side = -f.side;
            other.side = -other.side;
        }
        if (passes(f, Fighter::Returns)) tell(Event::Returns, who, f.move);
    }
    // Tells whether a blow lands in this step.
    bool move(int who, const Pad& pad) {
        Fighter& f = two[std::size_t(who)];
        f.clock += Step;
        switch (f.doing) {
        case Doing::Jumps:
            f.high += f.rising * Step;
            f.rising -= Falling * Step;
            f.at += float(int(pad.right) - int(pad.left)) * Walk * Step;
            if (f.high <= 0) {
                f.high = 0;
                f.begin(Doing::Stands);
            }
            break;
        case Doing::Strikes:
            if (f.move->trick == Trick::Vanishes) vanish(who);
            if (f.move->trick == Trick::Rides && passes(f, f.move->starts)) tell(Event::Rides, who, f.move);
            if (f.clock < f.move->lands) f.at += float(f.side) * stepIn(f, two[std::size_t(1 - who)]);
            if (!f.struck && f.clock >= f.move->lands) return f.struck = true;
            if (f.clock >= f.lasts) f.begin(Doing::Stands);
            break;
        case Doing::Falls:
            if (f.clock >= f.lasts) f.begin(Doing::Rises, Rising);
            break;
        case Doing::Frozen:
            if (f.clock >= f.lasts) {
                thaw(who);
                f.begin(Doing::Stands);
            }
            break;
        case Doing::Hurt: case Doing::Rises: case Doing::Blocks:
            if (f.clock >= f.lasts) {
                f.taken = 0;
                f.begin(Doing::Stands);
            }
            break;
        default: break;
        }
        return false;
    }
    // Whether somebody is where a blow comes, or has ducked or jumped, or is not there at all.
    static bool isMet(const Fighter& other, const Move& m) {
        if (other.onTheFloor() || other.high > 38 || other.gone()) return false;
        return m.height != Height::High || !other.ducking || other.guarding;
    }
    bool reaches(int who) const {
        const Fighter &f = two[std::size_t(who)], &other = two[std::size_t(1 - who)];
        return std::abs(other.at - f.at) <= f.move->meets + Misses && isMet(other, *f.move);
    }
    void thaw(int who) { two[std::size_t(who)].warm = 4, tell(Event::Thaws, who); }
    // What was sent goes on along the line until it meets somebody or the wall.
    void fly() {
        for (std::size_t k = 0; k < shots.size();) {
            Shot& shot = shots[k];
            const Fighter& other = two[std::size_t(1 - shot.who)];
            const float before_ = shot.at;
            shot.at += float(shot.side) * shot.move->flies * Step;
            const bool there = (other.at - before_) * float(shot.side) >= 0 && (other.at - shot.at) * float(shot.side) <= 12;
            const bool meets = there && isMet(other, *shot.move);
            if (!meets && std::abs(shot.at) < Wall + 100) { ++k; continue; }
            const Shot spent = shot;
            shots.erase(shots.begin() + std::ptrdiff_t(k));
            if (meets) land(spent.who, *spent.move, spent.side);
        }
    }
    void land(int who, const Move& m, int side) {
        Fighter& other = two[std::size_t(1 - who)];
        const bool stopped = (other.free() || other.doing == Doing::Blocks) && other.guarding && (m.height != Height::Low || other.ducking);
        if (stopped) {
            other.slides += float(side) * m.push * .6f;
            other.begin(Doing::Blocks, .36f);
            other.health = std::max(1.f, other.health - m.damage * .12f);
            tell(Event::Guarded, who, &m);
            return;
        }
        other.health = std::max(0.f, other.health - m.damage * std::pow(.88f, float(other.taken)));
        ++other.taken;
        other.by = &m;
        if (other.doing == Doing::Frozen) thaw(1 - who);
        const bool standsIt = other.health > 0 && !m.big && other.doing == Doing::Strikes && other.move->steady && !other.struck;
        if (!standsIt) {
            other.slides += float(side) * m.push;
            other.guarding = other.ducking = false;
            other.high = 0;
        }
        tell(Event::Hit, who, &m, other.taken);
        if (m.big) {
            tell(Event::Big, who, &m);
            still = .11f;
        }
        if (standsIt) return;
        if (m.knocksDown || !other.health) {
            other.begin(Doing::Falls, Lying);
            tell(Event::Fall, 1 - who);
        }
        else if (m.freezes && other.warm <= 0) {
            other.begin(Doing::Frozen, m.freezes);
            tell(Event::Freezes, 1 - who);
        }
        else other.begin(Doing::Hurt, m.dazes ? m.dazes : m.big ? .72f : .48f);
    }
    // A push is quick at first and then runs out. Whoever has the wall behind gives the rest of it back.
    void slide() {
        for (std::size_t k = 0; k < 2; ++k) {
            Fighter &f = two[k], &other = two[1 - k];
            const float now_ = f.slides * (1 - std::exp(-Step * Slides)), wanted = f.at + now_, there = std::clamp(wanted, -Wall, Wall);
            f.at = there;
            f.slides -= now_;
            if (there != wanted) {
                other.at -= wanted - there;
                other.slides -= f.slides;
                f.slides = 0;
            }
        }
    }
    // Goes to a place on the line, on its own feet. Says whether it is there.
    void walkTo(Fighter& f, float place) {
        const float way = place - f.at, pace = (way * float(f.side) > 0 ? Walk : Backwards) * Step;
        const Doing how = std::abs(way) < pace ? Doing::Stands : way * float(f.side) > 0 ? Doing::Forward : Doing::Back;
        f.at += std::clamp(way, -pace, pace);
        if (f.doing != how) f.begin(how);
    }
    // The loser staggers to where all can see, and the winner takes a step back, or one closer when the ending wants it.
    void takePlaces(float apart) {
        Fighter &best = two[std::size_t(winner)], &worst = two[std::size_t(1 - winner)];
        const float ahead = std::clamp(worst.at * float(best.side), Stage - Wall, Stage), middle = ahead * float(best.side), pace = 70 * Step;       // room for both
        worst.at += std::clamp(middle - worst.at, -pace, pace);
        worst.slides = best.slides = 0;
        if (best.doing != Doing::Strikes) walkTo(best, worst.at - float(best.side) * apart);
        else move(winner, {});
    }
    float apartFor(Finish how) const { return how == Finish::Brutal ? two[std::size_t(winner)].who.brutalFrom : Talking; }

    // Nobody leaves the line, nobody walks through the other, and both always look at each other.
    void keepApart() {
        Fighter &a = two[0], &b = two[1];
        const float gap = (b.at - a.at) * float(a.side);
        if (gap < Near) { const float half = (Near - gap) / 2 * float(a.side); a.at -= half, b.at += half; }
        for (int k = 0; k < 2; ++k) {
            Fighter &f = two[std::size_t(k)], &other = two[std::size_t(1 - k)];
            const float inside = std::clamp(f.at, -Wall, Wall);
            if (inside != f.at) {
                f.at = inside;
                other.at = f.side == (f.at > 0 ? 1 : -1) ? other.at : std::abs(other.at - f.at) < Near ? f.at + float(f.side) * Near : other.at;
            }
        }
    }

    // Two blows of the same moment both land.
    void fight(const std::array<Pad, 2>& pads) {
        std::array<const Move*, 2> landing{};
        for (int k = 0; k < 2; ++k) if (move(k, pads[std::size_t(k)])) landing[std::size_t(k)] = two[std::size_t(k)].move;
        for (int k = 0; k < 2; ++k) {
            const Move*& m = landing[std::size_t(k)];
            if (m && m->flies) {
                shots.push_back({k, m, two[std::size_t(k)].at + float(two[std::size_t(k)].side) * m->meets, two[std::size_t(k)].side});
                tell(Event::Sends, k, m);
                m = nullptr;
            }
            if (m && !reaches(k)) m = nullptr;
        }
        for (int k = 0; k < 2; ++k) if (landing[std::size_t(k)]) land(k, *landing[std::size_t(k)], two[std::size_t(k)].side);
        fly();
        for (Fighter& f : two) f.warm = std::max(0.f, f.warm - Step);
    }

    void step(const std::array<Pad, 2>& pads) {
        now += Step;
        for (int k = 0; k < 2; ++k) listen(k, pads[std::size_t(k)]);
        if (still > 0) { still -= Step; return; }
        clock += Step;
        switch (phase) {
        case Phase::Ready:
            if (const bool there = backToTheMarks(); keepApart(), there && clock >= 1.8f) {
                enter(Phase::Fight);
                tell(Event::Fight);
            }
            break;
        case Phase::Fight:
            for (int k = 0; k < 2; ++k) act(k, pads[std::size_t(k)]);
            fight(pads);
            slide();
            keepApart();
            left -= Step;
            if (!two[0].health || !two[1].health || left <= 0) decide();
            break;
        case Phase::Won:
            for (int k = 0; k < 2; ++k) if (two[std::size_t(k)].doing == Doing::Strikes) move(k, {});
            slide();
            keepApart();
            if (clock >= 2.4f) {
                ++round;
                begin();
            }
            break;
        case Phase::Conclude: {
            const Person& who = two[std::size_t(winner)].who;
            takePlaces(Stage);
            keepApart();
            finish = ran(winner, who.brutal) ? Finish::Brutal : ran(winner, who.childhood) ? Finish::Childhood : ran(winner, who.apology) ? Finish::Apology : Finish::None;
            if (finish != Finish::None) { enter(Phase::Ending), tell(Event::Ending, winner, nullptr, int(finish)); break; }
            const bool simplyHits = clock > Breath && (ran(winner, "p") || ran(winner, "h"));      // not with the last blow of the fight
            if (clock < TimeToConclude && !simplyHits) break;
            two[std::size_t(1 - winner)].begin(Doing::Beaten);
            enter(Phase::Ending);
            tell(Event::Ending, winner, nullptr, int(finish));
            break;
        }
        case Phase::Ending:
            if (finish != Finish::None && clock < Placed) {
                takePlaces(apartFor(finish));
                keepApart();
            }
            if (clock >= lengthOf(finish, two[std::size_t(winner)].who)) {
                enter(Phase::Over);
                tell(Event::Over, winner);
            }
            break;
        case Phase::Over: break;
        }
    }
    void decide() {
        shots.clear();
        if (two[0].health == two[1].health) {           // nobody won, so the round is fought again
            for (Fighter& f : two) {
                f.high = 0;
                f.begin(Doing::Beaten);
            }
            --round;
            enter(Phase::Won);
            tell(Event::Even);
            return;
        }
        winner = two[0].health > two[1].health ? 0 : 1;
        Fighter &best = two[std::size_t(winner)], &worst = two[std::size_t(1 - winner)];
        ++best.wins;
        tell(Event::RoundWon, winner, nullptr, best.wins);
        best.high = worst.high = 0;
        if (best.wins < RoundsToWin) { best.begin(Doing::Wins), worst.begin(Doing::Beaten), enter(Phase::Won); return; }
        worst.begin(Doing::Dazed);
        enter(Phase::Conclude);
        tell(Event::Conclude, winner);
    }
};

// Whoever is not played by a person at the keys. It presses the same keys, and sees a blow only after a while, as people do.
class Rival {
    std::mt19937 chance;
    std::string run;                                    // keys still to be pressed
    float thinks = 0, presses = 0, seen = 0;
    Pad holds;
    bool down = false;

    float roll() { return std::uniform_real_distribution<float>(0, 1)(chance); }
    void begin(const std::string& keys) { run = keys, presses = 0, down = false; }
    static const Move& favourite(const Fighter& me) {
        for (const Move& m : everybodysMoves()) if (me.who.likes == m.name) return m;
        return everybodysMoves().front();
    }
    static void press(Pad& pad, char key, int side) {
        switch (key) {
        case 'f': (side > 0 ? pad.right : pad.left) = true;
        break;
        case 'b': (side > 0 ? pad.left : pad.right) = true;
        break;
        case 'u': pad.up = true;
        break;
        case 'd': pad.down = true;
        break;
        case 'p': pad.punch = true;
        break;
        case 'h': pad.heavy = true;
        break;
        case 'g': pad.guard = true;
        break;
        default: break;
        }
    }

public:
    explicit Rival(unsigned seed) : chance(seed) {}

    Pad play(const Match& match, int number, float time) {
        const Fighter &me = match.two[std::size_t(number)], &other = match.two[std::size_t(1 - number)];
        if (!run.empty()) {                             // one key after the other, each let go again
            Pad pad;
            if ((presses -= time) <= 0) { presses = .055f; if (down) run.erase(0, 1); down = !down; }
            if (down && !run.empty()) press(pad, run[0], me.side);
            return pad;
        }
        if (match.phase == Match::Phase::Conclude && match.winner == number && match.clock > 1.4f) {
            const float which = roll();
            begin(which < .5f ? me.who.brutal : which < .75f ? me.who.childhood : me.who.apology);
            return {};
        }
        if (match.phase != Match::Phase::Fight) return {};
        const bool comes = std::any_of(match.shots.begin(), match.shots.end(), [&](const Shot& shot) { return shot.who != number; });
        seen = comes || (other.doing == Doing::Strikes && !other.struck) ? seen + time : 0;
        if ((thinks -= time) > 0) return holds;
        thinks = .1f + roll() * .16f;
        holds = {};
        const float gap = std::abs(other.at - me.at);
        const bool threatens = comes || gap < 125 || (other.doing == Doing::Strikes && other.move->trick != Trick::None);
        if (seen > me.who.quick && threatens && other.move && roll() < me.who.careful) {
            if (other.move->height == Height::High && roll() < .35f) holds.down = true;
            else {
                holds.guard = true;
                holds.down = other.move->height == Height::Low;
            }
            thinks = .3f;
        } else if (me.who.own && other.doing != Doing::Frozen && gap > 88 && roll() < .09f) {
            begin(me.who.own->run);
        } else if (gap > 88) {
            const Move& loved = favourite(me);
            const bool fromAfar = gap < loved.meets + loved.lunge;
            if (fromAfar && roll() < .3f) begin(loved.run);
            else if (roll() < .08f && gap < 175) begin("ffh");
            else press(holds, roll() < .8f ? 'f' : 'b', me.side);
        } else if (roll() < me.who.eager) {
            const float which = roll();
            begin(which < .3f ? favourite(me).run : which < .55f ? "p" : which < .72f ? "pp" : which < .86f ? "h" : "dh");
        } else if (roll() < .4f) press(holds, 'b', me.side);
        return holds;
    }
};
}
