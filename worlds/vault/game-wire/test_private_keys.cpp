// Synthetic only. No game, Windows desktop or input API calls.
#include "key_probe.hpp"
#include <array>
#include <cassert>
#include <iostream>

int main() {
    using namespace probe;
    assert(mode(true, false, L"observe") == Mode::Observe);
    assert(mode(true, false, L"activate") == Mode::Activate);
    assert(mode(true, false, L"") == Mode::Off);
    assert(mode(false, false, L"activate") == Mode::Off);
    assert(mode(true, true, L"activate") == Mode::Off);
    const std::filesystem::path root = L"T:/project/local/private-wire-test";
    const auto wire = root / "wire";
    const auto game = root / "game/FalloutNV.exe";
    assert(layout(wire, game));
    assert(!layout(root / "wrong", game));
    assert(!layout(wire, root / "other/FalloutNV.exe"));
    assert(!layout(wire, root / "game/nvse_loader.exe"));
    assert(!layout(root.parent_path() / "private-wire-/wire", game));
    const auto bad = root.parent_path() / "private-wire-test.";
    assert(!layout(bad / "wire", bad / "game/FalloutNV.exe"));
    const auto other = root.parent_path().parent_path() / "work/private-wire-test";
    assert(!layout(other / "wire", other / "game/FalloutNV.exe"));
    assert(!layout(root / "../private-wire-test/wire", game));
    assert(!layout(root / "wire", root.parent_path() / "private-wire-other/game/FalloutNV.exe"));
    assert(ownsWindow(true, true, 101, 42, 101, 42));
    assert(!ownsWindow(false, true, 101, 42, 101, 42));
    assert(!ownsWindow(true, false, 101, 42, 101, 42));
    assert(!ownsWindow(true, true, 999, 42, 101, 42));
    assert(!ownsWindow(true, true, 101, 7, 101, 42));
    assert(!ownsWindow(true, true, 0, 0, 0, 0));

    Key key;
    std::array<unsigned char, 256> bytes{};
    auto read = [&](unsigned now, unsigned expected) {
        bytes.fill(255);
        key.read(bytes.data(), now);
        for (unsigned i = 0; i < bytes.size(); ++i) {
            assert(bytes[i] == (expected && i == expected ? 0x80 : 0));
        }
    };
    auto request = [&](const char* text, int binding, unsigned now) {
        std::istringstream command(text);
        command >> std::ws;
        return key.request(command, binding, now);
    };
    assert(request("\n", 0, 1));
    assert(!request("18\n", 18, 2)); // No neutral poll yet.
    assert(key.polls == 0 && key.pulses == 0);
    read(3, 0);
    assert(!request("18 17", 18, 4));
    assert(!request("18x", 18, 5));
    assert(!request("18", 0, 6));
    assert(!request("18", 42, 7));
    assert(!request("255", 255, 8));
    assert(request("18\n", 18, 9));
    assert(key.delivered == 0 && key.pulses == 1);
    read(11, 18);
    read(265, 18);
    assert(request("\n", 0, 519));
    read(533, 0);
    assert(key.delivered == 2 && key.polls == 4);
    assert(key.report(535).find("key=18 held=0 delivered=2 neutral=1") != std::string::npos);
    assert(request("42", 42, 540));
    read(1289, 42);
    read(1290, 0); // The parent never sent a release.
    assert(key.expired == 1 && key.delivered == 1);
    assert(request("42", 42, 1400));
    assert(!request("42", 42, 1500)); // Never extend a held command.
    read(1501, 0);
    assert(request("42", 42, 1600));
    key.release();
    read(1610, 0);
    assert(key.delivered == 0);
    std::cout << "Private Use guard, input and release checks passed.\n";
}
