#pragma once
#include <windows.h>
#include <xaudio2.h>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <memory>
#include <new>
#include <string>

namespace dispatch::score_detail {
constexpr unsigned rate = 48000, seconds = 110, stride = 4;
constexpr unsigned payload = rate * seconds * stride;

struct LocalFile {
    HANDLE handle = INVALID_HANDLE_VALUE;
    unsigned size = 0;

    explicit LocalFile(const std::string& path) {
        if (path.empty() || path.find('\0') != std::string::npos ||
            (path.size() >= 2 && path.find_first_not_of("\\/") >= 2)) return;
        handle = CreateFileA(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr,
                             OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
        if (handle == INVALID_HANDLE_VALUE) return;
        LARGE_INTEGER bytes{};
        if (GetFileType(handle) == FILE_TYPE_DISK && GetFileSizeEx(handle, &bytes) &&
            bytes.HighPart == 0) size = bytes.LowPart;
    }
    LocalFile(const LocalFile&) = delete;
    LocalFile& operator=(const LocalFile&) = delete;
    ~LocalFile() { if (handle != INVALID_HANDLE_VALUE) CloseHandle(handle); }

    bool read(unsigned offset, void* data, unsigned count) const {
        DWORD received = 0;
        return offset <= size && count <= size - offset &&
               SetFilePointer(handle, LONG(offset), nullptr, FILE_BEGIN) == offset &&
               ReadFile(handle, data, count, &received, nullptr) && received == count;
    }
};

// Read only RIFF metadata and the requested stereo interval. A padded LIST
// chunk is fine, but the authored PCM and its format must each occur once.
template<class File>
unsigned locate(const File& file) {
    if (file.size < payload + 44 || file.size > payload + 65536) return 0;
    unsigned char header[16]{};
    auto number = [&](unsigned at) {
        std::uint32_t value;
        std::memcpy(&value, header + at, 4);
        return value;
    };
    if (!file.read(0, header, 12) || std::memcmp(header, "RIFF", 4) ||
        number(4) != file.size - 8 || std::memcmp(header + 8, "WAVE", 4)) return 0;
    unsigned pos = 12, data = 0;
    bool format = false;
    while (pos < file.size) {
        if (file.size - pos < 8 || !file.read(pos, header, 8)) return 0;
        pos += 8;
        const unsigned bytes = number(4);
        const unsigned remaining = file.size - pos;
        if (bytes > remaining || (bytes == remaining && (bytes & 1))) return 0;
        if (!std::memcmp(header, "fmt ", 4)) {
            WAVEFORMATEX fmt{};
            if (format || (bytes != 16 && bytes != 18) || !file.read(pos, &fmt, bytes) ||
                fmt.wFormatTag != WAVE_FORMAT_PCM || fmt.nChannels != 2 ||
                fmt.nSamplesPerSec != rate || fmt.nAvgBytesPerSec != rate * stride ||
                fmt.nBlockAlign != stride || fmt.wBitsPerSample != 16 || fmt.cbSize) return 0;
            format = true;
        } else if (!std::memcmp(header, "data", 4)) {
            if (!format || data || bytes != payload) return 0;
            data = pos;
        }
        pos += bytes + (bytes & 1);
    }
    return data;
}

inline float gain(float value) {
    return std::isfinite(value) && value > 0 ? (value > 1 ? 1.f : value) : 0.f;
}

inline float ramp(float x) { return x * x * (3.f - 2.f * x); }

// Sample-accurate ends even if the game's next tick comes late.
inline void fade(std::int16_t* pcm, unsigned frames) {
    const unsigned half = (frames - 1) / 2;
    auto edge = [&](unsigned length, bool tail) {
        if (length > half) length = half;
        for (unsigned n = 0; n < length; ++n) {
            const float scale = ramp(float(n) / float(length));
            auto* pair = pcm + 2 * (tail ? frames - 1 - n : n);
            for (unsigned side = 0; side < 2; ++side)
                pair[side] = std::int16_t(std::lround(pair[side] * scale));
        }
    };
    edge(rate / 10, false);
    edge(rate * 3 / 10, true);
}

struct Clock {
    static ULONGLONG now() { return GetTickCount64(); }
};

// The main loop owns the player and supplies the radio's borrowed device.
// Keep the requested slice latched through completion or failure. A held
// request must never rewind the music, nor repeatedly open a missing file.
template<class Device, class Voice, class File = LocalFile, class Timer = Clock>
class Player {
    Voice* source = nullptr;
    std::unique_ptr<std::int16_t[]> pcm;
    unsigned first = 0, count = 0;
    ULONGLONG observed = 0, deadline = 0, release = 0, pauseStart = 0;
    float volume = 0, initial = 0;
    bool latched = false, stopping = false, paused = false;
    int result = 0;

    int close(int code) {
        if (source) {
            source->Stop();
            source->DestroyVoice();
            source = nullptr;
        }
        // DestroyVoice fences XAudio's last access to the submitted memory.
        pcm.reset();
        if (stopping) latched = false;
        stopping = false;
        paused = false;
        result = code;
        return code;
    }

public:
    Player() = default;
    Player(const Player&) = delete;
    Player& operator=(const Player&) = delete;
    ~Player() { close(0); }

    bool active() const { return source != nullptr; }
    unsigned frames() const { return count; }
    ULONGLONG played() const { return observed; }

    // Pass the same fixed local WAV path on every call. Intervals are [start,end).
    // 1 playing, 0 finished, -1 invalid interval, -2 bad input, -3 no device
    // or voice, -4 setup failed, -5 incomplete or stalled playback.
    int play(Device* audioDevice, const std::string& path, double start, double end, float requestedGain,
             bool hold = false) {
        if (!(start >= 0 && start < end && end <= seconds)) return -1;
        const unsigned begin = unsigned(std::lround(start * rate));
        const unsigned limit = unsigned(std::lround(end * rate));
        if (limit < begin + 3) return -1;
        if (latched && first == begin && count == limit - begin) return result;
        close(0);
        latched = true;
        first = begin;
        count = limit - begin;
        observed = 0;
        if (!audioDevice) return close(-3);
        const File file(path);
        const unsigned offset = locate(file);
        if (!offset) return close(-2);
        pcm.reset(new (std::nothrow) std::int16_t[count * 2]);
        if (!pcm || !file.read(offset + first * stride, pcm.get(), count * stride)) return close(-2);
        fade(pcm.get(), count);
        WAVEFORMATEX fmt{WAVE_FORMAT_PCM, 2, rate, rate * stride, stride, 16, 0};
        if (FAILED(audioDevice->CreateSourceVoice(&source, &fmt)) || !source) return close(-3);
        XAUDIO2_BUFFER buffer{};
        buffer.AudioBytes = count * stride;
        buffer.pAudioData = reinterpret_cast<const BYTE*>(pcm.get());
        // No loop or END_OF_STREAM. The radio checks the retained sample count.
        volume = gain(requestedGain);
        // A menu may already be open when the script makes its request.
        // Queue once, keeping the new voice stopped until the first free tick.
        if (FAILED(source->SetVolume(volume)) || FAILED(source->SubmitSourceBuffer(&buffer)) ||
            (!hold && FAILED(source->Start()))) return close(-4);
        paused = hold;
        pauseStart = Timer::now();
        deadline = pauseStart + count * 1000ull / rate + 3000;
        result = 1;
        return result;
    }

    // Use stop(true) before releasing the shared device on load or exit.
    void stop(bool immediate = false) {
        if (immediate || !source) {
            if (source) {
                XAUDIO2_VOICE_STATE state{};
                source->GetState(&state);
                observed = state.SamplesPlayed;
            }
            latched = false;
            close(0);
        } else if (!stopping) {
            release = Timer::now();
            initial = volume;
            stopping = true;
        }
    }

    // Stop/Start retains the queued PCM and sample cursor. Menu time must
    // not count against the voice deadline, even across a long pause.
    int tick(float requestedGain, bool hold = false) {
        if (!source) return 0;
        const ULONGLONG now = Timer::now();
        if (paused && stopping) return close(0);
        if (hold && !paused && !stopping) {
            if (FAILED(source->Stop())) return close(-4);
            paused = true;
            pauseStart = now;
        } else if (!hold && paused) {
            if (FAILED(source->Start())) return close(-4);
            deadline += now - pauseStart;
            paused = false;
        }
        XAUDIO2_VOICE_STATE state{};
        source->GetState(&state);
        observed = state.SamplesPlayed;
        if (!state.BuffersQueued) return close(observed == count ? 0 : -5);
        if (observed > count) return close(-5);
        if (paused) return 1;
        if (now > deadline) return close(-5);
        float next = gain(requestedGain);
        if (stopping) {
            const auto elapsed = now - release;
            if (elapsed >= 300) return close(0);
            const float ceiling = initial * ramp(1.f - float(elapsed) / 300.f);
            if (next > ceiling) next = ceiling;
            if (next > volume) next = volume;
        }
        if (next != volume && FAILED(source->SetVolume(next))) return close(-4);
        volume = next;
        return 1;
    }
};
}

namespace dispatch {
using Score = score_detail::Player<IXAudio2, IXAudio2SourceVoice>;
}
