// An in-process dispatch radio for the original Across America scripts.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <xaudio2.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cwchar>
#include <share.h>
#include <iterator>
#include <string>
#include "../../../worlds/vault/map-world/stage/nvse_api.hpp"
#include "cues.hpp"
#include "archive.hpp"

static_assert(sizeof(void*) == 4, "Build for the 32-bit New Vegas runtime");

namespace {
using namespace dispatch;
Scripts* scripts = nullptr;
Script *world, *say, *fx, *loop, *pitch, *voice, *clear;
Script *masterVolume, *voiceVolume, *effectsVolume;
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

bool activate() {
    if (output) return true;
    if (FAILED(XAudio2Create(&device, 0, XAUDIO2_DEFAULT_PROCESSOR))) return false;
    if (SUCCEEDED(device->CreateMasteringVoice(&output)) &&
        SUCCEEDED(output->SetVolume(muted ? 0.f : 1.f))) return true;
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
    ULONGLONG deadline = 0;

    void stop() {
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

void halt() {
    radio.stop();
    desk.stop();
    engine.stop();
    loopRequested = false;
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

void init() {
    privateTrace();
    world = scripts->compile("begin function {}\nif MenuMode 1013 || MenuMode 1007\nreturn\nendif\n"
                             "if eval player.GetParentCell\nSetFunctionValue 1\nendif\nend");
    say = consume("*FCWrenSay");
    fx = consume("*FCDeskFX");
    loop = scripts->expression("player.AuxVarGetFlt \"*FCRoadLoop\"");
    pitch = scripts->expression("player.AuxVarGetFlt \"*FCRoadPitch\"");
    voice = scripts->compile("int state\nbegin function {state}\nplayer.AuxVarSetFlt \"*FCWrenVoice\" state\nend");
    clear = scripts->compile("begin function {}\nplayer.AuxVarSetFlt \"*FCWrenVoice\" 0\n"
                             "player.AuxVarSetFlt \"*FCWrenSay\" 0\nplayer.AuxVarSetFlt \"*FCDeskFX\" 0\n"
                             "player.AuxVarSetFlt \"*FCRoadLoop\" 0\nend");
    ready = world && say && fx && loop && pitch && voice && clear;
    masterVolume = scripts->expression("GetNumericINISetting \"fDefaultMasterVolume:Audio\"");
    voiceVolume = scripts->expression("GetNumericINISetting \"fDefaultVoiceVolume:Audio\"");
    effectsVolume = scripts->expression("GetNumericINISetting \"fDefaultEffectsVolume:Audio\"");
    report("ready", "dispatch", ready);
}

float level(Script* setting, double fallback) {
    const auto master = std::clamp(number(masterVolume, 1.), 0., 1.);
    return float(master * std::clamp(number(setting, fallback), 0., 1.));
}

void tick() {
    if (radio.source) {
        int state = radio.poll();
        if (state != 1) status(state);
    }
    desk.poll();
    if (!number(world)) return;
    if (reset) {
        Element out{};
        scripts->call(clear, nullptr, nullptr, &out, 0);
        reset = false;
        return;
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
    const double sound = number(fx);
    if (sound >= 1 && sound < std::size(effects) && std::floor(sound) == sound)
        desk.begin(effects[int(sound)], false, level(effectsVolume, 1.));
    const bool driving = number(loop) == 1;
    if (driving != loopRequested) {
        loopRequested = driving;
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
        case NewGame: halt(); reset = false; break;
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
