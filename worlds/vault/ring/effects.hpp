// What one sees of the blows and of the special moves: how somebody goes and comes back, steam, cold and ice, a shot, sweat and dust. The rules know
// nothing of it.
#pragma once
#include "people.hpp"
#include "puffs.hpp"
#include "voices.hpp"

namespace ring {
class Effects {
    static constexpr int Frost = 0x8F0, Shimmer = 0x07EA60;                  // what a body can wear: ours, and one of the game's
    static constexpr float Chest = 84, Aimed = 100, Trail = 26, Before = -24;       // how high the cold and a bullet fly, how far apart puffs behind something are, and how far before the bodies all of it is
    static constexpr float LandsOnBack = .56f;                              // seconds after somebody begins to fall

    struct Ice { void* node = nullptr; float grown = 0; bool melts = false; };
    std::array<void*, 2> held{};                        // what somebody took out for one move
    std::array<Ice, 2> ice;
    std::array<float, 2> puffed{}, fallen{};            // where the last puff of each one was, and how far their fall had come
    std::vector<void*> streaks;                         // the light behind each bullet
    Script *coat = nullptr, *bare = nullptr;
    float tilts = 0;

    void wear(Form* who, int ours, int games, float time) const { script::number(coat, who, ours, games, bits(time)); }
    void strip(Form* who, int ours, int games) const { script::number(bare, who, ours, games); }

    // The bottle from the cold store, or the revolver from the false bottom: in the hand from when the arm is up until it goes down again.
    void takeOut(Models& models, const People& people, const Match& match, std::size_t k) {
        const Fighter& f = match.two[k];
        const bool needs = f.doing == Doing::Strikes && f.move->trick == Trick::Sends && f.clock > .42f && f.clock < f.move->over - .22f;
        if (needs == (held[k] != nullptr)) return;
        if (!needs) { Models::drop(held[k]); return; }
        void* const hand = scene::find(scene::root(people.form(int(k))), "Weapon");
        if (!hand) return;
        held[k] = models.hang(f.move->freezes ? "Clutter\\FireExtinguisher\\FireExtinguisher01.nif" : "Weapons\\1HandPistol\\32SnubNose.nif");
        if (!held[k]) return;
        native::everything(held[k], [](void* node) { native::withoutBody(node); });
        scene::moveParent(held[k], hand);
        scene::local(held[k]) = still();
    }
    void grow(std::size_t k, float at, float passed) {
        Ice& i = ice[k];
        if (!i.node) return;
        i.grown = i.melts ? i.grown - passed / .22f : std::min(1.f, i.grown + passed / .13f);
        if (i.grown <= 0) { Models::drop(i.node); return; }
        Transform t = still();
        t.scale = .5f + .9f * i.grown;
        t.p = {at, 0, 1 - 26 * (1 - i.grown)};
        scene::setWorld(i.node, t);
    }
    // A blow that lands: light where it meets the other one, and what it knocks out of them.
    void strike(Models& models, View& view, const Match& match, const Event& e, bool guarded) {
        const Fighter &mine = match.two[std::size_t(e.who)], &other = match.two[std::size_t(1 - e.who)];
        const Move& m = *e.move;
        const float side = mine.at < other.at ? 1.f : -1.f, high = other.high + (guarded ? 104 : m.height == Height::High ? 112 : m.height == Height::Middle ? 86 : 34);
        const Vec at{other.at - side * (guarded ? 26 : 12), Before, high};
        tilts += 2.4f;                                  // no two alike
        if (guarded) { puffs.burst(models, Puff::Guarded, at, 26, .22f, tilts), puffs.fling(models, Crumb::Sweat, at, 5, {-60 * side, -40, 20}, {40 * side, 30, 120}, 1.4f); return; }
        const float heavy = std::clamp(m.damage / 14 + (m.big ? .6f : 0), .3f, 1.6f);
        puffs.burst(models, Puff::Star, at, 24 + 34 * heavy, .20f + .10f * heavy, tilts);
        puffs.fling(models, Crumb::Sweat, at, int(6 + 14 * heavy), {40 * side, -90, -20}, {(150 + 170 * heavy) * side, 60, 130 + 120 * heavy}, 1.3f + .7f * heavy);
        if (!m.big) return;
        puffs.fling(models, Crumb::Blood, at, 16, {60 * side, -80, 20}, {330 * side, 50, 260}, 2.2f);
        view.shake(4.5f);
        puffs.burst(models, Puff::Smoke, at, 58, .55f, tilts, {50 * side, 0, 16});
    }

public:
    Puffs puffs;

    void compile() {
        const auto coated = [](const char* what) { return std::string("ref rWho\nint iOurs\nint iGame\nfloat fTime\nref rCoat\nbegin function {rWho, iOurs, iGame") + what; };
        const std::string choose = "}\nif iOurs\nlet rCoat := BuildRef (GetModIndex \"FCRing.esp\") iOurs\nelse\nlet rCoat := BuildRef 0 iGame\nendif\n";
        coat = script::compile("coat", (coated(", fTime") + choose + "rWho.PlayMagicShaderVisuals rCoat fTime\nend").c_str());
        bare = script::compile("bare", (coated("") + choose + "rWho.StopMagicShaderVisuals rCoat\nend").c_str());
    }
    void hear(const Match& match, const Event& e, const People& people, Models& models, const Voices& voices, View& view) {
        const std::size_t k = std::size_t(e.who);
        const Fighter& f = match.two[k];
        const float side = float(f.side);
        switch (e.kind) {
        case Event::Swing:
            if (e.move->trick == Trick::Vanishes) {
                wear(people.form(e.who), 0, Shimmer, .5f);
                voices.play("vanish");
            }
            if (e.move->trick == Trick::Rides) {
                voices.play("steam");
                puffs.burst(models, Puff::Steam, {f.at - 24 * side, Before, 44}, 70, .8f, 0, {-30 * side, 0, 14});
            }
            break;
        case Event::Vanishes:
            puffs.burst(models, Puff::Smoke, {f.at, Before, 62}, 92, .75f);
            puffs.burst(models, Puff::Star, {f.at, Before, 70}, 40, .25f);
            people.hide(e.who, true);
            puffs.fling(models, Crumb::Spark, {f.at, Before, 66}, 18, {-170, -60, 0}, {170, 40, 240}, 1.8f);
            break;
        case Event::Returns:
            people.hide(e.who, false);
            wear(people.form(e.who), 0, Shimmer, .3f);
            voices.play("return");
            puffs.burst(models, Puff::Smoke, {f.at, 26, 60}, 92, .75f);
            puffs.fling(models, Crumb::Spark, {f.at, Before, 60}, 14, {-150, -60, 0}, {150, 40, 220}, 1.8f);
            break;
        case Event::Rides:
            puffs.burst(models, Puff::Steam, {f.at - 40 * side, Before, 62}, 96, .9f, 0, {-60 * side, 0, 10});
            puffed[k] = f.at;
            view.shake(2);
            break;
        case Event::Sends:
            puffed[k] = f.at + side * 46;
            if (e.move->freezes) { voices.play("cold"), puffs.burst(models, Puff::Cold, {puffed[k], Before, Chest}, 48, .5f); break; }
            voices.play("shot");
            view.shake(3);
            streaks.push_back(models.hang("FCRing\\Tracer.nif"));
            puffs.burst(models, Puff::Muzzle, {f.at + side * 92, Before, Aimed}, 46, .20f, side > 0 ? 0 : Pi);
            puffs.burst(models, Puff::Smoke, {f.at + side * 62, Before, Aimed + 6}, 34, .9f, 0, {14 * side, 0, 24});
            break;
        case Event::Hit:
            strike(models, view, match, e, false);
            break;
        case Event::Guarded:
            strike(models, view, match, e, true);
            break;
        case Event::Freezes:
            Models::drop(ice[k].node);
            ice[k] = {models.hang("FCRing\\Ice.nif")};
            puffs.burst(models, Puff::Cold, {f.at, 24, 62}, 100, .9f);
            puffs.fling(models, Crumb::Chip, {f.at, Before, 70}, 22, {-150, -90, 30}, {150, 30, 240}, 2.2f);
            voices.play("freeze");
            wear(people.form(e.who), Frost, 0, f.lasts);
            break;
        case Event::Thaws:
            ice[k].melts = true;
            voices.play("thaw");
            puffs.fling(models, Crumb::Chip, {f.at, Before, 60}, 30, {-210, -90, 0}, {210, 40, 250}, 2.6f);
            puffs.burst(models, Puff::Cold, {f.at, Before, 34}, 60, .6f);
            break;
        default: break;
        }
    }
    void pass(const Match& match, const People& people, Models& models, View& view, const Voices& voices, float passed) {
        puffs.pass(passed);
        for (std::size_t k = 0; k < 2; ++k) {
            const Fighter& f = match.two[k];
            takeOut(models, people, match, k);
            grow(k, f.at, passed);
            const bool rides = f.doing == Doing::Strikes && f.move->trick == Trick::Rides && f.clock > f.move->starts && f.clock < f.move->lands;
            if (rides && std::abs(f.at - puffed[k]) > Trail) {
                puffed[k] = f.at;
                puffs.burst(models, Puff::Steam, {f.at - 30 * float(f.side), Before, 50}, 62, .7f, 0, {-40 * float(f.side), 0, 20});
            }
            const float falls = f.doing == Doing::Falls || f.doing == Doing::Beaten ? f.clock : 0;
            if (fallen[k] < LandsOnBack && falls >= LandsOnBack) {
                puffs.burst(models, Puff::Dust, {f.at - 34 * float(f.side), Before, 78}, 88, .85f);
                view.shake(3);
                voices.play("fall");
            }
            fallen[k] = falls;
        }
        std::size_t flying = 0;
        for (const Shot& shot : match.shots) {
            if (shot.move->freezes) {
                float& last = puffed[std::size_t(shot.who)];
                if (std::abs(shot.at - last) > Trail) {
                    last = shot.at;
                    puffs.burst(models, Puff::Cold, {shot.at, Before, Chest}, 46, .55f, last);
                }
            } else if (flying < streaks.size() && streaks[flying]) {
                Transform t = still();
                turn(t, {0, 0, 1}, shot.side > 0 ? 0 : Pi);
                t.p = {shot.at, 0, Aimed};
                scene::setWorld(streaks[flying++], t);
            }
        }
        for (; streaks.size() > flying; streaks.pop_back()) Models::drop(streaks.back());
    }
    void leave(const People& people) {
        for (std::size_t k = 0; k < 2; ++k) {
            Models::drop(held[k]);
            Models::drop(ice[k].node);
            ice[k] = {};
            fallen[k] = 0;
            if (Form* const who = people.form(int(k))) {
                strip(who, Frost, 0);
                strip(who, 0, Shimmer);
            }
        }
        for (void*& streak : streaks) Models::drop(streak);
        streaks.clear();
        puffs.leave();
    }
};
}
