// The two bodies on the line. They have no will of their own: every frame puts them where the rules say, and whatever the rules begin
// sets off one of the game's own movements.
#pragma once
#include "fight.hpp"
#include "view.hpp"
#include "../map-world/stage/native.hpp"

namespace ring {
class People {
    static constexpr int FirstPerson = 0x860, FirstAct = 0x880;
    static constexpr float Floor = 1;
    struct Body { Form* form = nullptr; unsigned begun = 0; int hits = 0; float sunk = 0; scene::Vec home; float turned = 0; };
    std::array<Body, 2> two;
    Script *find = nullptr, *ready = nullptr, *rest = nullptr, *put = nullptr, *back = nullptr, *idle = nullptr, *lamps = nullptr;

    void play(Form* who, Act what) const { script::number(idle, who, script::form(find, FirstAct + int(what))); }

    static Act looks(const Fighter& f, int hits) {
        switch (f.doing) {
        case Doing::Forward: return Act::Forward;
        case Doing::Back: return Act::Backward;
        case Doing::Ducks: return Act::Ducked;
        case Doing::Jumps: return Act::InTheAir;
        case Doing::Strikes: return f.move->motion;
        case Doing::Guards: return f.ducking ? Act::Ducked : Act::Guard;
        case Doing::Blocks: return Act::Blocked;
        case Doing::Hurt: return f.by && f.by->height != Height::High ? Act::HitBelly : hits % 2 ? Act::HitHead : Act::HitJaw;
        case Doing::Frozen: return Act::Frozen;
        case Doing::Falls: case Doing::Beaten: return Act::Falls;
        case Doing::Rises: return Act::Rises;
        case Doing::Dazed: return Act::Sways;
        case Doing::Wins: return Act::Cheers;
        default: return Act::Stance;
        }
    }

public:
    void compile() {
        find = script::compile("find", "int iNumber\nbegin function {iNumber}\nSetFunctionValue (BuildRef (GetModIndex \"FCRing.esp\") iNumber)\nend");
        ready = script::compile("ready", "ref rWho\nbegin function {rWho}\nrWho.Enable\nrWho.SetGhost 1\nrWho.SetRestrained 1\nrWho.SetWeaponOut 1\nend");
        rest = script::compile("rest", "ref rWho\nbegin function {rWho}\nrWho.SetWeaponOut 0\nrWho.SetRestrained 0\nrWho.SetGhost 0\nend");
        put = script::compile("put", "ref rWho\nfloat fX\nfloat fZ\nfloat fTurn\nbegin function {rWho, fX, fZ, fTurn}\nrWho.SetPosEx fX 0 fZ\nrWho.SetAngle Z fTurn\nend");
        back = script::compile("back", "ref rWho\nfloat fX\nfloat fY\nfloat fZ\nfloat fTurn\nbegin function {rWho, fX, fY, fZ, fTurn}\nrWho.SetPosEx fX fY fZ\nrWho.SetAngle Z fTurn\nend");
        lamps = script::compile("lamps", "int iOn\nint iLamp\nref rLamp\nbegin function {iOn}\nlet iLamp := 0\nwhile iLamp < 6\nlet rLamp := BuildRef (GetModIndex \"FCRing.esp\") (2096 + iLamp)\nif iOn\nrLamp.Enable 0\nelse\nrLamp.Disable 0\nendif\nlet iLamp := iLamp + 1\nloop\nend");
        idle = script::compile("act", "ref rWho\nref rAct\nbegin function {rWho, rAct}\nrWho.PlayIdleEx rAct\nend");
    }
    bool come(int first, int second) {
        two = {};
        two[0].form = script::form(find, FirstPerson + first);
        two[1].form = script::form(find, FirstPerson + second);
        for (const Body& body : two) if (!body.form) return false;
        for (Body& body : two) {
            body.home = scene::field<scene::Vec>(body.form, 0x30);
            body.turned = scene::field<float>(body.form, 0x2C) * 57.29578f;
            script::number(ready, body.form);
        }
        return true;
    }
    void show(const Match& match) {
        for (std::size_t k = 0; k < 2; ++k) {
            const Fighter& f = match.two[k];
            script::number(put, two[k].form, bits(f.at), bits(Floor + f.high - two[k].sunk), bits(f.side > 0 ? 90.f : 270.f));
            if (two[k].begun == f.begun) continue;
            two[k].begun = f.begun;
            if (f.doing == Doing::Hurt) ++two[k].hits;
            play(two[k].form, looks(f, two[k].hits));
        }
    }
    // A body only knows the lamps that went on since it came to a place, so the tubes over the line flicker once when a fight begins.
    void lampsGo(bool on) const { script::number(lamps, int(on)); }
    Form* form(int who) const { return two[std::size_t(who)].form; }
    void act(int who, Act what) const { play(two[std::size_t(who)].form, what); }
    void sink(int who, float depth) { two[std::size_t(who)].sunk = depth; }          // into the floor, as if cut off from below
    void hide(int who, bool hidden) const { stage::native::hide(scene::root(two[std::size_t(who)].form), hidden); }
    void leave() {
        for (Body& body : two) {
            if (!body.form) continue;
            stage::native::hide(scene::root(body.form), false);
            script::number(rest, body.form);
            play(body.form, Act::Calm);                          // what goes on for ever only ends when something else begins
            script::number(back, body.form, bits(body.home.x), bits(body.home.y), bits(body.home.z), bits(body.turned));
        }
        forget();
    }
    void forget() { two = {}; }
};
}
