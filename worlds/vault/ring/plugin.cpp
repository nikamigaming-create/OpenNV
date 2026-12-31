// The fight in the Conflict Resolution Room, in the flat game. The rules are in fight.hpp; here they get bodies, a picture and keys.
// A script can do all of it through the player's "*FCRingAsk": fight <a> <b> (and 2 for two people at the keys), stop, type <0|1> <run>, hold <0|1> <keys> <seconds>,
// skip (the introduction), rival <0|1> <0|1>, health <0|1> <number>, end <0|1> (that one wins at once), word <BAM>, bell, answer <its first words>, everybody (all four speak for the player). "*FCRing" is 1 while somebody fights.
#include "caller.hpp"
#include "effects.hpp"
#include "endings.hpp"
#include "hands.hpp"
#include "introduction.hpp"
#include "seat.hpp"
#include <memory>
#include <sstream>

namespace {
using namespace ring;
using script::log;

struct Calls { Script *menu, *inWorld, *here, *asked, *says, *sound, *gameSound, *hush; } calls{};
Hands hands;
People people;
View view;
Board board;
Models models;
Words words;
Effects effects;
Seat seat;
Voices voices;
Caller caller;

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
    const std::string ours = "ref rSound\nbegin function {iNumber}\nlet rSound := BuildRef (GetModIndex \"FCRing.esp\") iNumber\n";
    calls.sound = compile("sound", ("int iNumber\n" + ours + "player.PlaySound rSound\nend").c_str());
    calls.hush = compile("hush", ("int iNumber\n" + ours + "player.StopSound rSound\nend").c_str());
    calls.gameSound = compile("the game's sound", "int iNumber\nref rSound\nbegin function {iNumber}\nlet rSound := BuildRef 0 iNumber\nplayer.PlaySound rSound\nend");
    voices.speaker = [](int number, bool begins) {
        constexpr int First = 0x900;                                     // where ring.py keeps them
        script::number(begins ? calls.sound : calls.hush, First + number);
        if (Sounds[number].lasts > 0) log("%8.2f %s %s", seconds(), begins ? "says" : "breaks off", Sounds[number].name);
    };
    voices.tells = [](const std::string& what) { log("%s", what.c_str()); };
    hands.compile();
    people.compile();
    effects.compile();
    view.compile();
    seat.compile(models);
}

// One fight from its first round to its end.
struct Bout {
    Match match;
    std::array<Typed, 2> typed;
    std::array<std::unique_ptr<Rival>, 2> rivals;                    // whoever has none is played at the keys
    std::array<std::vector<const Move*>, 2> blows;                   // everything one of them has landed, for the Apology
    std::unique_ptr<Introduction> introduction;
    std::unique_ptr<Ending> ending;

    std::array<const Character*, 2> are;
    bool together;                                                   // two people at one PC
    int pictures = 0;                                                // since the two stand there

    Bout(const Character& a, const Character& b, bool together_) : match(a.person, b.person), are{&a, &b}, together(together_) { if (!together) rivals[1] = std::make_unique<Rival>(GetTickCount()); }
    Pad padOf(int who, float passed) {
        const std::size_t k = std::size_t(who);
        if (typed[k].busy()) return typed[k].now(match.two[k].side, passed);
        return rivals[k] ? rivals[k]->play(match, who, passed) : together ? hands.ofTwo()[k] : hands.now();
    }
};
std::unique_ptr<Bout> bout;
Stage stage() { return {people, board, models, view, words, effects.puffs, voices}; }
void gameSound(int number) { script::number(calls.gameSound, number); }

void endTheFight() {
    people.lampsGo(true);
    voices.hush();
    seat.forget();
    bout.reset();
    words.leave();
    effects.leave(people);
    people.leave();
    board.end();
    models.leave();
    script::number(calls.says, 0);
}

void end(bool samePlace) {
    if (!bout && !seat.asks()) return;
    if (bout) endTheFight();
    else seat.forget(), models.leave();
    view.end(samePlace);
    log("Everything is as it was.");
}

void begin(int first, int second, bool together) {
    const auto known = [](int who) { return who >= 0 && who < int(characters().size()); };
    if (bout || !script::number(calls.here) || !known(first) || !known(second) || first == second) return;
    if (!people.come(first, second) || !view.begin()) { people.forget(); return; }
    if (!models.above) models.enter(player());
    bout = std::make_unique<Bout>(characters()[std::size_t(first)], characters()[std::size_t(second)], together);
    board.begin(models, words);
    caller.begin(*bout->are[0], *bout->are[1]);
    bout->introduction = std::make_unique<Introduction>(stage(), *bout->are[0], *bout->are[1]);
    script::number(calls.says, 1);
    log("A fight begins.");
}

std::unique_ptr<Ending> endingOf(const Match& match) {
    const std::size_t who = std::size_t(match.winner);
    const Character &won = *bout->are[who], &lost = *bout->are[1 - who];
    switch (match.finish) {
    case Finish::Childhood: return std::make_unique<Childhood>(stage(), match.winner, won, lost);
    case Finish::Apology: return std::make_unique<Apology>(stage(), match.winner, won, lost, bout->blows[who]);
    case Finish::Brutal:
        switch (&won - characters().data()) {
        case 0: return std::make_unique<Verdict>(stage(), match.winner, won, lost);
        case 1: return std::make_unique<Butchery>(stage(), match.winner, won, lost);
        case 2: return std::make_unique<HotWater>(stage(), match.winner, won, lost);
        default: return std::make_unique<ClaimClosed>(stage(), match.winner, won, lost);
        }
    default: return nullptr;
    }
}

void leaveTheTerminal() { models.leave(), view.end(true); }
void ring() {
    if (bout || seat.asks() || !script::number(calls.here) || !camera()) return;
    voices.play("chime");
    view.hold();
    models.enter(player());
    seat.ring();
}
// Whoever rang the bell is asked, and answers with the keys of the fight.
void ask() {
    Seat::Matter matter{};
    if (seat.decided(matter, View::asItIs(), hands.now(), gameSound)) begin(matter.speaker, matter.rival, matter.together);
    if (!bout && !seat.asks()) leaveTheTerminal();
}

void obey(const std::string& wish) {
    std::istringstream said(wish);
    std::string what;
    said >> what;
    if (what == "word" && bout) {
        std::string word;
        std::getline(said >> std::ws, word);
        words.say(models, word, 0);
        return;
    }
    if (what == "fight") {
        int a = 0, b = 1, people_ = 1;
        said >> a >> b >> people_;
        begin(a, b, people_ == 2);
    } else if (what == "stop") end(true);
    else if (what == "everybody") seat.openEverybody();
    else if (what == "bell") ring();
    else if (what == "answer" && seat.asks()) {
        std::string words_;
        Seat::Matter matter{};
        std::getline(said >> std::ws, words_);
        if (seat.answer(words_, matter)) begin(matter.speaker, matter.rival, matter.together);
        if (!bout && !seat.asks()) leaveTheTerminal();
    }
    if (!bout) return;
    if (what == "skip" && bout->introduction) bout->introduction->skip();
    std::size_t who = 0;
    said >> who;
    if (who > 1) return;
    std::string keys;
    float number = 0;
    if (what == "type") {
        said >> keys;
        bout->typed[who].type(keys);
    }
    else if (what == "hold") {
        said >> keys >> number;
        bout->typed[who].hold(keys, number);
    }
    else if (what == "rival") {
        said >> number;
        bout->rivals[who] = number ? std::make_unique<Rival>(GetTickCount()) : nullptr;
    }
    else if (what == "end") {
        bout->match.two[who].wins = Match::RoundsToWin - 1;
        bout->match.two[1 - who].health = 1;
    }
    else if (what == "health") {
        said >> number;
        bout->match.two[who].health = number;
    }
}

void tell() {
    static const char* const Names[] = {"round", "fight", "swing", "hit", "guarded", "big", "fall", "round won", "even", "conclude", "ending", "over", "vanishes", "returns", "rides", "sends", "freezes", "thaws"};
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
    const bool here = script::number(calls.here) != 0;
    if (here) seat.hangTheBell();
    if (bout && !here) { end(false); return; }
    if (script::number(calls.menu)) { end(true); return; }
    const std::string wish = script::text(calls.asked);
    if (!wish.empty()) obey(wish);
    if (!bout && seat.asks()) ask();
    if (!bout) return;
    if (++bout->pictures == 3) people.lampsGo(false);
    if (bout->pictures == 6) {
        people.lampsGo(true);
        gameSound(0x152D87);
    }
    Match& match = bout->match;
    if (bout->introduction && !bout->introduction->pass(match, hands.now(), passed)) bout->introduction.reset();
    const bool introduces = bout->introduction != nullptr;
    if (!introduces) match.pass(passed, {bout->padOf(0, passed), bout->padOf(1, passed)});
    for (const Event& e : match.events) {
        board.hear(match, e);
        caller.hear(voices, match, e);
        effects.hear(match, e, people, models, voices, view);
        if (e.kind == Event::Hit) bout->blows[std::size_t(e.who)].push_back(e.move);
        if (e.kind == Event::Ending) bout->ending = endingOf(match);
        if (e.kind == Event::Big) words.say(models, e.move->word, std::clamp(match.two[std::size_t(1 - e.who)].at, -140.f, 140.f));
    }
    words.pass(passed);
    tell();
    match.events.clear();
    people.show(match);
    effects.pass(match, people, models, view, voices, passed);
    caller.pass(voices, match);
    if (bout->ending) bout->ending->pass(match, passed);
    else if (!introduces) view.follow(match.two[0].at, match.two[1].at, passed);
    voices.pass(passed);
    board.pass(match, view.lens(), passed);
    words.passSign(view.lens(), passed);
    if (match.phase != Match::Phase::Over) return;
    const int winner = match.winner;
    const bool bet = seat.bet();                                     // the end of the fight forgets it
    if (!bet) { end(true); return; }
    endTheFight();
    view.stepBack();
    models.enter(player());
    seat.settle(winner);
}

bool worn = false;
void __cdecl heard(Message* message) {
    if (worn) return;
    switch (message->type) {
    case DeferredInit:
        worn = GetModuleHandleW(L"TTWVR.dll") != nullptr;
        if (worn) log("In a headset: not yet.");
        else {
            compileCalls();
            log("Ready.");
        }
        break;
    case PreLoadGame: case ExitMenu:
        end(true);
        break;
    case PostLoadGame:
        // a save made in the middle of a fight
        view.end(true);
        break;
    case ExitGame: case ExitGameConsole:
        // the game has taken its scene apart already
        bout.release();
        break;
    case MainLoop:
        frame();
        break;
    default: break;
    }
}
}

extern "C" bool __cdecl NVSEPlugin_Query(const NVSE* nvse, PluginInfo* info) {
    info->infoVersion = 1;
    info->name = "FCRing";
    info->version = 1;
    return !nvse->isEditor && nvse->runtime == 0x040020D0 && nvse->version >= 6;
}
extern "C" bool __cdecl NVSEPlugin_Load(const NVSE* nvse) {
    script::logfile = _fsopen((std::string(nvse->runtimeDirectory()) + "FCRing.log").c_str(), "w", _SH_DENYNO);
    script::scripts = static_cast<Scripts*>(nvse->queryInterface(6));
    const auto messages = static_cast<Messaging*>(nvse->queryInterface(2));
    return script::scripts && messages && messages->listen(nvse->getPluginHandle(), "NVSE", heard);
}
