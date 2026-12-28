// The fight in the Conflict Resolution Room, in the flat game. The rules are in fight.hpp; here they get bodies, a picture and keys.
// A script can do all of it through the player's "*FCRingAsk": fight <a> <b>, stop, type <0|1> <run>, hold <0|1> <keys> <seconds>,
// rival <0|1> <0|1>, health <0|1> <number>, end <0|1> (that one wins at once), word <BAM>, bell, everybody (all four speak for the player). "*FCRing" is 1 while somebody fights.
#include "endings.hpp"
#include "hands.hpp"
#include "seat.hpp"
#include <memory>
#include <sstream>

namespace {
using namespace ring;
using script::log;

struct Calls { Script *menu, *inWorld, *here, *asked, *says; } calls{};
Hands hands;
People people;
View view;
Board board;
Models models;
Words words;
Seat seat;

double seconds() {
    static const LARGE_INTEGER every = [] { LARGE_INTEGER f; QueryPerformanceFrequency(&f); return f; }();
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    return double(now.QuadPart) / double(every.QuadPart);
}

void compileCalls() {
    using script::compile;
    calls.menu = script::scripts->expression("MenuMode");
    calls.inWorld = compile("in the world", "begin function {}\nif MenuMode 1013 || MenuMode 1007\nreturn\nendif\nif eval player.GetParentCell\nSetFunctionValue 1\nendif\nend");
    calls.here = compile("here", "ref rRoom\nbegin function {}\nlet rRoom := BuildRef (GetModIndex \"FCRing.esp\") 2048\nif player.GetParentCell == rRoom\nSetFunctionValue 1\nendif\nend");
    calls.asked = compile("asked", "begin function {}\nSetFunctionValue (player.AuxVarGetStr \"*FCRingAsk\")\nplayer.AuxVarErase \"*FCRingAsk\"\nend");
    calls.says = compile("says", "int iOn\nbegin function {iOn}\nplayer.AuxVarSetFlt \"*FCRing\" iOn\nend");
    board.compile(), hands.compile(), people.compile(), view.compile(), seat.compile();
}

// One fight from its first round to its end.
struct Bout {
    Match match;
    std::array<Typed, 2> typed;
    std::array<std::unique_ptr<Rival>, 2> rivals;                    // whoever has none is played at the keys
    std::array<std::vector<const Move*>, 2> blows;                   // everything one of them has landed, for the Apology
    std::unique_ptr<Ending> ending;

    std::array<const Character*, 2> are;

    Bout(const Character& a, const Character& b) : match(a.person, b.person), are{&a, &b} { rivals[1] = std::make_unique<Rival>(GetTickCount()); }
    Pad padOf(int who, float passed) {
        const std::size_t k = std::size_t(who);
        if (typed[k].busy()) return typed[k].now(match.two[k].side, passed);
        return rivals[k] ? rivals[k]->play(match, who, passed) : hands.now();
    }
};
std::unique_ptr<Bout> bout;

void end(bool samePlace) {
    if (!bout) return;
    seat.forget(), bout.reset(), words.leave(), people.leave(), board.end(), models.leave(), view.end(samePlace);
    script::number(calls.says, 0);
    log("The fight is over, and everything is as it was.");
}

void begin(int first, int second) {
    const auto known = [](int who) { return who >= 0 && who < int(characters().size()); };
    if (bout || !script::number(calls.here) || !known(first) || !known(second) || first == second) return;
    if (!people.come(first, second) || !view.begin()) { people.forget(); return; }
    models.enter(player());
    bout = std::make_unique<Bout>(characters()[std::size_t(first)], characters()[std::size_t(second)]);
    board.begin(bout->match);
    script::number(calls.says, 1);
    log("A fight begins.");
}

std::unique_ptr<Ending> endingOf(const Match& match) {
    const Stage stage{people, board, models, view, words};
    const std::size_t who = std::size_t(match.winner);
    const Character &won = *bout->are[who], &lost = *bout->are[1 - who];
    switch (match.finish) {
    case Finish::Childhood: return std::make_unique<Childhood>(stage, match.winner, won, lost);
    case Finish::Apology: return std::make_unique<Apology>(stage, match.winner, won, lost, bout->blows[who]);
    case Finish::Brutal:
        switch (&won - characters().data()) {
        case 0: return std::make_unique<Verdict>(stage, match.winner, won, lost);
        case 1: return std::make_unique<Butchery>(stage, match.winner, won, lost);
        case 2: return std::make_unique<HotWater>(stage, match.winner, won, lost);
        default: return std::make_unique<ClaimClosed>(stage, match.winner, won, lost);
        }
    default: return nullptr;
    }
}

void obey(const std::string& wish) {
    std::istringstream said(wish);
    std::string what;
    said >> what;
    if (what == "word" && bout) {
        std::string word;
        said >> word, words.say(models, word.c_str(), 0);
        return;
    }
    if (what == "fight") {
        int a = 0, b = 1;
        said >> a >> b;
        begin(a, b);
    } else if (what == "stop") end(true);
    else if (what == "everybody") seat.openEverybody();
    else if (what == "bell" && !bout) seat.ring(board);
    if (!bout) return;
    std::size_t who = 0;
    said >> who;
    if (who > 1) return;
    std::string keys;
    float number = 0;
    if (what == "type") said >> keys, bout->typed[who].type(keys);
    else if (what == "hold") said >> keys >> number, bout->typed[who].hold(keys, number);
    else if (what == "rival") said >> number, bout->rivals[who] = number ? std::make_unique<Rival>(GetTickCount()) : nullptr;
    else if (what == "end") bout->match.two[who].wins = Match::RoundsToWin - 1, bout->match.two[1 - who].health = 1;
    else if (what == "health") said >> number, bout->match.two[who].health = number;
}

void tell() {
    static const char* const Names[] = {"round", "fight", "swing", "hit", "guarded", "big", "fall", "round won", "even", "conclude", "ending", "over"};
    const Match& m = bout->match;
    for (const Event& e : m.events)
        log("%8.2f %-9s who %d %-16s %d   at %.0f %.0f health %.0f %.0f", seconds(), Names[e.kind], e.who, e.move ? e.move->name : "", e.count, m.two[0].at, m.two[1].at, m.two[0].health, m.two[1].health);
}

void frame() {
    static double last = seconds();
    const double now = seconds();
    const float passed = std::min(float(now - last), .1f);
    last = now;
    if (!script::number(calls.inWorld)) return;
    if (bout && !script::number(calls.here)) { end(false); return; }
    if (script::number(calls.menu)) { end(true); return; }
    const std::string wish = script::text(calls.asked);
    if (!wish.empty()) obey(wish);
    Seat::Matter matter{};
    if (!bout && seat.decided(matter)) begin(matter.speaker, matter.rival);
    if (!bout) return;
    Match& match = bout->match;
    match.pass(passed, {bout->padOf(0, passed), bout->padOf(1, passed)});
    for (const Event& e : match.events) {
        board.hear(match, e);
        if (e.kind == Event::Hit) bout->blows[std::size_t(e.who)].push_back(e.move);
        if (e.kind == Event::Ending) bout->ending = endingOf(match);
        if (e.kind == Event::Big) words.say(models, e.move->word, match.two[std::size_t(1 - e.who)].at);
    }
    words.pass(passed);
    tell(), match.events.clear(), board.pass(match, passed);
    people.show(match);
    if (bout->ending) bout->ending->pass(match, passed);
    else view.follow(match.two[0].at, match.two[1].at, passed);
    if (match.phase != Match::Phase::Over) return;
    const int winner = match.winner;
    const Seat before = seat;                                        // the end of the fight forgets it
    end(true), seat = before, seat.settle(winner);
}

bool worn = false;
void __cdecl heard(Message* message) {
    if (worn) return;
    switch (message->type) {
    case DeferredInit:
        worn = GetModuleHandleW(L"TTWVR.dll") != nullptr;
        if (worn) log("In a headset: not yet.");
        else compileCalls(), log("Ready.");
        break;
    case PreLoadGame: case ExitMenu: end(true); break;
    case PostLoadGame: view.end(true); break;                        // a save made in the middle of a fight
    case ExitGame: case ExitGameConsole: bout.release(); break;       // the game has taken its scene apart already
    case MainLoop: frame(); break;
    default: break;
    }
}
}

extern "C" bool __cdecl NVSEPlugin_Query(const NVSE* nvse, PluginInfo* info) {
    info->infoVersion = 1, info->name = "FCRing", info->version = 1;
    return !nvse->isEditor && nvse->runtime == 0x040020D0 && nvse->version >= 6;
}
extern "C" bool __cdecl NVSEPlugin_Load(const NVSE* nvse) {
    script::logfile = _fsopen((std::string(nvse->runtimeDirectory()) + "FCRing.log").c_str(), "w", _SH_DENYNO);
    script::scripts = static_cast<Scripts*>(nvse->queryInterface(6));
    const auto messages = static_cast<Messaging*>(nvse->queryInterface(2));
    return script::scripts && messages && messages->listen(nvse->getPluginHandle(), "NVSE", heard);
}
