// x86 synthetic checks. No files, audio devices or voices are opened.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "score.hpp"
#include <array>
#include <cassert>
#include <limits>

static_assert(sizeof(void*) == 4, "Use the radio's x86 toolchain");
// Check the real SDK calls as well as the deterministic fake.
template class dispatch::score_detail::Player<IXAudio2, IXAudio2SourceVoice>;

namespace {
using namespace dispatch::score_detail;

struct Fixture {
    std::array<unsigned char, 96> header{};
    unsigned size = payload + 44;
    static inline unsigned opens = 0, offset = 0, bytes = 0;
    static inline bool shortRead = false;

    void put(unsigned at, unsigned value) { std::memcpy(header.data() + at, &value, 4); }
    explicit Fixture(const std::string&) {
        ++opens;
        std::memcpy(header.data(), "RIFF", 4);
        put(4, size - 8);
        std::memcpy(header.data() + 8, "WAVEfmt ", 8);
        put(16, 16);
        put(20, 1 | (2 << 16));
        put(24, 48000);
        put(28, 192000);
        put(32, 4 | (16 << 16));
        std::memcpy(header.data() + 36, "data", 4);
        put(40, payload);
    }
    bool read(unsigned at, void* dest, unsigned length) const {
        if (at > size || length > size - at) return false;
        if (length <= header.size() && at <= header.size() - length) {
            std::memcpy(dest, header.data() + at, length);
        } else {
            if (shortRead) return false;
            offset = at;
            bytes = length;
            auto* samples = static_cast<std::int16_t*>(dest);
            for (unsigned n = 0; n < length / stride; ++n) {
                samples[n * 2] = 32767;
                samples[n * 2 + 1] = -32768;
            }
        }
        return true;
    }
};

struct FakeClock {
    static inline ULONGLONG time = 0;
    static ULONGLONG now() { return time; }
};

struct Voice {
    XAUDIO2_VOICE_STATE state{};
    const std::int16_t* pcm = nullptr;
    unsigned frames = 0, starts = 0, stops = 0, destroys = 0, failure = 0;
    float level = 0;
    HRESULT SetVolume(float value) {
        level = value;
        return failure == 2 ? E_FAIL : S_OK;
    }
    HRESULT SubmitSourceBuffer(const XAUDIO2_BUFFER* buffer) {
        assert(!buffer->Flags && !buffer->LoopCount && !buffer->PlayBegin && !buffer->PlayLength);
        assert(buffer->AudioBytes % stride == 0 && buffer->AudioBytes <= payload);
        pcm = reinterpret_cast<const std::int16_t*>(buffer->pAudioData);
        state.BuffersQueued = 1;
        frames = buffer->AudioBytes / stride;
        return failure == 3 ? E_FAIL : S_OK;
    }
    HRESULT Start() {
        ++starts;
        return failure == 4 ? E_FAIL : S_OK;
    }
    void GetState(XAUDIO2_VOICE_STATE* value) const { *value = state; }
    HRESULT Stop() {
        ++stops;
        return failure == 5 ? E_FAIL : S_OK;
    }
    void DestroyVoice() {
        if (pcm) assert(pcm[0] == 0);
        ++destroys;
        pcm = nullptr;
        state = {};
    }
};

struct Device {
    Voice voice;
    HRESULT CreateSourceVoice(Voice** out, const WAVEFORMATEX* fmt) {
        assert(fmt->nSamplesPerSec == 48000 && fmt->nChannels == 2 && fmt->nBlockAlign == 4 &&
               fmt->wBitsPerSample == 16 && fmt->nAvgBytesPerSec == 192000 && fmt->wFormatTag == WAVE_FORMAT_PCM);
        if (voice.failure == 1) return E_FAIL;
        *out = &voice;
        return S_OK;
    }
};
using TestScore = Player<Device, Voice, Fixture, FakeClock>;

void formatTests() {
    Fixture input("");
    assert(locate(input) == 44);
    for (unsigned pos = 0; pos < 44; ++pos) {
        Fixture bad = input;
        bad.header[pos] ^= 1;
        assert(!locate(bad));
    }
    input.size += 10;
    input.put(4, input.size - 8);
    std::memcpy(input.header.data() + 46, input.header.data() + 36, 8);
    std::memcpy(input.header.data() + 36, "JUNK", 4);
    input.put(40, 1);
    assert(locate(input) == 54);
    for (unsigned length : {2u + payload, 0xffffffffu}) {
        input.put(40, length);
        assert(!locate(input));
    }
    input.put(40, 1);
    std::memcpy(input.header.data() + 36, "data", 4);
    assert(!locate(input));
    input.size = payload + 65537;
    assert(!locate(input));
    Fixture extended("");
    extended.size += 2;
    extended.put(4, extended.size - 8);
    extended.put(16, 18);
    std::memmove(extended.header.data() + 38, extended.header.data() + 36, 8);
    extended.header[36] = extended.header[37] = 0;
    assert(locate(extended) == 46);
    extended.header[36] = 2;
    assert(!locate(extended));
}

void playbackTests() {
    Device device;
    TestScore score;
    auto& voice = device.voice;
    const auto starts = Fixture::opens;
    assert(score.play(&device, "", 108.5, 110, 1.5f) == 1 && score.active());
    assert(Fixture::offset == 44 + 108 * 192000 + 96000 && Fixture::bytes == 288000);
    assert(score.frames() == 72000 && voice.frames == score.frames() && voice.level == 1.f);
    assert(voice.pcm[1] == 0 && voice.pcm[143998] == 0 && voice.pcm[143999] == 0);
    assert(voice.pcm[9600] == 32767 && voice.pcm[9601] == -32768);
    assert(voice.pcm[4800] == 16384 && voice.pcm[4801] == -16384);
    assert(voice.pcm[143998 - 14400] == 16384);
    assert(score.play(&device, "", 108.5, 110, 1.f) == 1 && voice.starts == 1);
    voice.state.SamplesPlayed = 300;
    assert(score.tick(.25f) == 1 && score.played() == 300 && voice.level == .25f);
    assert(score.tick(std::numeric_limits<float>::quiet_NaN()) == 1 && voice.level == 0.f);
    assert(score.tick(.8f) == 1 && voice.level == .8f);
    voice.state.SamplesPlayed = voice.frames;
    voice.state.BuffersQueued = 0;
    assert(score.tick(.6f) == 0 && !score.active() && score.played() == 72000);
    assert(score.play(&device, "", 108.5, 110, .6f) == 0 && Fixture::opens == starts + 1);
    score.stop();
    assert(score.play(&device, "", 108.5, 110, 1.f) == 1 && voice.starts == 2);
    score.stop();
    FakeClock::time += 150;
    score.stop();
    assert(score.tick(1.f) == 1 && voice.level == .5f);
    assert(score.tick(.1f) == 1 && score.tick(1.f) == 1 && voice.level == .1f);
    FakeClock::time += 150;
    assert(score.tick(1.f) == 0 && !score.active() && voice.destroys == 2);
    assert(score.play(&device, "", 108.5, 110, .7f) == 1);
    assert(score.play(&device, "", 0, .1, .7f) == 1 && voice.destroys == 3);
    assert(score.frames() == 4800 && voice.pcm[4798] == 32767);
    voice.state.SamplesPlayed = 3600;
    score.stop(true);
    assert(!score.active() && voice.destroys == 4 && score.played() == 3600);
}

void pauseTests() {
    Device device;
    TestScore score;
    auto& voice = device.voice;
    const auto before = Fixture::opens;
    assert(score.play(&device, "", 0, 24, .5f) == 1);
    voice.state.SamplesPlayed = 964799;
    FakeClock::time += 20100;
    assert(score.tick(.5f, true) == 1 && score.played() == 964799 && voice.stops == 1);
    FakeClock::time += 90000;
    assert(score.tick(.5f, true) == 1 && voice.stops == 1 && voice.starts == 1);
    assert(score.tick(.5f) == 1 && voice.starts == 2 && score.played() == 964799);
    voice.state.SamplesPlayed = 964800;
    assert(score.tick(.5f) == 1 && score.played() == 964800);
    assert(Fixture::opens == before + 1 && !voice.destroys && voice.starts == 2);
    assert(score.tick(.5f, true) == 1);
    score.stop();
    assert(score.tick(.5f) == 0 && !score.active() && voice.starts == 2);
    assert(score.play(&device, "", 0, 24, .5f) == 1);
    voice.failure = 5;
    assert(score.tick(.5f, true) == -4 && !score.active());
    assert(score.play(&device, "", 1, 2, .5f) == 1);
    voice.failure = 0;
    assert(score.tick(.5f, true) == 1);
    voice.failure = 4;
    assert(score.tick(.5f) == -4 && !score.active());
}

void uninterruptedMaster() {
    Device device;
    TestScore score;
    auto& voice = device.voice;
    const auto before = Fixture::opens;
    assert(score.play(&device, "", 0, 110, .7f, true) == 1);
    assert(score.frames() == 5280000 && Fixture::offset == 44 && Fixture::bytes == payload);
    assert(voice.frames == 5280000 && !voice.starts && !score.played());
    assert(!voice.pcm[0] && !voice.pcm[2 * voice.frames - 1]);
    // The internal edit points must have no slice fades or new buffers.
    for (unsigned mark : {24u, 44u, 70u, 90u}) {
        const auto cut = 2 * mark * rate;
        assert(voice.pcm[cut - 1] == -32768 && voice.pcm[cut] == 32767);
    }
    FakeClock::time += 150000;
    assert(score.tick(.7f, true) == 1 && !voice.starts);
    assert(score.tick(.7f) == 1 && voice.starts == 1);
    FakeClock::time += 109999;
    voice.state.SamplesPlayed = 5279999;
    assert(score.tick(.7f) == 1 && score.played() == 5279999);
    voice.state.SamplesPlayed = 5280000;
    voice.state.BuffersQueued = 0;
    assert(score.tick(.7f) == 0 && score.played() == 5280000);
    assert(score.play(&device, "", 0, 110, .7f) == 0);
    assert(Fixture::opens == before + 1 && voice.starts == 1 && voice.destroys == 1);
}

void failureTests() {
    Device device;
    TestScore score;
    const auto before = Fixture::opens;
    for (double start : {-1., 110., 111., std::numeric_limits<double>::quiet_NaN()})
        assert(score.play(&device, "", start, 110, 1.f) == -1);
    assert(score.play(&device, "", 0, 111, 1.f) == -1);
    assert(score.play(&device, "", 0, 2. / rate, 1.f) == -1);
    assert(score.play(nullptr, "", 0, 1, 1.f) == -3 && Fixture::opens == before);
    Fixture::shortRead = true;
    assert(score.play(&device, "", 1, 2, 1.f) == -2);
    assert(score.play(&device, "", 1, 2, 1.f) == -2 && Fixture::opens == before + 1);
    Fixture::shortRead = false;
    for (unsigned failure = 1; failure <= 4; ++failure) {
        device.voice.failure = failure;
        score.stop(true);
        assert(score.play(&device, "", 1, 2, 1.f) == (failure == 1 ? -3 : -4));
        assert(!score.active() && !device.voice.pcm);
    }
    device.voice.failure = 0;
    assert(score.play(&device, "", 2, 3, 1.f) == 1);
    device.voice.state.BuffersQueued = 0;
    assert(score.tick(1.f) == -5 && !score.active());
    assert(score.play(&device, "", 3, 4, 1.f) == 1);
    FakeClock::time += 4100;
    assert(score.tick(1.f) == -5 && !score.active());
    assert(score.play(&device, "", 0, 110, 1.f) == 1 && score.frames() == 5280000);
    device.voice.failure = 2;
    assert(score.tick(.2f) == -4 && !score.active());
}
}

int main() {
    formatTests();
    playbackTests();
    pauseTests();
    uninterruptedMaster();
    failureTests();
}
