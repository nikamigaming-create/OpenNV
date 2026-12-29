// Exercise the production cue controller and xNVSE call boundary without
// initializing the plugin, opening an audio device, or reading a recording.
#include "radio.cpp"
#include <cassert>
#include <cstdarg>
#include <deque>
#include <limits>

struct Script {
    std::string code;
    double value = 0;
};

namespace {
struct StubTrack {
    bool running = false, stopping = false, paused = false;
    int result = 1;
    float volume = 0;
    unsigned starts = 0, first = 0, last = 0, cursor = 0;
    unsigned frames() const { return (last - first) * 48000; }
    unsigned played() const { return cursor; }
    bool active() const { return running; }
    void stop(bool immediate = false) {
        stopping = !immediate && running;
        if (immediate) running = false;
    }
    int tick(float value, bool menu) {
        assert(running);
        paused = menu;
        volume = value;
        running = result == 1;
        return result;
    }
};

struct Fixture {
    ScoreChannel<StubTrack> channel;
    StubTrack& track = channel.track;
    int current = 0, updates = 0, startResult = 1;
    ULONGLONG clock = 1000;

    auto starter() {
        return [this](StubTrack& source, unsigned first, unsigned last, float gain, bool hold) {
            assert(!source.running);
            ++source.starts;
            source.first = first;
            source.last = last;
            source.volume = gain;
            source.running = startResult == 1;
            source.stopping = false;
            source.paused = hold;
            source.cursor = 0;
            source.result = 1;
            return startResult;
        };
    }

    void send(double request, bool speaking = false, unsigned elapsed = 16, bool menu = false) {
        clock += elapsed;
        channel.update(request, .8f, speaking, clock, starter(),
            [&](int state) {
                current = state;
                ++updates;
            }, menu);
    }
};

void cutsAndReplay() {
    Fixture f;
    f.send(0);
    assert(!f.track.running && !f.updates && !f.track.starts);
    constexpr unsigned marks[] = {0, 24, 44, 70, 90, 110};
    for (int id = 1; id <= 5; ++id) {
        f.send(id);
        assert(f.current == id && f.track.running);
        assert(f.track.first == marks[id - 1] && f.track.last == marks[id]);
        const int changed = f.updates;
        f.send(id);
        assert(f.updates == changed && f.track.starts == unsigned(id));
        f.track.result = 0;
        f.send(0);
        assert(f.current == 0 && !f.track.running);
        f.send(id);
        assert(!f.track.running && f.track.starts == unsigned(id));
    }
    f.send(-1);
    f.send(5);
    assert(f.track.running && f.track.starts == 6);
    f.send(-1);
    assert(f.current == 5 && f.track.stopping);
    f.track.result = 0;
    f.send(0);
    assert(!f.track.running && !f.current);
    f.send(5);
    assert(f.track.running && f.current == 5);
    f.send(2);
    assert(f.track.running && f.current == 2);
    f.send(-2);
    assert(!f.current && !f.track.running && !f.channel.held);
}

void openingClock() {
    Fixture f;
    f.send(1);
    assert(f.channel.clocked() && !f.channel.clockFrames());
    f.track.cursor = 964800;
    f.send(0, false, 20500);
    assert(f.channel.clockFrames() == 964800 && !f.track.paused);
    f.send(0, false, 10000, true);
    assert(f.track.paused && f.channel.clockFrames() == 964800);
    f.send(0);
    assert(!f.track.paused && f.track.starts == 1 && f.channel.clockFrames() == 964800);
    f.track.result = 0;
    f.send(0);
    assert(!f.channel.clocked() && !f.channel.clockFrames());
    f.send(1);
    assert(!f.channel.clocked() && f.track.starts == 1);
    f.send(2);
    f.track.cursor = 192000;
    f.send(0, false, 16, true);
    assert(!f.track.paused && !f.channel.clockFrames());
}

void speechAndFailures() {
    Fixture f;
    f.send(1);
    assert(f.track.volume == .8f);
    f.send(0, true, 30);
    assert(f.track.volume < .8f && f.track.volume > .28f);
    f.send(0, true, 30);
    assert(std::abs(f.track.volume - .28f) < .0001f);
    f.send(0, false, 80);
    assert(f.track.volume < .8f && f.track.volume > .28f);
    f.send(0, false, 200);
    assert(f.track.volume == .8f && f.track.starts == 1);
    f.send(8);
    assert(f.current == -1 && !f.track.running);
    for (const auto bad : {-3., .5, 5.5, 6.01, 7., std::numeric_limits<double>::infinity(),
                           -std::numeric_limits<double>::infinity(), std::numeric_limits<double>::quiet_NaN()}) {
        f.send(bad);
        assert(f.current == -1 && f.track.starts == 1);
    }
    f.startResult = -2;
    f.send(2);
    f.send(2);
    assert(f.current == -2 && f.track.starts == 2 && !f.track.running);
    f.startResult = 1;
    f.send(3, true);
    assert(f.current == 3 && std::abs(f.track.volume - .28f) < .0001f);
    f.track.result = -5;
    f.send(0);
    assert(f.current == -5 && !f.track.running);
    f.channel.halt();
    f.send(3);
    assert(f.current == 3 && f.track.running);
}

std::deque<Script> compiled;
int published = 0, cursor = 0;

Script* __cdecl fakeCompile(const char* code) {
    compiled.push_back({code});
    return &compiled.back();
}

bool __cdecl fakeCall(Script* fn, Form*, Form*, Element* out, uint8_t count, ...) {
    if (fn == scoreVoice || fn == scoreFrames) {
        assert(count == 1);
        va_list args;
        va_start(args, count);
        (fn == scoreVoice ? published : cursor) = va_arg(args, int);
        va_end(args);
        if (fn == scoreVoice) cursor = 0;  // Every status write also clears the cursor.
    } else {
        assert(count == 0);
        out->type = 1;
        out->value.number = fn->value;
        if (fn == scoreCue || fn == titleCue) fn->value = 0;
    }
    return true;
}

void continuousBridge() {
    Fixture f;
    auto poll = [&](bool inWorld = true) { scoreTick(f.channel, inWorld, f.starter()); };
    // A private title request must not replace a paused full-length cue.
    scoreMenu->value = 1;
    titleCue->value = 1;
    scoreCue->value = 6;
    poll();
    assert(published == 6 && !cursor && !scoreCue->value && f.track.paused);
    assert(!f.track.first && f.track.last == 110 && f.track.frames() == 5280000);
    assert(f.track.volume == .5f && f.track.starts == 1);
    scoreMenu->value = 0;
    poll();
    assert(!f.track.paused);
    for (unsigned frame : {964800u, 1152000u, 2112000u, 3360000u, 4320000u, 5279999u}) {
        f.track.cursor = frame;
        scoreCue->value = 6;
        poll();
        assert(cursor == int(frame) && published == 6 && f.track.starts == 1);
        poll(false);
        assert(f.track.paused && titleCue->value == 1 && cursor == int(frame));
        poll();
        assert(!f.track.paused && f.track.starts == 1);
    }
    f.track.result = 0;
    poll();
    assert(!cursor && !published && !f.track.running);
    scoreCue->value = 6;
    poll();
    assert(!f.track.running && f.track.starts == 1);
    scoreCue->value = -2;
    poll();
    scoreCue->value = 6;
    poll();
    assert(published == 6 && f.track.starts == 2);
    scoreCue->value = -1;
    poll();
    assert(f.track.stopping && published == 6);
    f.track.result = 0;
    poll();
    assert(!published && !cursor && !f.channel.held);
    scoreCue->value = 6;
    poll();
    assert(published == 6 && f.track.starts == 3);
    scoreCue->value = -2;
    poll();
    assert(!published && !cursor && !f.track.running);
    // The title remains a separate one-shot and never accepts the full cue.
    poll(false);
    assert(!titleCue->value && published == 5 && f.track.first == 90 && f.track.last == 110);
    assert(!f.track.paused && !cursor);
    scoreCue->value = std::numeric_limits<double>::quiet_NaN();
    poll();
    assert(published == -1 && !f.track.running && !device);
    scoreCue->value = -2;
    poll();
    assert(!published && !cursor);
}

void bridge() {
    Scripts api{};
    api.call = fakeCall;
    api.compile = api.expression = fakeCompile;
    scripts = &api;
    bindScore();
    assert(scoreCue->code.find("AuxVarSetFlt \"*FCScoreCue\" 0") != std::string::npos);
    assert(scoreVoice->code.find("AuxVarSetFlt \"*FCScoreVoice\" state") != std::string::npos);
    assert(scoreVoice->code.find("AuxVarSetFlt \"*FCScoreFrames\" 0") != std::string::npos);
    assert(scoreFrames->code.find("int frames\nbegin function {frames}") != std::string::npos);
    assert(scoreFrames->code.find("AuxVarSetFlt \"*FCScoreFrames\" frames") != std::string::npos);
    assert(scoreMenu->code == "MenuMode");
    publishFrames(964800);
    assert(cursor == 964800 && !published);
    assert(scoreLevel->code.find("AuxVarSize \"*FCScoreLevel\"") != std::string::npos);
    assert(scoreLevel->code.find("SetFunctionValue 0.35") != std::string::npos);
    assert(dialogue->code == "MenuMode 1009");
    masterVolume = fakeCompile("master");
    masterVolume->value = .5;
    scoreLevel->value = .35;
    assert(std::abs(level(scoreLevel, 0.) - .175f) < .0001f);
    scoreLevel->value = 0;
    assert(level(scoreLevel, 0.) == 0);
    scoreLevel->value = 3;
    assert(level(scoreLevel, 0.) == .5f);
    titleMenu->value = 1;
    titleCue->value = 1;
    assert(scoreRequest(false) == 0 && titleCue->value == 1);
    privateRun = true;
    muted = true;
    assert(scoreRequest(false) == 0 && titleCue->value == 1);
    muted = false;
    titleMenu->value = 0;
    assert(scoreRequest(false) == 0 && titleCue->value == 1);
    titleMenu->value = 1;
    assert(scoreRequest(true) == 0 && titleCue->value == 1);
    assert(scoreRequest(false) == 5 && scoreRequest(false) == 0);
    titleCue->value = 3;
    assert(scoreRequest(false) == 0 && titleCue->value == 0);
    titleCue->value = 6;
    assert(scoreRequest(false) == 0 && titleCue->value == 0);
    continuousBridge();
    privateRun = false;
    scoreCue->value = 7;
    scoreTick(false);
    assert(scoreCue->value == 7 && !published);
    scoreTick(true);
    assert(!scoreCue->value && published == -1 && !device);
    scoreCue->value = -2;
    scoreTick(true);
    assert(!scoreCue->value && !published && !device);
    // Loading and a fresh start both clear the latch before the next cue.
    for (const auto event : {PreLoadGame, ExitMenu, NewGame}) {
        music.held = 4;
        Message notice{};
        notice.type = event;
        heard(&notice);
        assert(!music.held && !music.track.active() && !device);
        assert(reset == (event != NewGame));
    }
    assert(clearFrames);
    world = fakeCompile("world");
    world->value = 1;
    tick();
    assert(!clearFrames && !cursor);
    scripts = nullptr;
}
}

int main() {
    cutsAndReplay();
    openingClock();
    speechAndFailures();
    bridge();
}
