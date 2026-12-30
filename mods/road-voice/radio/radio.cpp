// An in-process dispatch radio for the original Across America scripts.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <xaudio2.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cwchar>
#include <share.h>
#include <iterator>
#include <string>
#include "../../../worlds/vault/map-world/stage/nvse_api.hpp"
#include "cues.hpp"
#include "archive.hpp"
#include "score.hpp"

static_assert(sizeof(void*) == 4, "Build for the 32-bit New Vegas runtime");

namespace {
using namespace dispatch;
Scripts* scripts = nullptr;
Script *world, *say, *fx, *loop, *pitch, *voice, *clear;
Script *masterVolume, *voiceVolume, *effectsVolume;
Script *scoreCue, *scoreVoice, *scoreLevel, *dialogue, *titleMenu, *titleCue;
Script *scoreFrames, *scoreMenu;
bool clearFrames = false;
std::string directory, gameSpeech;
bool ready = false, reset = false, loopRequested = false;
bool privateRun = false, muted = false;
FILE* trace = nullptr;
IXAudio2* device = nullptr;
IXAudio2MasteringVoice* output = nullptr;

bool flag(const wchar_t* key) {
    wchar_t value[4]{};
    return GetEnvironmentVariableW(key, value, 4) == 1 && value[0] == L'1';
}

void report(const char* action, const char* name, unsigned long long frames, long result = 0) {
    if (!trace) return;
    LARGE_INTEGER tick{};
    QueryPerformanceCounter(&tick);
    std::fprintf(trace, "%lld %s %s %llu %ld\n", tick.QuadPart, action, name, frames, result);
    std::fflush(trace);
}

void privateTrace() {
    privateRun = flag(L"FC_PRIVATE_WIRE") || flag(L"FC_PRIVATE_RENDERER") ||
                 GetEnvironmentVariableW(L"FC_RECORDING_DESKTOP", nullptr, 0) ||
                 GetEnvironmentVariableW(L"FC_PRIVATE_SESSION", nullptr, 0);
    muted = silent(privateRun, flag(L"FC_PRIVATE_RENDERER"), flag(L"FC_DISPATCH_RECORD"));
    if (!flag(L"FC_PRIVATE_WIRE")) return;
    wchar_t path[MAX_PATH]{};
    const DWORD n = GetEnvironmentVariableW(L"OPENNV_WIRE", path, MAX_PATH);
    if (!n || n >= MAX_PATH || !std::wcsstr(path, L"\\private-wire-") ||
        n < 5 || std::wcscmp(path + n - 5, L"\\wire")) return;
    const auto file = std::wstring(path) + L"\\dispatch.log";
    trace = _wfsopen(file.c_str(), L"wx", _SH_DENYWR);
    if (!trace) return;
    LARGE_INTEGER frequency{};
    QueryPerformanceFrequency(&frequency);
    report("clock", muted ? "silent" : "record", frequency.QuadPart, GetCurrentProcessId());
}

double number(Script* fn, double fallback = 0.) {
    Element out{};
    if (fn && scripts->call(fn, nullptr, nullptr, &out, 0) && out.type == 1 &&
        std::isfinite(out.value.number)) return out.value.number;
    return fallback;
}

void status(int value) {
    Element out{};
    if (voice) scripts->call(voice, nullptr, nullptr, &out, 1, value);
}

// The game's main loop stands still while the player is in another window, and XAudio2 plays on. So its own thread listens.
struct Watch final : IXAudio2EngineCallback {
    std::atomic<ULONGLONG> beat{0};
    std::atomic<bool> hushed{false}, lost{false};

    static bool elsewhere() {
        DWORD owner = 0;
        GetWindowThreadProcessId(GetForegroundWindow(), &owner);
        return owner != GetCurrentProcessId();
    }
    void STDMETHODCALLTYPE OnProcessingPassStart() override {
        if (hushed || lost || GetTickCount64() - beat < 400 || !elsewhere()) return;
        output->SetVolume(0.f);
        hushed = true;
    }
    void STDMETHODCALLTYPE OnProcessingPassEnd() override {}
    void STDMETHODCALLTYPE OnCriticalError(HRESULT) override { lost = true; }
};
Watch watch;

bool activate() {
    if (output) return true;
    if (FAILED(XAudio2Create(&device, 0, XAUDIO2_DEFAULT_PROCESSOR))) return false;
    if (SUCCEEDED(device->CreateMasteringVoice(&output)) &&
        SUCCEEDED(output->SetVolume(muted ? 0.f : 1.f))) {
        watch.beat = GetTickCount64();
        watch.hushed = watch.lost = false;
        if (SUCCEEDED(device->RegisterForCallbacks(&watch))) return true;
    }
    if (output) output->DestroyVoice();
    output = nullptr;
    device->Release();
    device = nullptr;
    return false;
}

bool read(const char* name, bool stereo, Wave& wave) {
    const auto file = directory + name + ".wav";
    HANDLE h = CreateFileA(file.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                           FILE_ATTRIBUTE_NORMAL | FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
    if (h == INVALID_HANDLE_VALUE) return false;
    LARGE_INTEGER size{};
    DWORD received = 0;
    bool valid = false;
    if (GetFileSizeEx(h, &size) && size.QuadPart > 0 && size.QuadPart <= maxBytes) {
        wave.file.resize(size.LowPart);
        valid = ReadFile(h, wave.file.data(), size.LowPart, &received, nullptr) &&
                received == size.LowPart && wave.parse(stereo);
    }
    CloseHandle(h);
    return valid;
}

struct Channel {
    IXAudio2SourceVoice* source = nullptr;
    Wave wave;
    const char* name = "";
    ULONGLONG deadline = 0, since = 0;
    bool held = false;

    // The menu stops the sound where it is. That time does not count against the deadline.
    void hold(bool menu) {
        if (!source || held == menu) return;
        if (menu) source->Stop();
        else source->Start();
        const ULONGLONG now = GetTickCount64();
        if (!menu) deadline += now - since;
        since = now;
        held = menu;
        report(menu ? "hold" : "go-on", name, 0);
    }

    void stop() {
        held = false;
        if (source) {
            source->Stop();
            source->DestroyVoice();
            source = nullptr;
        }
        wave = Wave{};
    }

    int fail(int error) {
        report("failed", name, 0, error);
        stop();
        return error;
    }

    int begin(const char* cue, bool repeat, float gain, float factor = 1.f) {
        stop();
        name = cue;
        if (!read(cue, repeat, wave)) return fail(-2);
        return start(repeat, gain, factor);
    }

    int bedside(unsigned slot, float gain) {
        stop();
        name = lines::clinic[slot].name;
        int result = lines::play(gameSpeech, slot, wave);
        if (result < 0) return fail(result);
        return start(false, gain, 1.f);
    }

    int start(bool repeat, float gain, float factor) {
        const char* cue = name;
        if (!activate()) return fail(-3);
        WAVEFORMATEX format{WAVE_FORMAT_PCM, WORD(wave.channels), wave.sampleRate, wave.sampleRate * 2 * wave.channels,
                            WORD(2 * wave.channels), 16, 0};
        if (FAILED(device->CreateSourceVoice(&source, &format))) return fail(-3);
        XAUDIO2_BUFFER buffer{};
        buffer.AudioBytes = wave.size;
        buffer.pAudioData = wave.file.data() + wave.offset;
        // Every one-shot owns a fresh source. Leave END_OF_STREAM unset so
        // XAudio2 keeps SamplesPlayed until poll measures it and destroys the voice.
        if (repeat) buffer.LoopCount = XAUDIO2_LOOP_INFINITE;
        if (FAILED(source->SetVolume(gain)) || FAILED(source->SetFrequencyRatio(factor)) ||
            FAILED(source->SubmitSourceBuffer(&buffer)) || FAILED(source->Start())) return fail(-4);
        deadline = GetTickCount64() + 3000 + wave.frames() * 1000ull / wave.sampleRate;
        report(repeat ? "loop" : "start", cue, wave.frames(), long(gain * 1000));
        return 1;
    }

    int poll() {
        if (!source) return 0;
        if (held) return 1;
        XAUDIO2_VOICE_STATE state{};
        source->GetState(&state);
        if (!state.BuffersQueued) {
            if (state.SamplesPlayed != wave.frames()) {
                report("incomplete", name, state.SamplesPlayed, long(wave.frames()));
                return fail(-5);
            }
            report("finish", name, state.SamplesPlayed);
            stop();
            return 0;
        }
        if (GetTickCount64() <= deadline) return 1;
        report("timeout", name, state.SamplesPlayed, long(wave.frames()));
        return fail(-5);
    }
};
Channel radio, desk, engine;

// A single fixed, original recording. Scripts select an interval, never a path.
struct ScoreCue {
    const char* title;
    unsigned first, last;
    bool clocked;
};
constexpr ScoreCue cues[] = {
    {"", 0, 0, false},
    {"Linehaul1", 0, 24, true},
    {"Linehaul2", 24, 44, false},
    {"Linehaul3", 44, 70, false},
    {"Linehaul4", 70, 90, false},
    {"Linehaul5", 90, 110, false},
    {"Linehaul6", 0, score_detail::seconds, true},
};
static_assert(score_detail::seconds * score_detail::rate < (1u << 24));

template<class Track>
struct ScoreChannel {
    Track track;
    int held = 0;
    bool fading = false;
    ULONGLONG previous = 0;
    float duck = 1.f;

    bool clocked() const { return cues[held].clocked && track.active(); }
    int clockFrames() const {
        return clocked() && track.played() <= track.frames() ? int(track.played()) : 0;
    }

    void halt() {
        const bool playing = track.active();
        track.stop(true);
        if (playing) report("score-stop", cues[held].title, track.played());
        held = 0;
        fading = false;
    }

    // A consumed request never waits on playback. Publish only transitions.
    // Duplicate requests stay latched even after a natural end or missing file.
    template<class Start, class Publish>
    void update(double request, float gain, bool speaking, ULONGLONG now, Start start, Publish publish,
                bool menu = false) {
        if (request == -2 || (request == -1 && !track.active())) {
            halt();
            publish(0);
            return;
        }
        if (request == -1) {
            track.stop();
            fading = true;
        } else if (!(request >= 0 && request < std::size(cues) && std::floor(request) == request)) {
            halt();
            publish(-1);
            return;
        }
        if (!track.active() && (request <= 0 || request == held)) return;
        // Reach speech level in 60 ms, then bring the music back over 240 ms.
        const float target = speaking ? .35f : 1.f;
        const float step = float(now - previous) * .65f / (speaking ? 60.f : 240.f);
        previous = now;
        duck = track.active() ? std::clamp(target, duck - step, duck + step) : target;
        gain *= duck;
        if (request > 0 && request != held) {
            if (track.active()) halt();
            held = int(request);
            const auto& cue = cues[held];
            const int state = start(track, cue.first, cue.last, gain, menu && cue.clocked);
            report(state > 0 ? "score-start" : "score-failed", cue.title, track.frames(),
                   state > 0 ? long(gain * 1000) : state);
            publish(state > 0 ? held : state);
            return;
        }
        const int state = track.tick(gain, menu && cues[held].clocked);
        if (state != 1) {
            report(state < 0 ? "score-failed" : fading ? "score-stop" : "score-finish",
                   cues[held].title, track.played(), state);
            if (fading) held = 0;
            fading = false;
            publish(state);
        }
    }
};
// Never destroyed: when the process ends without a word, XAudio2's thread is gone before static objects are.
ScoreChannel<Score>& music = *new ScoreChannel<Score>;
ULONGLONG engineAgain = 0;

void halt() {
    music.halt();
    radio.stop();
    desk.stop();
    engine.stop();
    loopRequested = false;
    engineAgain = 0;
    if (device) device->UnregisterForCallbacks(&watch);
    if (output) output->DestroyVoice();
    output = nullptr;
    if (device) device->Release();
    device = nullptr;
}

Script* consume(const char* key) {
    const std::string var = std::string("\"") + key + "\"";
    const auto code = "float wanted\nbegin function {}\nlet wanted := player.AuxVarGetFlt " + var +
                      "\nif wanted\nplayer.AuxVarSetFlt " + var +
                      " 0\nendif\nSetFunctionValue wanted\nend";
    return scripts->compile(code.c_str());
}

void bindScore() {
    // Write a cut (1..5), 6 for the whole score, -1 to fade or -2 to cut.
    // Zero means no request. After consumption ScoreVoice holds the playing
    // cue, zero for idle, or a negative playback error. Stop to replay a cue.
    // Level is a live linear fader independent of the game's music setting.
    scoreCue = consume("*FCScoreCue");
    // Clear the previous cursor on every transition. Even 5,280,000 frames
    // fit exactly in both the integer call ABI and an NVSE float.
    scoreVoice = scripts->compile("int state\nbegin function {state}\nplayer.AuxVarSetFlt \"*FCScoreVoice\" state\n"
                                  "player.AuxVarSetFlt \"*FCScoreFrames\" 0\nend");
    scoreFrames = scripts->compile("int frames\nbegin function {frames}\n"
                                   "player.AuxVarSetFlt \"*FCScoreFrames\" frames\nend");
    scoreMenu = scripts->expression("MenuMode");
    scoreLevel = scripts->compile("begin function {}\nif player.AuxVarSize \"*FCScoreLevel\" == 0\n"
                                  "SetFunctionValue 0.35\nelse\n"
                                  "SetFunctionValue (player.AuxVarGetFlt \"*FCScoreLevel\")\nendif\nend");
    dialogue = scripts->expression("MenuMode 1009");
    titleMenu = scripts->expression("MenuMode 1013");
    titleCue = consume("*FCTitleCue");
}

// The score has 21 MB. Its first request must not wait for a cold disk, so Windows gets to know the file beforehand.
DWORD WINAPI warm(void*) {
    static char part[1 << 16];
    HANDLE h = CreateFileA((directory + "Linehaul.wav").c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                           FILE_ATTRIBUTE_NORMAL | FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
    if (h == INVALID_HANDLE_VALUE) return 0;
    for (DWORD got = 0; ReadFile(h, part, sizeof part, &got, nullptr) && got;) {}
    CloseHandle(h);
    return 0;
}

void init() {
    privateTrace();
    if (HANDLE thread = CreateThread(nullptr, 0, warm, nullptr, 0, nullptr)) {
        SetThreadPriority(thread, THREAD_PRIORITY_BELOW_NORMAL);
        CloseHandle(thread);
    }
    world = scripts->compile("begin function {}\nif MenuMode 1013 || MenuMode 1007\nreturn\nendif\n"
                             "if eval player.GetParentCell\nSetFunctionValue 1\nendif\nend");
    say = consume("*FCWrenSay");
    fx = consume("*FCDeskFX");
    bindScore();
    loop = scripts->expression("player.AuxVarGetFlt \"*FCRoadLoop\"");
    pitch = scripts->expression("player.AuxVarGetFlt \"*FCRoadPitch\"");
    voice = scripts->compile("int state\nbegin function {state}\nplayer.AuxVarSetFlt \"*FCWrenVoice\" state\nend");
    clear = scripts->compile("begin function {}\nplayer.AuxVarSetFlt \"*FCWrenVoice\" 0\n"
                             "player.AuxVarSetFlt \"*FCWrenSay\" 0\nplayer.AuxVarSetFlt \"*FCDeskFX\" 0\n"
                             "player.AuxVarSetFlt \"*FCRoadLoop\" 0\nplayer.AuxVarSetFlt \"*FCScoreCue\" 0\n"
                             "player.AuxVarSetFlt \"*FCScoreVoice\" 0\nplayer.AuxVarSetFlt \"*FCScoreFrames\" 0\nend");
    ready = world && say && fx && loop && pitch && voice && clear;
    masterVolume = scripts->expression("GetNumericINISetting \"fDefaultMasterVolume:Audio\"");
    voiceVolume = scripts->expression("GetNumericINISetting \"fDefaultVoiceVolume:Audio\"");
    effectsVolume = scripts->expression("GetNumericINISetting \"fDefaultEffectsVolume:Audio\"");
    report("ready", "dispatch", ready);
    report("ready", "score", scoreCue && scoreVoice && scoreLevel && dialogue);
}

float level(Script* setting, double fallback) {
    const auto master = std::clamp(number(masterVolume, 1.), 0., 1.);
    return float(master * std::clamp(number(setting, fallback), 0., 1.));
}

// Only an explicit request in a private, audible worker can play the
// original closing motif over New. Never consume a pending road request
// in menus. The game's New/Load notifications stop the title immediately.
double scoreRequest(bool inWorld) {
    if (inWorld) return number(scoreCue, -3.);  // Invalid reads must fail the request.
    if (!privateRun || muted || number(titleMenu) != 1.) return 0.;
    return number(titleCue) == 1. ? 5. : 0.;
}

void publishFrames(int frames) {
    Element out{};
    if (scoreFrames) scripts->call(scoreFrames, nullptr, nullptr, &out, 1, frames);
}

template<class Track, class Start>
void scoreTick(ScoreChannel<Track>& channel, bool inWorld, Start start) {
    if (!scoreCue || !scoreVoice || !scoreLevel || !dialogue) return;
    // 1013 is also the in-game pause menu. Keep the cab on its own voice
    // and never treat a pause as a private request for the title motif.
    const double request = channel.clocked() && !inWorld ? 0. : scoreRequest(inWorld);
    if (!request && !channel.track.active()) return;
    const bool hold = (channel.clocked() || request == 6) && (!inWorld || number(scoreMenu) != 0);
    const float gain = level(scoreLevel, 0.);
    const bool speaking = radio.source || number(dialogue) != 0;
    channel.update(request, gain, speaking, GetTickCount64(), start,
        [](int state) {
            Element out{};
            scripts->call(scoreVoice, nullptr, nullptr, &out, 1, state);
        }, hold);
    if (channel.clocked()) publishFrames(channel.clockFrames());
}

void scoreTick(bool inWorld) {
    scoreTick(music, inWorld, [](Score& track, unsigned first, unsigned last, float volume, bool hold) {
        return track.play(activate() ? device : nullptr, directory + "Linehaul.wav", first, last, volume, hold);
    });
}

// The player is back from another window, or the headset has gone.
void attend() {
    watch.beat = GetTickCount64();
    if (watch.lost) {
        const bool speaking = radio.source != nullptr;
        report("lost", "device", 0);
        halt();
        watch.lost = false;
        if (speaking) status(-3);
    } else if (watch.hushed && output) {
        output->SetVolume(muted ? 0.f : 1.f);
        watch.hushed = false;
    }
}

void tick() {
    attend();
    const bool away = !number(world);
    for (Channel* channel : {&radio, &desk, &engine}) channel->hold(away);
    if (radio.source) {
        int state = radio.poll();
        if (state != 1) status(state);
    }
    desk.poll();
    if (away) {
        scoreTick(false);
        return;
    }
    if (reset) {
        Element out{};
        scripts->call(clear, nullptr, nullptr, &out, 0);
        reset = false;
        clearFrames = false;
        return;
    }
    if (clearFrames) {
        publishFrames(0);
        clearFrames = false;
    }
    const double line = number(say);
    if (line != 0) {
        if (line >= 101 && line < 101 + std::size(lines::clinic) && std::floor(line) == line) {
            int started = radio.bedside(unsigned(line) - 101, level(voiceVolume, .6));
            status(started > 0 ? int(line) : started);
        } else if (line < 1 || line >= std::size(speech) || std::floor(line) != line) {
            radio.stop();
            status(-1);
        } else {
            int started = radio.begin(speech[int(line)], false, level(voiceVolume, .6));
            status(started > 0 ? int(line) : started);
        }
    }
    scoreTick(true);
    const double sound = number(fx);
    if (sound >= 1 && sound < std::size(effects) && std::floor(sound) == sound)
        desk.begin(effects[int(sound)], false, level(effectsVolume, 1.));
    const bool driving = number(loop) == 1;
    const bool again = driving && !engine.source && GetTickCount64() >= engineAgain;
    if (driving != loopRequested || again) {
        loopRequested = driving;
        engineAgain = GetTickCount64() + 5000;
        if (driving)
            engine.begin("RoadEngine", true, level(effectsVolume, 1.) * .25f, roadPitch(number(pitch)));
        else {
            if (engine.source) {
                XAUDIO2_VOICE_STATE state{};
                engine.source->GetState(&state);
                report("stop", engine.name, state.SamplesPlayed);
            }
            engine.stop();
        }
    }
    if (engine.source) engine.source->SetFrequencyRatio(roadPitch(number(pitch)));
}

void __cdecl heard(Message* message) {
    try {
        switch (message->type) {
        case DeferredInit: init(); break;
        case MainLoop: if (ready) tick(); break;
        case PreLoadGame: case ExitMenu: halt(); reset = true; break;
        case NewGame: halt(); reset = false; clearFrames = true; break;
        case ExitGame: case ExitGameConsole:
            halt();
            if (trace) std::fclose(trace);
            trace = nullptr;
            break;
        default: break;
        }
    } catch (...) {
        halt();
        report("error", "dispatch", 0, -6);
        ready = false;
    }
}
}

extern "C" bool __cdecl NVSEPlugin_Query(const NVSE* nvse, PluginInfo* info) {
    info->infoVersion = 1;
    info->name = "OpenNVRadio";
    info->version = 2;
    return !nvse->isEditor && nvse->runtime == 0x040020D0 && nvse->version >= 6;
}

extern "C" bool __cdecl NVSEPlugin_Load(const NVSE* nvse) {
    gameSpeech = std::string(nvse->runtimeDirectory()) + "Data\\Fallout - Voices1.bsa";
    directory = std::string(nvse->runtimeDirectory()) + "Data\\Sound\\fx\\FCDispatch\\";
    scripts = static_cast<Scripts*>(nvse->queryInterface(6));
    auto* bus = static_cast<Messaging*>(nvse->queryInterface(2));
    return scripts && bus && bus->listen(nvse->getPluginHandle(), "NVSE", heard);
}
