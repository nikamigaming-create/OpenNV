// Synthetic tests of the radio's input contract. No audio device is opened.
#include "cues.hpp"
#include "lines.hpp"
#include <array>
#include <cassert>
#include <cstddef>
#include <iterator>

using namespace dispatch;

void store(Wave& wav, unsigned at, unsigned value, unsigned bytes) {
    for (unsigned i = 0; i < bytes; ++i) wav.file[at + i] = static_cast<unsigned char>(value >> (8 * i));
}

Wave testWave(unsigned channels) {
    Wave wave;
    wave.file.resize(44 + 256 * channels * 2);
    auto* p = wave.file.data();
    std::memcpy(p, "RIFF", 4);
    store(wave, 4, unsigned(wave.file.size() - 8), 4);
    std::memcpy(p + 8, "WAVEfmt ", 8);
    store(wave, 16, 16, 4);
    store(wave, 20, 1, 2);
    store(wave, 22, channels, 2);
    store(wave, 24, rate, 4);
    store(wave, 28, rate * channels * 2, 4);
    store(wave, 32, channels * 2, 2);
    store(wave, 34, 16, 2);
    std::memcpy(p + 36, "data", 4);
    store(wave, 40, 256 * channels * 2, 4);
    return wave;
}

int main() {
    static_assert(std::size(speech) == 33 && std::size(effects) == 10);
    const std::array<const char*, 10> effectOrder{
        "", "DeskSwitch", "DeskShutter", "DeskPrint", "DeskTake", "RoadHorn", "RoadImpact", "RoadTow",
        "HillBed", "HillDoor"
    };
    for (std::size_t cue = 0; cue < effectOrder.size(); ++cue)
        assert(std::string(effects[cue]) == effectOrder[cue]);
    assert(std::string(speech[1]) == "WrenDispatch" && std::string(speech[21]) == "WrenRobot");
    assert(std::string(speech[22]) == "HillKid" && std::string(speech[32]) == "HillTalk");
    static_assert(std::size(lines::clinic) == 19);
    assert(!std::strcmp(lines::clinic[2].name, "Name") && !std::strcmp(lines::clinic[16].name, "History"));
    Wave folder;
    constexpr char leaf[] = "test_00104bee_1.ogg";
    constexpr unsigned nameSize = sizeof(lines::speaker);
    constexpr unsigned row = 53 + nameSize;
    constexpr unsigned sample = row + 16 + sizeof(leaf);
    folder.file.resize(sample + 64);
    store(folder, 0, 0x00415342, 4);
    store(folder, 4, 104, 4);
    store(folder, 8, 36, 4);
    store(folder, 12, 3, 4);
    store(folder, 16, 1, 4);
    store(folder, 20, 1, 4);
    store(folder, 24, nameSize, 4);
    store(folder, 28, sizeof(leaf), 4);
    store(folder, 44, 1, 4);
    store(folder, 52, nameSize, 1);
    std::memcpy(folder.file.data()+53, lines::speaker, nameSize);
    store(folder, row+8, 64, 4);
    store(folder, row+12, sample, 4);
    std::memcpy(folder.file.data()+row+16, leaf, sizeof(leaf));
    lines::Index clips{};
    auto open = [&](Wave& archive) {
        lines::Memory data{archive.file.data(), unsigned(archive.file.size()), 0};
        return lines::lookup(data, clips);
    };
    assert(open(folder) && clips[0].offset == sample && clips[0].bytes == 64 && !clips[1].bytes);
    for (unsigned j : {0u, 4u, 8u, 12u, 16u, 20u, 28u, 44u, 52u, row+8, row+12, sample-1}) {
        auto bad = folder;
        bad.file[j] ^= 255;
        assert(!open(bad));
    }
    for (unsigned j = 0; j < unsigned(folder.file.size()); j++) {
        auto bad = folder;
        bad.file.resize(j);
        assert(!open(bad));
    }
    auto mono = testWave(1), stereo = testWave(2);
    assert(mono.parse(false) && mono.frames() == 256 && mono.offset == 44);
    assert(!stereo.parse(false) && stereo.parse(true) && stereo.frames() == 256);
    assert(!testWave(3).parse(true));
    for (unsigned i : {0u, 4u, 8u, 12u, 16u, 20u, 22u, 24u, 28u, 32u, 34u, 36u, 40u}) {
        Wave bad = mono;
        bad.file[i] ^= 1;
        assert(!bad.parse(false));
    }
    mono.file.pop_back();
    assert(!mono.parse(false));
    auto bad = testWave(1);
    store(bad, 40, 0xffffffff, 4);
    assert(!bad.parse(false));
    // A tagged file can carry odd-length padded metadata. Duplicate PCM chunks,
    // missing pad bytes and a partial sample frame must never reach the mixer.
    auto tagged = testWave(1);
    const unsigned char tags[] = {'J', 'U', 'N', 'K', 1, 0, 0, 0, 42, 0};
    tagged.file.insert(tagged.file.begin() + 36, std::begin(tags), std::end(tags));
    store(tagged, 4, unsigned(tagged.file.size() - 8), 4);
    assert(tagged.parse(false) && tagged.frames() == 256 && tagged.offset == 54);
    tagged.file.erase(tagged.file.begin() + 45);
    store(tagged, 4, unsigned(tagged.file.size() - 8), 4);
    assert(!tagged.parse(false));
    auto duplicate = testWave(1);
    const auto extra = duplicate.file;
    duplicate.file.insert(duplicate.file.end(), extra.begin() + 36, extra.end());
    store(duplicate, 4, unsigned(duplicate.file.size() - 8), 4);
    assert(!duplicate.parse(false));
    auto partial = testWave(2);
    partial.file.resize(partial.file.size() - 2);
    store(partial, 4, unsigned(partial.file.size() - 8), 4);
    store(partial, 40, unsigned(partial.file.size() - 44), 4);
    assert(!partial.parse(true));
    assert(roadPitch(0) == 1.f && roadPitch(.6) == .75f && roadPitch(1.6) == 1.4f);
    assert(!silent(false, false, false));
    assert(silent(true, false, false) && silent(true, true, false));
    assert(silent(true, false, true) && !silent(true, true, true));
}
