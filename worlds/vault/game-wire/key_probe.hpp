#pragma once
// The temporary test keyboard has exactly one key, whatever the game binds to Use.
// Commands arrive four times per second. A lost release must never leave it down.
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <istream>
#include <sstream>
#include <string>

namespace probe {
enum class Mode { Off, Observe, Activate };

inline Mode mode(bool privateWorker, bool renderer, const std::wstring& optIn) {
    if (!privateWorker || renderer) return Mode::Off;
    if (optIn == L"observe") return Mode::Observe;
    if (optIn == L"activate") return Mode::Activate;
    return Mode::Off;
}

inline bool layout(const std::filesystem::path& wire, const std::filesystem::path& game) {
    const auto root = wire.parent_path();
    const auto name = root.filename().wstring();
    const std::wstring prefix = L"private-wire-";
    return wire.is_absolute() && wire == wire.lexically_normal() && wire.filename() == L"wire"
        && root.parent_path().filename() == L"local" && name.find(prefix) == 0
        && name.size() > prefix.size() && name.find_first_not_of(
            L"abcdefghijklmnopqrstuvwxyz0123456789_", prefix.size()) == std::wstring::npos
        && game.parent_path() == root / L"game"
        && game.filename() == L"FalloutNV.exe";
}

inline bool ownsWindow(bool privateDesktop, bool visible, unsigned ownerPid, unsigned ownerThread,
                       unsigned process, unsigned thread) {
    return privateDesktop && visible && process && thread && ownerPid == process && ownerThread == thread;
}

class Key {
    std::uint64_t until = 0;
    unsigned neutral = 0;
    unsigned pressed = 0;

public:
    unsigned polls = 0;
    unsigned pulses = 0;
    unsigned delivered = 0;
    unsigned expired = 0;
    unsigned rejected = 0;
    unsigned last = 0;

    void release() {
        pressed = 0;
    }

    bool down(std::uint64_t now) {
        if (pressed && now >= until) {
            release();
            ++expired;
        }
        return pressed != 0;
    }

    bool request(std::istream& command, int binding, std::uint64_t now) {
        std::string field;
        if (!(command >> field)) {
            release();
            return true;
        }
        std::string extra;
        if (binding <= 0 || binding >= 255 || field != std::to_string(binding) ||
            command >> extra || down(now) || !neutral) {
            release();
            ++rejected;
            return false;
        }
        pressed = static_cast<unsigned>(binding);
        last = pressed;
        neutral = 0;
        delivered = 0;
        until = now + 750;
        ++pulses;
        return true;
    }

    void read(void* state, std::uint64_t now) {
        std::memset(state, 0, 256);
        ++polls;
        if (!down(now)) {
            ++neutral;
            return;
        }
        static_cast<unsigned char*>(state)[pressed] = 0x80;
        ++delivered;
    }

    std::string report(std::uint64_t now) {
        std::ostringstream text;
        text << "polls=" << polls << " pulses=" << pulses << " key=" << last
             << " held=" << down(now) << " delivered=" << delivered << " neutral=" << neutral
             << " expired=" << expired << " rejected=" << rejected;
        return text.str();
    }
};
}
