// Small armies on the map: they march around houses, look for cover, shoot, charge and fall. Nothing here knows New Vegas.
// A war moves on in equal steps and draws its luck from one seed: the same orders always give the same battle.
#pragma once
#include "clouds.hpp"
#include "ground.hpp"
#include <list>
#include <string>
#include <vector>

namespace stage {

constexpr float Size = .035f;                  // of the game's own people: 128 units become 4.5, the height of a door on the map
constexpr float StepTime = 1.f / 60;

enum class Kind { Trooper, Ranger, Soldier, Paladin, Legionary, Prime, Centurion, Raider, Fiend, Settler, Ganger, Citizen, Suit, Stroller, Attendant, Driver, Count };
enum class Weapon { Rifle, Pistol, Blade };
struct Trade { const char* name; Weapon weapon; float pace, reach, aim; };      // units a second on foot, units, chance of a hit from close by
inline const Trade& tradeOf(Kind kind) {
    static constexpr Trade trades[int(Kind::Count)] = {
        {"trooper", Weapon::Rifle, 3.0f, 42, .10f}, {"ranger", Weapon::Rifle, 3.2f, 60, .22f}, {"soldier", Weapon::Rifle, 3.0f, 42, .22f}, {"paladin", Weapon::Rifle, 2.5f, 40, .50f},
        {"legionary", Weapon::Blade, 3.4f, 3, .55f}, {"prime", Weapon::Pistol, 3.3f, 30, .30f}, {"centurion", Weapon::Blade, 3.1f, 3, .80f}, {"raider", Weapon::Pistol, 3.2f, 26, .26f},
        {"fiend", Weapon::Rifle, 3.2f, 36, .28f}, {"settler", Weapon::Rifle, 2.8f, 36, .24f}, {"ganger", Weapon::Pistol, 3.0f, 26, .26f},
        {"citizen", Weapon::Pistol, 1.6f, 1, .0f}, {"suit", Weapon::Pistol, 1.6f, 1, .0f}, {"stroller", Weapon::Pistol, 1.6f, 1, .0f}, {"attendant", Weapon::Pistol, 1.8f, 1, .0f},
        {"driver", Weapon::Pistol, 2.0f, 20, .20f}};
    return trades[int(kind)];
}

struct Person {
    enum class Doing { Away, Stands, Walks, Runs, Aims, Kneels, Strikes, Falls, Flies, Lies, Cheers };
    int army = 0;
    Kind kind = Kind::Trooper;
    Doing doing = Doing::Away;
    V at, speed, slot, spot;                   // ``slot``: the own place in the ranks. ``spot``: where to go to in a fight
    bool moving = false, forward = false;      // ``forward``: falls on the face
    float facing = 0, slope = 0;               // to the left from north, in radians; how far the gun points down
    float since = 0, nextShot = 0, kick = 0, stride = 0, spin = 0, whim = 0, look = 0;
    int foe = -1, shotsHere = 0;

    bool alive() const { return doing != Doing::Away && doing != Doing::Falls && doing != Doing::Flies && doing != Doing::Lies; }
    void start(Doing what) { if (doing != what) doing = what, since = 0; }
};

struct Army {
    enum class Order { Hold, March, Attack, Defend, Cheer, Flee } order = Order::Hold;
    std::string name;
    int side = 0;
    V goal;
    float facing = 0;
    bool runs = false;
    Ground::Way way;
};

class War {
    const Ground& ground;
    Chance chance;
    double owed = 0;

public:
    struct Bomb { V at; float speed, wide; bool great; };
    std::vector<Person> people;
    std::vector<Army> armies;
    std::vector<Bomb> bombs;                   // on their way down
    Clouds clouds{chance};
    // To be heard: what, and where.
    struct Sound { enum What { Rifle, Heavy, Laser, Pistol, Blast, Nuke, Cheer, Count } what; V at; };
    std::vector<Sound> sounds;
    std::vector<V> nukes;                        // where they came down since somebody last looked

    explicit War(const Ground& ground) : ground(ground) {}
    void clear(std::uint32_t seed) { people.clear(), armies.clear(), bombs.clear(), nukes.clear(), clouds.clear(), sounds.clear(), chance.start(seed), owed = 0; }

    // ---------------------------------------------------------------- orders
    Army* army(const std::string& name) {
        for (auto& a : armies) if (a.name == name) return &a;
        return nullptr;
    }
    void raise(const std::string& name, int side, float x, float y, float facing, const std::vector<std::pair<Kind, int>>& who) {
        Army made;
        made.name = name, made.side = side, made.goal = {x, y, 0}, made.facing = facing;
        const int number = int(armies.size());
        armies.push_back(made);
        std::vector<Kind> all;
        for (const auto& [kind, count] : who) all.insert(all.end(), std::size_t(count), kind);
        const int across = std::max(3, int(std::ceil(std::sqrt(float(all.size()) * 2.2f))));
        for (int k = 0; k < int(all.size()); ++k) {
            Person p;
            p.army = number, p.kind = all[std::size_t(k)], p.whim = chance.between(-1, 1), p.stride = chance.between(0, 1);
            const int row = k / across, inRow = std::min(across, int(all.size()) - row * across);
            p.slot = {(float(k % across) - .5f * float(inRow - 1)) * 3.4f + chance.between(-.5f, .5f), -float(row) * 3.6f + chance.between(-.5f, .5f), 0};
            p.at = nearOpen(place(made, p)), p.facing = facing + chance.between(-.15f, .15f);
            p.start(Person::Doing::Stands);
            people.push_back(p);
        }
    }
    void march(Army& a, float x, float y, float facing, bool runs) { a.order = Army::Order::March, a.goal = {x, y, 0}, a.facing = facing, a.runs = runs, a.way = ground.way(x, y); }
    void order(Army& a, Army::Order what) { a.order = what; if (what == Army::Order::Attack || what == Army::Order::Defend) for (auto& p : people) if (&armies[std::size_t(p.army)] == &a) p.moving = false, p.foe = -1, p.look = chance.between(0, .4f), p.nextShot = p.since + chance.between(.2f, 1.2f); }
    void flee(Army& a, float x, float y) { march(a, x, y, a.facing, true), a.order = Army::Order::Flee; }
    void drop(float x, float y, float wide, bool great) { bombs.push_back({{x, y, ground.high(x, y) + (great ? 95.f : 60.f)}, great ? 14.f : 22.f, wide, great}); }
    void shell(float x, float y, float wide) { blow({x, y, ground.high(x, y)}, wide); }
    void burn(float x, float y, float width, float seconds) { clouds.burn({x, y, ground.high(x, y)}, width, seconds); }
    void remove(const Army& a) { for (auto& p : people) if (&armies[std::size_t(p.army)] == &a) p.start(Person::Doing::Away); }

    int living(int side) const {
        int all = 0;
        for (const auto& p : people) all += p.alive() && armies[std::size_t(p.army)].side == side;
        return all;
    }

    // ---------------------------------------------------------------- time
    void tick(double seconds) {
        for (owed += seconds; owed >= StepTime; owed -= StepTime) step();
    }

private:
    using Doing = Person::Doing;

    V place(const Army& a, const Person& p) const {
        const float c = std::cos(a.facing), s = std::sin(a.facing);
        return stood(a.goal.x + p.slot.x * c - p.slot.y * s, a.goal.y + p.slot.x * s + p.slot.y * c);
    }
    V stood(float x, float y) const { return {x, y, ground.high(x, y)}; }
    V nearOpen(V at) const {
        if (ground.open(at.x, at.y)) return at;
        for (float far_ = 1; far_ < 24; far_ += 1)
            for (int k = 0; k < 12; ++k) {
                const float x = at.x + far_ * std::cos(.5236f * float(k)), y = at.y + far_ * std::sin(.5236f * float(k));
                if (ground.open(x, y)) return stood(x, y);
            }
        return at;
    }

    void step() {
        for (std::size_t k = 0; k < people.size(); ++k) act(int(k));
        for (std::size_t k = 0; k < bombs.size();) {
            Bomb& b = bombs[k];
            b.speed += 26 * StepTime, b.at.z -= b.speed * StepTime;
            if (b.at.z > ground.high(b.at.x, b.at.y)) { ++k; continue; }
            const Bomb down = b;
            bombs.erase(bombs.begin() + std::ptrdiff_t(k));
            land(down);
        }
        clouds.tick(StepTime);
    }
    void land(const Bomb& b) {
        const V at = stood(b.at.x, b.at.y);
        if (!b.great) { blow(at, b.wide); return; }
        clouds.nuke(at, b.wide), sounds.push_back({Sound::Nuke, at}), nukes.push_back(at);
        hurl(at, b.wide * .55f);
    }
    void blow(V at, float wide) { clouds.burst(at, wide), sounds.push_back({Sound::Blast, at}), hurl(at, wide * 1.15f); }
    void hurl(V from, float reach) {
        for (auto& p : people) {
            const float x = p.at.x - from.x, y = p.at.y - from.y, far_ = std::sqrt(x * x + y * y);
            if (!p.alive() || far_ > reach) continue;
            const float push = 1.2f - far_ / reach, out = 13 * push / std::max(.8f, far_);
            p.start(Doing::Flies);
            p.speed = {x * out + chance.between(-2, 2), y * out + chance.between(-2, 2), 9 + 13 * push}, p.spin = chance.between(-9, 9), p.whim = chance.between(-1, 1);
        }
    }

    void act(int number) {
        Person& p = people[std::size_t(number)];
        p.since += StepTime, p.kick = std::max(0.f, p.kick - 7 * StepTime);
        switch (p.doing) {
        case Doing::Away: case Doing::Lies: return;
        case Doing::Falls: if (p.since > .6f) p.start(Doing::Lies); return;
        case Doing::Flies: fly(p); return;
        default: break;
        }
        Army& a = armies[std::size_t(p.army)];
        switch (a.order) {
        case Army::Order::Hold: p.start(Doing::Stands); break;
        case Army::Order::Cheer: p.start(Doing::Cheers), sounds.push_back({Sound::Cheer, p.at}); break;
        case Army::Order::March: case Army::Order::Flee: march(p, a); break;
        case Army::Order::Attack: case Army::Order::Defend: fight(number, a.order == Army::Order::Defend); break;
        }
    }

    // ---- on foot
    void march(Person& p, const Army& a) {
        const V to = nearOpen(place(a, p));
        const float left = std::hypot(to.x - p.at.x, to.y - p.at.y);
        if (left < .35f) { p.start(Doing::Stands), turn(p, a.facing + p.whim * .12f, 4); return; }
        float dx, dy;
        a.way.next(p.at.x, p.at.y, dx, dy);
        if (left < 12 || (dx == 0 && dy == 0)) dx = (to.x - p.at.x) / left, dy = (to.y - p.at.y) / left;
        go(p, dx, dy, a.runs, left);
    }
    void go(Person& p, float dx, float dy, bool runs, float left) {
        // Friends keep an arm's length from each other.
        for (const auto& other : people) {
            const float x = p.at.x - other.at.x, y = p.at.y - other.at.y, near_ = x * x + y * y;
            if (&other != &p && other.alive() && near_ < 6.f && near_ > .001f) dx += x / near_ * .45f, dy += y / near_ * .45f;
        }
        const float size = std::hypot(dx, dy);
        if (size < .05f) return;
        turn(p, std::atan2(-dx, dy), runs ? 7.f : 5.f);
        const float pace = std::min(left, tradeOf(p.kind).pace * (runs ? 2.2f : 1.f) * (1 + .06f * p.whim) * StepTime);
        // Where a wall is in the way, along it.
        for (const float aside : {0.f, .5f, -.5f, 1.f, -1.f, 1.6f, -1.6f}) {
            const float c = std::cos(aside), s = std::sin(aside), x = p.at.x + (dx * c - dy * s) / size * pace, y = p.at.y + (dx * s + dy * c) / size * pace;
            if (!ground.open(x, y) && ground.open(p.at.x, p.at.y)) continue;
            p.at = stood(x, y);
            break;
        }
        const float before = p.stride;
        p.stride += pace / ((runs ? figure::Bound : figure::Stride) * Size);
        if (runs && std::floor(before * 2) != std::floor(p.stride * 2)) clouds.footfall(p.at);
        p.start(runs ? Doing::Runs : Doing::Walks);
    }
    static void turn(Person& p, float to, float speed) {
        const float by = std::remainder(to - p.facing, 6.2832f);
        p.facing += std::clamp(by, -speed * StepTime, speed * StepTime);
    }

    // ---- in a fight
    int nearestFoe(const Person& p) const {
        int nearest = -1;
        float least = 1e9f;
        for (std::size_t k = 0; k < people.size(); ++k) {
            const Person& other = people[k];
            if (!other.alive() || armies[std::size_t(other.army)].side == armies[std::size_t(p.army)].side) continue;
            // Not all of them pick the same one.
            const float far_ = std::hypot(other.at.x - p.at.x, other.at.y - p.at.y) * (1 + .25f * std::sin(float(k) * 2.4f + p.whim * 7));
            if (far_ < least) least = far_, nearest = int(k);
        }
        return nearest;
    }
    // Who defends stays where they are and waits for the others to come into reach.
    void fight(int number, bool stays) {
        Person& p = people[std::size_t(number)];
        const Trade& trade = tradeOf(p.kind);
        p.look -= StepTime;
        if (p.look <= 0 || p.foe < 0 || !people[std::size_t(p.foe)].alive()) p.foe = nearestFoe(p), p.look = chance.between(.7f, 1.4f);
        if (p.foe < 0) { p.start(Doing::Stands); return; }
        Person& foe = people[std::size_t(p.foe)];
        const float x = foe.at.x - p.at.x, y = foe.at.y - p.at.y, far_ = std::max(.1f, std::hypot(x, y));

        if (trade.weapon == Weapon::Blade) {
            if (stays && far_ > 14) { p.start(Doing::Stands), turn(p, std::atan2(-x, y), 4); return; }
            if (far_ > trade.reach && p.doing != Doing::Strikes) { go(p, x / far_, y / far_, true, far_); return; }
            turn(p, std::atan2(-x, y), 9);
            if (p.doing != Doing::Strikes) p.start(Doing::Strikes), p.shotsHere = 0;
            if (p.since > .36f && !p.shotsHere) { p.shotsHere = 1; if (far_ < trade.reach * 1.5f && chance.between(0, 1) < trade.aim) fell(foe, p); }
            if (p.since > .85f) p.start(Doing::Stands);
            return;
        }
        if (p.moving) {
            const float left = std::hypot(p.spot.x - p.at.x, p.spot.y - p.at.y);
            if (left > .5f && p.since < 5) { go(p, (p.spot.x - p.at.x) / left, (p.spot.y - p.at.y) / left, true, left); return; }
            p.moving = false, p.shotsHere = 0;
            p.start(p.whim > -.2f && far_ > 9 ? Doing::Kneels : Doing::Aims), p.nextShot = chance.between(.35f, .9f);
        }
        if (stays && p.doing != Doing::Kneels && p.doing != Doing::Aims) p.start(p.slot.y > -2 || p.whim > .3f ? Doing::Kneels : Doing::Aims), p.nextShot = chance.between(.2f, 1.f);
        if (far_ > trade.reach && !stays) { closer(p, x / far_, y / far_, std::min(far_ - trade.reach * .8f, 14.f)); return; }
        if (p.doing != Doing::Kneels) p.start(Doing::Aims);
        turn(p, std::atan2(-x, y), 6);
        p.slope = std::clamp((p.at.z - foe.at.z) / far_, -.6f, .6f);
        if (far_ > trade.reach || p.since < p.nextShot || std::abs(std::remainder(std::atan2(-x, y) - p.facing, 6.2832f)) > .15f) return;
        shoot(p, foe, far_, trade);
        if (!stays && ++p.shotsHere >= 3 + int(p.whim * 1.9f + 1.9f)) closer(p, x / far_, y / far_, chance.between(3.f, 8.f));
    }
    // A short dash forward and to one side.
    void closer(Person& p, float dx, float dy, float by) {
        const float aside = chance.between(-.9f, .9f), c = std::cos(aside), s = std::sin(aside);
        p.spot = nearOpen(stood(p.at.x + (dx * c - dy * s) * by, p.at.y + (dx * s + dy * c) * by));
        p.moving = true, p.start(Doing::Runs);
    }
    void shoot(Person& p, Person& foe, float far_, const Trade& trade) {
        p.kick = 1, p.nextShot = p.since + chance.between(.45f, 1.5f);
        const bool kneels = p.doing == Doing::Kneels, rifle = trade.weapon == Weapon::Rifle;
        const V muzzle = placeOf(p, rifle ? V{0, 62, kneels ? 77.f : 108.f} : V{3, 45, kneels ? 74.f : 105.f});
        const bool hits = chance.between(0, 1) < trade.aim * (1 - .6f * far_ / trade.reach);
        const V aim = foe.at + (hits ? V{0, 0, 3} : V{chance.between(-2.5f, 2.5f), chance.between(-2.5f, 2.5f), chance.between(0, 4)});
        clouds.shot(muzzle, aim), sounds.push_back({p.kind == Kind::Ranger ? Sound::Heavy : p.kind == Kind::Paladin ? Sound::Laser : rifle ? Sound::Rifle : Sound::Pistol, muzzle});
        if (hits) fell(foe, p);
        else if (aim.z - foe.at.z < 1) clouds.strike(stood(aim.x, aim.y));
    }
    void fell(Person& p, const Person& by) {
        const float x = by.at.x - p.at.x, y = by.at.y - p.at.y;
        p.forward = std::cos(std::atan2(-x, y) - p.facing) < 0;        // away from the blow
        p.start(Doing::Falls), p.whim = chance.between(-1, 1);
    }
    void fly(Person& p) {
        p.speed.z -= 34 * StepTime;
        p.at = p.at + p.speed * StepTime;
        const float floor_ = ground.high(p.at.x, p.at.y);
        if (p.at.z <= floor_ && p.speed.z < 0) p.at.z = floor_, p.start(Doing::Lies);
    }

public:
    // A place on somebody's own body, on the map.
    static V placeOf(const Person& p, V own) {
        const float c = std::cos(p.facing), s = std::sin(p.facing);
        return {p.at.x + (own.x * c - own.y * s) * Size, p.at.y + (own.x * s + own.y * c) * Size, p.at.z + own.z * Size};
    }
    // How the whole body is turned, in units of a grown one. Who falls tips over.
    static figure::Rigid standing(const Person& p) {
        const auto turned = figure::around({0, 0, 1}, p.facing);
        if (p.doing == Doing::Flies) return turned * figure::about({0, 0, 60}, figure::around({1, 0, 0}, p.since * p.spin));
        if (p.doing == Doing::Falls || p.doing == Doing::Lies) {
            const float over = p.doing == Doing::Falls ? 1.5f * std::min(1.f, p.since * p.since * 3.4f) : 1.5f;
            return turned * figure::shift({0, 0, 9}) * figure::about({0, 0, 9}, figure::around({1, 0, 0}, p.forward ? -over : over));
        }
        return turned;
    }
    static figure::Stance stance(const Person& p) {
        const Weapon weapon = tradeOf(p.kind).weapon;
        const bool rifle = weapon == Weapon::Rifle;
        const float breath = std::sin(p.since * 2 + p.whim * 9);

        switch (p.doing) {
        case Doing::Walks: return figure::walking(p.stride, rifle);
        case Doing::Runs: return figure::running(p.stride, rifle);
        case Doing::Aims: return figure::mixed(figure::running(p.stride, rifle), figure::aiming(rifle, p.kick, p.slope, breath), std::min(1.f, p.since * 6));
        case Doing::Kneels: return figure::mixed(figure::running(p.stride, rifle), figure::kneeling(rifle, p.kick, p.slope, breath), std::min(1.f, p.since * 5));
        case Doing::Strikes: return figure::striking(std::min(1.f, p.since / .85f));
        case Doing::Cheers: return figure::cheering(p.since + p.whim, rifle);
        case Doing::Falls: case Doing::Flies: return figure::mixed(figure::aiming(rifle, 0), figure::limp(1, p.whim), std::min(1.f, p.since * 4));
        case Doing::Lies: return figure::limp(1, p.whim);
        default: return waiting(p, rifle, breath);
        }
    }
    // At ease, the gun across the chest, looking about.
    static figure::Stance waiting(const Person& p, bool rifle, float breath) {
        figure::Stance s;
        s.hips = {1.5f * p.whim, 0, -1.5f + .25f * breath}, s.turn = -.12f * p.whim, s.look = .5f * std::sin(p.since * .45f + p.whim * 11);
        s.twoHanded = rifle;
        if (rifle) s.gunAt = {13, 12, 80 + .5f * breath}, s.gunWay = {-.72f, .42f, .35f}, s.gunUp = {0, 0, 1};
        return s;
    }
};
}
