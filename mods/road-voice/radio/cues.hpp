#pragma once
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

namespace dispatch {
constexpr unsigned rate = 44100;
constexpr unsigned maxBytes = 32 * 1024 * 1024;
constexpr const char* speech[] = {
    "", "WrenDispatch", "WrenPocket", "WrenLate", "WrenDesk", "WrenLens",
    "WrenDials", "WrenLever", "WrenMap", "WrenGoods", "WrenSlip",
    "WrenLamp", "WrenWhite", "WrenGone", "WrenCapital", "WrenBridge",
    "WrenCold", "WrenMercy", "WrenReturn", "WrenGhoul", "WrenMutant", "WrenRobot",
    // The last hill: the boy, the man behind him, and Wren to the end.
    "HillKid", "HillAlone", "HillNo", "HillStay", "HillLamp", "HillWhat",
    "HillPie", "HillHeard", "HillSulk", "HillTruck", "HillTalk"
};
constexpr const char* effects[] = {
    "", "DeskSwitch", "DeskShutter", "DeskPrint", "DeskTake", "RoadHorn", "RoadImpact", "RoadTow",
    "HillBed", "HillDoor"
};

struct Wave {
    std::vector<unsigned char> file;
    unsigned channels = 0, offset = 0, size = 0, sampleRate = rate;

    unsigned frames() const { return channels ? size / (2 * channels) : 0; }
    unsigned word(unsigned pos) const { return file[pos] | (unsigned(file[pos + 1]) << 8); }
    unsigned dword(unsigned pos) const { return word(pos) | (word(pos + 2) << 16); }
    bool tag(unsigned pos, const char* text) const {
        return !std::memcmp(file.data() + pos, text, 4);
    }

    // The generated cues are uncompressed PCM. Allow extra RIFF chunks,
    // but reject duplicate data, partial frames, truncation and extra bytes.
    bool parse(bool stereoAllowed) {
        channels = offset = size = 0;
        if (file.size() < 44 || file.size() > maxBytes || !tag(0, "RIFF") ||
            !tag(8, "WAVE") || dword(4) != file.size() - 8) return false;
        unsigned pos = 12;
        while (pos + 8 <= file.size()) {
            const unsigned length = dword(pos + 4), begin = pos + 8;
            if (length > file.size() - begin) return false;
            if (tag(pos, "fmt ")) {
                if (channels || length < 16 || word(begin) != 1 || dword(begin + 4) != rate ||
                    word(begin + 14) != 16) return false;
                channels = word(begin + 2);
                if ((channels != 1 && !(stereoAllowed && channels == 2)) ||
                    word(begin + 12) != channels * 2 ||
                    dword(begin + 8) != rate * channels * 2) return false;
            } else if (tag(pos, "data")) {
                if (offset || !length) return false;
                offset = begin;
                size = length;
            }
            pos = begin + length + (length & 1);
        }
        return pos == file.size() && channels && size && !(size % (2 * channels));
    }
};

inline float roadPitch(double requested) {
    // An unset AuxVar is zero and leaves the engine at its natural speed.
    if (!(requested > 0)) return 1.f;
    if (requested < .75) return .75f;
    return requested > 1.4 ? 1.4f : float(requested);
}

inline bool silent(bool privateRun, bool renderer, bool record) {
    return privateRun && !(renderer && record);
}
}
